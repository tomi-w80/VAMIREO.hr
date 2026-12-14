"""Vorsorgefälle: Arbeitslisten, Berechnungsweg, Angebote, Quittierungen (§3.4, §5–§7, §9)."""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import ColumnElement, Select, and_, exists, func, or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import can_case, case_condition, get_case, get_employee
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import (
    ActivityProfile,
    CareCase,
    Certificate,
    Completion,
    Employee,
    Letter,
    Location,
    Measure,
    Offer,
    OrgUnit,
    Provider,
    User,
)
from app.schemas.health import (
    BulkOfferIn,
    BulkResult,
    CaseListItem,
    CaseOut,
    CaseStatusItem,
    CaseUpdate,
    CertificateIn,
    CertificateMeta,
    CertificateRemoveIn,
    CompletionIn,
    CompletionOut,
    CorrectionIn,
    IndividualCaseIn,
    OfferIn,
    OfferOut,
    OfferResponseIn,
    ReasonIn,
    StepOut,
)
from app.services import appointments, audit, certificates, completions
from app.services import cases as svc
from app.services.completions import CompletionInput

router = APIRouter(prefix="/cases", tags=["Vorsorgefälle"])
_read = require_object_permission("case.read")
_manage = require_object_permission("case.manage")
_offer = require_object_permission("offer.manage")
_status = require_object_permission("case.read_status")
_confirm = require_object_permission("completion.confirm_hr")
_cert = require_object_permission(certificates.PERMISSION)

WORKLISTS = (
    "alle",
    "erstvorsorge",
    "demnaechst",
    "ueberfaellig",
    "klaerfaelle",
    "offene_rueckmeldung",
    "bescheinigung_fehlt",
    "konflikte",
    "nachgehend",
    "termin_erforderlich",
    "beendet",
)


def _base() -> Select:
    return (
        select(CareCase, Employee, Measure, OrgUnit.name, Location.name, Provider.name)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .outerjoin(OrgUnit, OrgUnit.id == Employee.org_unit_id)
        .outerjoin(Location, Location.id == Employee.location_id)
        .outerjoin(Provider, Provider.id == CareCase.provider_id)
    )


def _item(row, extra: dict | None = None) -> CaseListItem:  # noqa: ANN001
    case, emp, measure, unit_name, loc_name, prov_name = row
    return CaseListItem(
        id=case.id,
        employee_id=emp.id,
        employee_name=emp.display_name,
        personnel_number=emp.personnel_number,
        org_unit_name=unit_name,
        location_name=loc_name,
        measure_id=measure.id,
        measure_code=measure.code,
        measure_title=measure.title,
        type=case.type,
        origin=case.origin,
        status=case.status,
        due_date=case.due_date,
        light=case.light,
        clarifications=case.clarifications or [],
        provider_name=prov_name,
        **(extra or {}),
    )


_open_offer = exists(
    select(Offer.id).where(Offer.case_id == CareCase.id, Offer.voided_at.is_(None), Offer.response == "offen")
)
_cert_missing = exists(
    select(Completion.id).where(
        Completion.case_id == CareCase.id,
        Completion.superseded_at.is_(None),
        Completion.certificate_status == "ausstehend",
    )
)
_has_rounds = or_(
    exists(select(Offer.id).where(Offer.case_id == CareCase.id, Offer.voided_at.is_(None))),
    exists(select(Completion.id).where(Completion.case_id == CareCase.id, Completion.superseded_at.is_(None))),
)


def worklist_filter(name: str, today: date, days: int) -> ColumnElement[bool]:
    open_ = CareCase.status != "beendet"
    return {
        "alle": open_,
        "erstvorsorge": and_(open_, ~_has_rounds, CareCase.type != "wunsch", CareCase.light != "grau"),
        "demnaechst": and_(open_, CareCase.due_date >= today, CareCase.due_date <= today + timedelta(days=days)),
        "ueberfaellig": and_(open_, CareCase.due_date < today, CareCase.light == "rot"),
        "klaerfaelle": and_(open_, CareCase.light == "grau"),
        "offene_rueckmeldung": and_(open_, _open_offer),
        "bescheinigung_fehlt": and_(_cert_missing),
        "konflikte": and_(open_, CareCase.conflict.is_not(None), CareCase.conflict_confirmed_at.is_(None)),
        "nachgehend": CareCase.status == "nachgehend",
        # A17: Termin abgesagt oder nicht wahrgenommen, kein neuer Termin – Fälligkeit bleibt unverändert
        "termin_erforderlich": and_(open_, appointments.needs_new_appointment_condition()),
        "beendet": CareCase.status == "beendet",
    }[name]


@router.get("", response_model=list[CaseListItem])
def list_cases(
    worklist: str = Query("alle"),
    days: int = Query(90, ge=1, le=730),
    q: str | None = Query(None, max_length=100),
    org_unit_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    measure_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    type: str | None = Query(None, pattern="^(pflicht|angebot|wunsch|freiwillig)$"),  # noqa: A002
    light: str | None = Query(None, pattern="^(gruen|gelb|rot|grau)$"),
    employee_id: uuid.UUID | None = None,
    due_from: date | None = None,
    due_to: date | None = None,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> list[CaseListItem]:
    if worklist not in WORKLISTS:
        raise bad_request("Unbekannte Arbeitsliste.")
    today = berlin_today()
    stmt = _base().where(case_condition(principal, "case.read"), worklist_filter(worklist, today, days))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Employee.last_name.ilike(like),
                Employee.first_name.ilike(like),
                Employee.personnel_number.ilike(like),
                Measure.title.ilike(like),
            )
        )
    for col, val in (
        (Employee.org_unit_id, org_unit_id),
        (Employee.location_id, location_id),
        (CareCase.measure_id, measure_id),
        (CareCase.provider_id, provider_id),
        (CareCase.type, type),
        (CareCase.light, light),
        (CareCase.employee_id, employee_id),
    ):
        if val:
            stmt = stmt.where(col == val)
    if due_from:
        stmt = stmt.where(CareCase.due_date >= due_from)
    if due_to:
        stmt = stmt.where(CareCase.due_date <= due_to)
    stmt = stmt.order_by(CareCase.due_date.asc().nulls_first(), Employee.last_name).limit(3000)
    rows = db.execute(stmt).all()
    ids = [r[0].id for r in rows]
    last_offer = (
        dict(
            db.execute(
                select(Offer.case_id, func.max(Offer.offered_on))
                .where(Offer.case_id.in_(ids), Offer.voided_at.is_(None))
                .group_by(Offer.case_id)
            ).all()
        )
        if ids
        else {}
    )
    last_part = (
        dict(
            db.execute(
                select(Completion.case_id, func.max(Completion.performed_on))
                .where(Completion.case_id.in_(ids), Completion.superseded_at.is_(None))
                .group_by(Completion.case_id)
            ).all()
        )
        if ids
        else {}
    )
    open_resp = (
        set(
            db.execute(
                select(Offer.case_id).where(
                    Offer.case_id.in_(ids), Offer.voided_at.is_(None), Offer.response == "offen"
                )
            ).scalars()
        )
        if ids
        else set()
    )
    cert = (
        set(
            db.execute(
                select(Completion.case_id).where(
                    Completion.case_id.in_(ids),
                    Completion.superseded_at.is_(None),
                    Completion.certificate_status == "ausstehend",
                )
            ).scalars()
        )
        if ids
        else set()
    )
    return [
        _item(
            r,
            {
                "last_offer_on": last_offer.get(r[0].id),
                "last_participation_on": last_part.get(r[0].id),
                "open_response": r[0].id in open_resp,
                "certificate_missing": r[0].id in cert,
            },
        )
        for r in rows
    ]


@router.get("/status", response_model=list[CaseStatusItem])
def area_status(principal: Principal = Depends(_status), db: Session = Depends(get_db)) -> list[CaseStatusItem]:
    """Bereichsleitung: nur Pflichtvorsorge mit Handlungsstatus – ohne Ablehnungen, Nachweise, Bescheinigungen."""
    rows = db.execute(
        _base()
        .where(case_condition(principal, "case.read_status"), CareCase.status == "aktiv")
        .order_by(CareCase.due_date.asc().nulls_first())
    ).all()
    latest = appointments.latest_for_cases(db, [r[0].id for r in rows])
    planned = {
        cid: a.day
        for cid, (ac, a) in latest.items()
        if ac.status in ("geplant", "verschoben") and a.day >= berlin_today()
    }
    return [
        CaseStatusItem(
            id=c.id,
            employee_name=e.display_name,
            org_unit_name=u,
            measure_title=m.title,
            due_date=c.due_date,
            light=c.light,
            action_required=c.light in ("rot", "gelb", "grau"),
            appointment_day=planned.get(c.id),
        )
        for c, e, m, u, _loc, _prov in rows
    ]


def _user_names(db: Session, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    ids_ = {i for i in ids if i}
    if not ids_:
        return {}
    return {u.id: u.display_name for u in db.execute(select(User).where(User.id.in_(ids_))).scalars()}


def case_out(db: Session, principal: Principal, case: CareCase) -> CaseOut:
    row = db.execute(_base().where(CareCase.id == case.id)).one()
    measure: Measure = row[2]
    result = svc.evaluate(db, case)
    offers = list(db.execute(select(Offer).where(Offer.case_id == case.id).order_by(Offer.offered_on.desc())).scalars())
    comps = list(
        db.execute(
            select(Completion)
            .where(Completion.case_id == case.id)
            .order_by(Completion.performed_on.desc(), Completion.created_at.desc())
        ).scalars()
    )
    names = _user_names(db, {o.recorded_by for o in offers} | {c.recorded_by for c in comps})
    refs = dict(
        db.execute(
            select(Letter.id, Letter.reference).where(Letter.id.in_([c.letter_id for c in comps if c.letter_id]))
        ).all()
    )
    files = {
        f.completion_id: CertificateMeta.model_validate(f, from_attributes=True)
        for f in db.execute(
            select(Certificate).where(
                Certificate.completion_id.in_([c.id for c in comps]), Certificate.removed_at.is_(None)
            )
        ).scalars()
    }
    profiles = [
        p.name
        for p in db.execute(
            select(ActivityProfile).where(ActivityProfile.id.in_(case.source_profile_ids or []))
        ).scalars()
    ]
    perms = [
        p
        for p in (
            "case.manage",
            "offer.manage",
            "completion.confirm_hr",
            "completion.confirm_physician",
            certificates.PERMISSION,
        )
        if principal.holds(p) and can_case(db, principal, p, case.id)
    ]
    base = _item(row).model_dump()
    base.update(clarifications=case.clarifications or [])
    return CaseOut(
        **base,
        reason=case.reason,
        activity_start=case.activity_start,
        activity_end=case.activity_end,
        second_months=case.second_months,
        repeat_months=case.repeat_months,
        lead_months=measure.lead_months,
        conflict=case.conflict,
        conflict_confirmed_at=case.conflict_confirmed_at,
        history=case.history,
        target_date=case.target_date,
        provider_id=case.provider_id,
        end_reason=case.end_reason,
        phase=result.phase,
        planning_from=result.planning_from,
        physician_next_date=result.physician_next_date,
        hints=result.hints,
        steps=[StepOut(text=s.text, source=s.source) for s in result.steps],
        source_profiles=sorted(profiles),
        offers=[
            OfferOut.model_validate(o).model_copy(
                update={"recorded_by_name": names.get(o.recorded_by) if o.recorded_by else None}
            )
            for o in offers
        ],
        completions=[
            CompletionOut.model_validate(c).model_copy(
                update={
                    "recorded_by_name": names.get(c.recorded_by) if c.recorded_by else None,
                    "letter_reference": refs.get(c.letter_id) if c.letter_id else None,
                    "certificate": files.get(c.id),
                }
            )
            for c in comps
        ],
        measure_hazard=measure.hazard,
        measure_legal_basis=measure.legal_basis,
        subsequent=measure.subsequent,
        version=case.version,
        permissions=perms,
    )


@router.get("/{case_id}", response_model=CaseOut)
def get_one(case_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> CaseOut:
    """Einsicht in die Vorsorgekartei wird protokolliert (§9, ohne personenbezogene Inhalte im Protokoll)."""
    case = get_case(db, principal, "case.read", case_id)
    out = case_out(db, principal, case)
    audit.record(db, "case.viewed", principal.actor, object_type="care_case", object_id=case.id)
    db.commit()
    return out


@router.post("", response_model=CaseOut, status_code=201)
def create_individual(
    body: IndividualCaseIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> CaseOut:
    emp = get_employee(db, principal, "case.manage", body.employee_id)
    measure = db.get(Measure, body.measure_id)
    if measure is None:
        raise not_found()
    case = svc.create_individual(
        db,
        principal.actor,
        emp,
        measure,
        reason=body.reason,
        type_=body.type,
        activity_start=body.activity_start,
        target_date=body.target_date,
    )
    db.commit()
    return case_out(db, principal, case)


def _managed(db: Session, principal: Principal, case_id: uuid.UUID, version: int | None = None) -> CareCase:
    case = get_case(db, principal, "case.manage", case_id)
    if version is not None and case.version != version:
        raise conflict()
    return case


@router.put("/{case_id}", response_model=CaseOut)
def update_case(
    case_id: uuid.UUID, body: CaseUpdate, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> CaseOut:
    case = _managed(db, principal, case_id, body.version)
    if body.provider_id and db.get(Provider, body.provider_id) is None:
        raise bad_request("Dienst unbekannt.", {"provider_id": "Unbekannt"})
    svc.update_case(
        db,
        principal.actor,
        case,
        activity_start=body.activity_start,
        target_date=body.target_date,
        provider_id=body.provider_id,
    )
    db.commit()
    return case_out(db, principal, case)


@router.post("/{case_id}/end", response_model=CaseOut)
def end_case(
    case_id: uuid.UUID, body: ReasonIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> CaseOut:
    case = _managed(db, principal, case_id)
    svc.end_case(db, principal.actor, case, body.reason)
    db.commit()
    return case_out(db, principal, case)


@router.post("/{case_id}/confirm-conflict", response_model=CaseOut)
def confirm_conflict(
    case_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> CaseOut:
    case = _managed(db, principal, case_id)
    svc.confirm_conflict(db, principal.actor, case)
    db.commit()
    return case_out(db, principal, case)


@router.post("/{case_id}/resolve-history", response_model=CaseOut)
def resolve_history(
    case_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> CaseOut:
    case = _managed(db, principal, case_id)
    svc.resolve_history(db, principal.actor, case)
    db.commit()
    return case_out(db, principal, case)


# --- Angebote ---


@router.post("/{case_id}/offers", response_model=CaseOut, status_code=201)
def add_offer(
    case_id: uuid.UUID, body: OfferIn, principal: Principal = Depends(_offer), db: Session = Depends(get_db)
) -> CaseOut:
    case = get_case(db, principal, "offer.manage", case_id)
    svc.record_offer(db, principal.actor, case, offered_on=body.offered_on, channel=body.channel)
    db.commit()
    return case_out(db, principal, case)


@router.post("/bulk/offers", response_model=BulkResult)
def bulk_offers(body: BulkOfferIn, principal: Principal = Depends(_offer), db: Session = Depends(get_db)) -> BulkResult:
    """Sammelbearbeitung: Angebotsunterbreitung für mehrere Fälle dokumentieren (je Fall einzeln protokolliert)."""
    done, skipped = 0, 0
    errors: list[str] = []
    for cid in dict.fromkeys(body.case_ids):
        if not can_case(db, principal, "offer.manage", cid):
            skipped += 1
            continue
        case = get_case(db, principal, "offer.manage", cid)
        if case.status == "beendet":
            skipped += 1
            continue
        svc.record_offer(db, principal.actor, case, offered_on=body.offered_on, channel=body.channel)
        done += 1
    db.commit()
    return BulkResult(done=done, skipped=skipped, errors=errors)


def _offer_of(db: Session, case: CareCase, offer_id: uuid.UUID) -> Offer:
    offer = db.get(Offer, offer_id)
    if offer is None or offer.case_id != case.id:
        raise not_found()
    return offer


@router.post("/{case_id}/offers/{offer_id}/response", response_model=CaseOut)
def offer_response(
    case_id: uuid.UUID,
    offer_id: uuid.UUID,
    body: OfferResponseIn,
    principal: Principal = Depends(_offer),
    db: Session = Depends(get_db),
) -> CaseOut:
    case = get_case(db, principal, "offer.manage", case_id)
    svc.set_response(
        db, principal.actor, case, _offer_of(db, case, offer_id), body.response, body.response_on or berlin_today()
    )
    db.commit()
    return case_out(db, principal, case)


@router.post("/{case_id}/offers/{offer_id}/void", response_model=CaseOut)
def void_offer(
    case_id: uuid.UUID,
    offer_id: uuid.UUID,
    body: ReasonIn,
    principal: Principal = Depends(_offer),
    db: Session = Depends(get_db),
) -> CaseOut:
    case = get_case(db, principal, "offer.manage", case_id)
    svc.void_offer(db, principal.actor, case, _offer_of(db, case, offer_id), body.reason)
    db.commit()
    return case_out(db, principal, case)


# --- Quittierung durch die Personalabteilung (Betriebsarzt: app/api/internal/physician.py) ---


def _confirmable(db: Session, principal: Principal, case_id: uuid.UUID) -> CareCase:
    return get_case(db, principal, "completion.confirm_hr", case_id)


def _input(body: CompletionIn) -> CompletionInput:
    return CompletionInput(
        performed_on=body.performed_on,
        next_date=body.next_date,
        next_date_mode=body.next_date_mode,
        evidence_basis=body.evidence_basis,
        evidence_reference=body.evidence_reference,
        idempotency_key=body.idempotency_key,
    )


def _view(db: Session, principal: Principal, case: CareCase) -> CaseOut:
    return case_out(db, principal, case)


@router.post("/{case_id}/completions", response_model=CaseOut, status_code=201)
def confirm(
    case_id: uuid.UUID, body: CompletionIn, principal: Principal = Depends(_confirm), db: Session = Depends(get_db)
) -> CaseOut:
    case = _confirmable(db, principal, case_id)
    completions.confirm(db, principal, case, _input(body))
    db.commit()
    return _view(db, principal, case)


def _completion_of(db: Session, case: CareCase, comp_id: uuid.UUID) -> Completion:
    comp = db.get(Completion, comp_id)
    if comp is None or comp.case_id != case.id:
        raise not_found()
    return comp


@router.post("/{case_id}/completions/{comp_id}/correct", response_model=CaseOut)
def correct(
    case_id: uuid.UUID,
    comp_id: uuid.UUID,
    body: CorrectionIn,
    principal: Principal = Depends(_confirm),
    db: Session = Depends(get_db),
) -> CaseOut:
    case = _confirmable(db, principal, case_id)
    if not body.withdraw and body.data is None:
        raise bad_request("Bitte die berichtigten Angaben eintragen oder die Quittierung zurücknehmen.")
    completions.correct(
        db,
        principal,
        case,
        _completion_of(db, case, comp_id),
        None if body.withdraw or body.data is None else _input(body.data),
        body.reason,
    )
    db.commit()
    return _view(db, principal, case)


@router.post("/{case_id}/completions/{comp_id}/certificate", response_model=CaseOut)
def certificate(
    case_id: uuid.UUID,
    comp_id: uuid.UUID,
    body: CertificateIn,
    principal: Principal = Depends(_confirm),
    db: Session = Depends(get_db),
) -> CaseOut:
    case = _confirmable(db, principal, case_id)
    completions.set_certificate(
        db, principal, case, _completion_of(db, case, comp_id), body.status, body.certificate_date
    )
    db.commit()
    return _view(db, principal, case)


# --- Hochgeladene Vorsorgebescheinigung (arbeitgeberseitig, §7 / §9) -------------------------------------


@router.post("/{case_id}/completions/{comp_id}/certificate/file", response_model=CaseOut, status_code=201)
async def upload_certificate(
    case_id: uuid.UUID,
    comp_id: uuid.UUID,
    file: UploadFile = File(...),
    certificate_date: date | None = Form(None),
    principal: Principal = Depends(_cert),
    db: Session = Depends(get_db),
) -> CaseOut:
    case = get_case(db, principal, certificates.PERMISSION, case_id)
    data = await file.read(certificates.MAX_BYTES + 1)
    certificates.upload(db, principal, case, _completion_of(db, case, comp_id), data, certificate_date)
    db.commit()
    return _view(db, principal, case)


def _active_file(db: Session, case: CareCase, comp_id: uuid.UUID) -> Certificate:
    cert = certificates.active_of(db, _completion_of(db, case, comp_id).id)
    if cert is None:
        raise not_found()
    return cert


@router.get("/{case_id}/completions/{comp_id}/certificate/file")
def view_certificate(
    case_id: uuid.UUID, comp_id: uuid.UUID, principal: Principal = Depends(_cert), db: Session = Depends(get_db)
) -> Response:
    case = get_case(db, principal, certificates.PERMISSION, case_id)
    cert = _active_file(db, case, comp_id)
    data = certificates.read(db, principal, case, cert)
    db.commit()
    ext = "pdf" if cert.mime == "application/pdf" else "jpg"
    return Response(
        data,
        media_type=cert.mime,
        headers={
            "Content-Disposition": f'inline; filename="vorsorgebescheinigung.{ext}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{case_id}/completions/{comp_id}/certificate/remove", response_model=CaseOut)
def remove_certificate(
    case_id: uuid.UUID,
    comp_id: uuid.UUID,
    body: CertificateRemoveIn,
    principal: Principal = Depends(_cert),
    db: Session = Depends(get_db),
) -> CaseOut:
    """Fehlablage (z. B. ärztliche Befunde statt Bescheinigung) entfernen: Inhalt wird gelöscht (§9)."""
    case = get_case(db, principal, certificates.PERMISSION, case_id)
    certificates.remove(db, principal, case, _active_file(db, case, comp_id), body.reason)
    db.commit()
    return _view(db, principal, case)
