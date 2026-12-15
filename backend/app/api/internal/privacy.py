"""Datenschutz: Lösch- und Aufbewahrungskonzept, Löschprüfung, Löschsperren, Auszüge, Behördenexport,
Prüfeinsicht des Datenschutzes und Löschnachweis (Pflichtenheft §4, §9; A12)."""

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.internal.reports import document_out, download
from app.authn.deps import require_any_object_permission, require_any_system, require_object_permission, require_system
from app.authz.policy import employee_condition, get_employee
from app.authz.principal import Principal
from app.core.errors import bad_request, forbidden, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import DeletionLog, Employee, LegalHold, OrgUnit, PrivacyInspection, RecordExtract, User
from app.schemas.privacy import (
    CheckOut,
    DeletionCandidate,
    DeletionLogOut,
    ExecuteIn,
    ExtractIn,
    ExtractOut,
    HoldIn,
    HoldOut,
    InspectionIn,
    InspectionOut,
    InspectionResult,
    ReasonIn,
    RetentionInfo,
    RetentionOut,
    RetentionRuleIn,
    RetentionRuleOut,
    ReviewOut,
    VersionIn,
)
from app.services import audit, records, retention
from app.services.settings import get_system_settings

router = APIRouter(prefix="/privacy", tags=["Datenschutz"])

_rules_read = require_any_system("retention.manage", "retention.release")
_rules_manage = require_system("retention.manage")
_rules_release = require_system("retention.release")
_deletion = require_object_permission("deletion.execute")
_extract = require_any_object_permission("record.extract", "record.authority")
_inspect = require_system("privacy.inspect")
_logs = require_any_system("retention.manage", "retention.release", "privacy.inspect")


def _names(db: Session, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    ids_ = {i for i in ids if i}
    if not ids_:
        return {}
    return {u.id: u.display_name for u in db.execute(select(User).where(User.id.in_(ids_))).scalars()}


def _name(names: dict[uuid.UUID, str], user_id: uuid.UUID | None) -> str | None:
    return names.get(user_id) if user_id else None


# --------------------------------------------------------------------------- Aufbewahrungsfristen


def _retention_out(db: Session, principal: Principal) -> RetentionOut:
    rules = retention.rules(db)
    names = _names(db, {r.updated_by for r in rules.values()} | {r.released_by for r in rules.values()})
    s = get_system_settings(db)
    return RetentionOut(
        rules=[
            RetentionRuleOut(
                category=c,
                label=retention.LABELS[c],
                start=retention.STARTS[c],
                months=rules[c].months,
                min_months=retention.MIN_MONTHS[c],
                basis=rules[c].basis,
                status=rules[c].status,
                released_at=rules[c].released_at,
                released_by_name=_name(names, rules[c].released_by),
                updated_at=rules[c].updated_at,
                updated_by_name=_name(names, rules[c].updated_by),
                version=rules[c].version,
            )
            for c in retention.LABELS
            if c in rules
        ],
        info=[
            RetentionInfo(
                label="Audit-Protokoll",
                value=f"{s.audit_retention_months} Monate",
                where="sys → Einstellungen; Bereinigung durch den Betrieb (hr-cli purge-audit-log)",
            ),
            RetentionInfo(
                label="Gelesene Benachrichtigungen",
                value=f"{s.notification_retention_days} Tage",
                where="sys → Einstellungen; tägliche Bereinigung",
            ),
            RetentionInfo(
                label="Exporte und Auszüge",
                value="werden nicht gespeichert",
                where="nur Nachweis (Art, Zweck, Prüfsumme) bis zur Löschung der Person",
            ),
            RetentionInfo(
                label="Datensicherungen",
                value="nach Betriebskonzept",
                where="Administrationshandbuch; Löschjournal wendet Löschungen nach Wiederherstellung erneut an",
            ),
        ],
        can_manage=principal.has_system("retention.manage"),
        can_release=principal.has_system("retention.release"),
    )


@router.get("/retention", response_model=RetentionOut)
def get_retention(principal: Principal = Depends(_rules_read), db: Session = Depends(get_db)) -> RetentionOut:
    return _retention_out(db, principal)


@router.put("/retention/{category}", response_model=RetentionOut)
def update_retention(
    category: str, body: RetentionRuleIn, principal: Principal = Depends(_rules_manage), db: Session = Depends(get_db)
) -> RetentionOut:
    retention.update_rule(db, principal.actor, category, body.months, body.basis, body.version)
    db.commit()
    return _retention_out(db, principal)


@router.post("/retention/{category}/release", response_model=RetentionOut)
def release_retention(
    category: str, body: VersionIn, principal: Principal = Depends(_rules_release), db: Session = Depends(get_db)
) -> RetentionOut:
    retention.release_rule(db, principal, category, body.version)
    db.commit()
    return _retention_out(db, principal)


# --------------------------------------------------------------------------- Löschprüfung


def _unit_names(db: Session, emps: list[Employee]) -> dict[uuid.UUID, str]:
    ids = {e.org_unit_id for e in emps if e.org_unit_id}
    if not ids:
        return {}
    return {u.id: u.name for u in db.execute(select(OrgUnit).where(OrgUnit.id.in_(ids))).scalars()}


def _extract_out(db: Session, rows: list[RecordExtract]) -> list[ExtractOut]:
    names = _names(db, {r.created_by for r in rows})
    return [
        ExtractOut(
            id=r.id,
            kind=r.kind,
            authority=r.authority,
            reference=r.reference,
            note=r.note,
            sha256=r.sha256,
            created_at=r.created_at,
            created_by_name=names.get(r.created_by) if r.created_by else None,
        )
        for r in rows
    ]


@router.get("/deletions", response_model=list[DeletionCandidate])
def list_deletions(
    due_only: bool = Query(False),
    principal: Principal = Depends(_deletion),
    db: Session = Depends(get_db),
) -> list[DeletionCandidate]:
    """Ausgeschiedene Beschäftigte im Geltungsbereich mit dem Ergebnis der Löschprüfung."""
    emps = list(
        db.execute(
            retention.ended_employees()
            .where(employee_condition(principal, "deletion.execute"))
            .order_by(Employee.employment_end, Employee.last_name)
            .limit(2000)
        ).scalars()
    )
    units = _unit_names(db, emps)
    today = berlin_today()
    out = []
    for e in emps:
        rv = retention.review(db, e, today)
        if due_only and not (rv.due_on and rv.due_on <= today):
            continue
        out.append(
            DeletionCandidate(
                employee_id=e.id,
                name=e.display_name,
                personnel_number=e.personnel_number,
                org_unit_name=units.get(e.org_unit_id) if e.org_unit_id else None,
                employment_end=e.employment_end,
                due_on=rv.due_on,
                ready=rv.ready,
                open_checks=[c.label for c in rv.checks if not c.ok],
            )
        )
    return out


def _review_out(db: Session, principal: Principal, emp: Employee) -> ReviewOut:
    rv = retention.review(db, emp)
    holds = retention.active_holds(db, emp.id)
    names = _names(db, {h.created_by for h in holds})
    unit = db.get(OrgUnit, emp.org_unit_id) if emp.org_unit_id else None
    return ReviewOut(
        employee_id=emp.id,
        name=emp.display_name,
        personnel_number=emp.personnel_number,
        org_unit_name=unit.name if unit else None,
        employment_end=emp.employment_end,
        due_on=rv.due_on,
        ready=rv.ready,
        checks=[CheckOut(key=c.key, label=c.label, ok=c.ok, detail=c.detail) for c in rv.checks],
        holds=[
            HoldOut(
                id=h.id,
                reason=h.reason,
                review_on=h.review_on,
                created_at=h.created_at,
                created_by_name=names.get(h.created_by) if h.created_by else None,
            )
            for h in holds
        ],
        extracts=_extract_out(db, records.extracts(db, emp.id)),
        can_manage_holds=principal.has_system("retention.manage"),
    )


@router.get("/deletions/{employee_id}", response_model=ReviewOut)
def get_review(
    employee_id: uuid.UUID, principal: Principal = Depends(_deletion), db: Session = Depends(get_db)
) -> ReviewOut:
    emp = get_employee(db, principal, "deletion.execute", employee_id)
    return _review_out(db, principal, emp)


@router.post("/deletions/{employee_id}/execute", response_model=DeletionLogOut)
def execute_deletion(
    employee_id: uuid.UUID, body: ExecuteIn, principal: Principal = Depends(_deletion), db: Session = Depends(get_db)
) -> DeletionLogOut:
    emp = get_employee(db, principal, "deletion.execute", employee_id)
    entry = retention.execute(db, principal, emp, body.confirm)
    db.commit()
    return DeletionLogOut(
        id=entry.id,
        employee_id=entry.employee_id,
        deleted_at=entry.deleted_at,
        kind=entry.kind,
        rule=entry.rule,
        executed_by_name=principal.user.display_name,
        items=entry.items,
    )


@router.post("/deletions/{employee_id}/holds", response_model=ReviewOut, status_code=201)
def add_hold(
    employee_id: uuid.UUID,
    body: HoldIn,
    principal: Principal = Depends(_rules_manage),
    db: Session = Depends(get_db),
) -> ReviewOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise not_found()
    retention.add_hold(db, principal.actor, emp, body.reason, body.review_on)
    db.commit()
    return _review_out(db, principal, emp)


@router.post("/holds/{hold_id}/release", response_model=ReviewOut)
def release_hold(
    hold_id: uuid.UUID, body: ReasonIn, principal: Principal = Depends(_rules_manage), db: Session = Depends(get_db)
) -> ReviewOut:
    hold = db.get(LegalHold, hold_id)
    if hold is None:
        raise not_found()
    retention.release_hold(db, principal.actor, hold, body.reason)
    db.commit()
    emp = db.get(Employee, hold.employee_id)
    assert emp is not None
    return _review_out(db, principal, emp)


@router.get("/deletion-log", response_model=list[DeletionLogOut])
def deletion_log(
    limit: int = Query(200, ge=1, le=2000), principal: Principal = Depends(_logs), db: Session = Depends(get_db)
) -> list[DeletionLogOut]:
    rows = list(db.execute(select(DeletionLog).order_by(DeletionLog.deleted_at.desc()).limit(limit)).scalars())
    names = _names(db, {r.executed_by for r in rows})
    return [
        DeletionLogOut(
            id=r.id,
            employee_id=r.employee_id,
            deleted_at=r.deleted_at,
            kind=r.kind,
            rule=r.rule,
            executed_by_name=names.get(r.executed_by) if r.executed_by else None,
            items=r.items,
        )
        for r in rows
    ]


# --------------------------------------------------------------------------- Auszug und Behördenexport


def _extract_employee(db: Session, principal: Principal, employee_id: uuid.UUID) -> Employee:
    if principal.holds("record.extract"):
        return get_employee(db, principal, "record.extract", employee_id)
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise not_found()
    return emp


@router.get("/employees/{employee_id}/extracts", response_model=list[ExtractOut])
def list_extracts(
    employee_id: uuid.UUID, principal: Principal = Depends(_extract), db: Session = Depends(get_db)
) -> list[ExtractOut]:
    emp = _extract_employee(db, principal, employee_id)
    return _extract_out(db, records.extracts(db, emp.id))


@router.post("/employees/{employee_id}/extracts", response_model=None, status_code=201)
def create_extract(
    employee_id: uuid.UUID, body: ExtractIn, principal: Principal = Depends(_extract), db: Session = Depends(get_db)
) -> Response | list[ExtractOut]:
    """Auszug bzw. Behördenexport als PDF (Download); Verzicht liefert die aktualisierte Liste."""
    if body.kind == "behoerde":
        if not principal.has_system("record.authority"):
            raise forbidden()
        # Wer zusätzlich Auszüge erstellen darf, bleibt an seinen Geltungsbereich gebunden.
        emp = _extract_employee(db, principal, employee_id)
    else:
        if not principal.holds("record.extract"):
            raise forbidden()
        emp = get_employee(db, principal, "record.extract", employee_id)
    row, pdf = records.create(
        db, principal.actor, emp, body.kind, authority=body.authority, reference=body.reference, note=body.note
    )
    db.commit()
    if pdf is None:
        return _extract_out(db, records.extracts(db, emp.id))
    stem = ("Auszug-Vorsorgekartei-" if body.kind == "auszug" else "Vorsorgekartei-Behoerde-") + emp.personnel_number
    resp = download(pdf, "pdf", stem)
    resp.status_code = 201
    resp.headers["X-Extract-Id"] = str(row.id)
    return resp


# --------------------------------------------------------------------------- Prüfeinsicht des Datenschutzes


@router.post("/inspections", response_model=InspectionResult, status_code=201)
def inspect(
    body: InspectionIn, principal: Principal = Depends(_inspect), db: Session = Depends(get_db)
) -> InspectionResult:
    """Anlassbezogenes Lesen: eine Person über die Personalnummer, mit Anlass; jede Einsicht wird protokolliert."""
    reason = body.reason.strip()
    if len(reason) < 5:
        raise bad_request(
            "Bitte prüfen Sie die markierten Eingaben.", {"reason": "Bitte den Anlass der Einsicht angeben."}
        )
    emp = db.execute(
        select(Employee).where(func.lower(Employee.personnel_number) == body.personnel_number.strip().lower())
    ).scalar_one_or_none()
    if emp is None:
        raise bad_request(
            "Bitte prüfen Sie die markierten Eingaben.",
            {"personnel_number": "Keine beschäftigte Person mit dieser Personalnummer."},
        )
    row = PrivacyInspection(
        id=uuid.uuid4(),
        user_id=principal.user.id,
        employee_id=emp.id,
        reason=reason[:300],
        reference=(body.reference or "").strip()[:100] or None,
    )
    db.add(row)
    db.flush()
    audit.record(
        db,
        "privacy.inspected",
        principal.actor,
        object_type="employee",
        object_id=emp.id,
        details={"inspection_id": str(row.id)},
    )
    doc = records.document(records.load(db, emp), "auszug")
    doc.title = "Prüfeinsicht in die Vorsorgekartei"
    db.commit()
    db.refresh(row)
    return InspectionResult(
        inspection=InspectionOut(
            id=row.id,
            created_at=row.created_at,
            user_name=principal.user.display_name,
            employee_id=emp.id,
            reason=row.reason,
            reference=row.reference,
        ),
        record=document_out(doc),
    )


@router.get("/inspections", response_model=list[InspectionOut])
def list_inspections(
    limit: int = Query(200, ge=1, le=2000), principal: Principal = Depends(_logs), db: Session = Depends(get_db)
) -> list[InspectionOut]:
    rows = list(
        db.execute(select(PrivacyInspection).order_by(PrivacyInspection.created_at.desc()).limit(limit)).scalars()
    )
    names = _names(db, {r.user_id for r in rows})
    return [
        InspectionOut(
            id=r.id,
            created_at=r.created_at,
            user_name=names.get(r.user_id) if r.user_id else None,
            employee_id=r.employee_id,
            reason=r.reason,
            reference=r.reference,
        )
        for r in rows
    ]
