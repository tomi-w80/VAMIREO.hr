"""Betriebsarzt: zugewiesene Fälle datensparsam einsehen und Durchführung quittieren (§4, §7.2).

Angezeigt werden nur die erforderlichen Angaben: Name, Personalnummer als Identitätsmerkmal, Anlass, Typ,
Fälligkeit und ob bereits quittiert wurde. Keine Ablehnungen, keine Angebotshistorie, keine Bescheinigungen
der Personalabteilung. Die Quittierung prüft app/services/completions.py für jeden Zugangsweg.
"""

import uuid
from datetime import date, datetime, time

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import PHYSICIAN_PERMISSION, case_condition, get_case, own_provider_ids
from app.authz.principal import Principal
from app.core.errors import bad_request, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import (
    Appointment,
    AppointmentCase,
    CareCase,
    Certificate,
    Completion,
    Employee,
    Letter,
    LetterCase,
    LetterQrCode,
    Measure,
    Provider,
)
from app.models.letters import ACTIVE_ASSIGNMENT_STATUSES
from app.schemas.health import CompletionIn, CorrectionIn, NextDateMode
from app.services import audit, certificates, completions, qrcodes
from app.services.completions import CompletionInput

router = APIRouter(prefix="/physician", tags=["Betriebsarzt"])
_phys = require_object_permission(PHYSICIAN_PERMISSION)


class OwnCompletion(BaseModel):
    id: uuid.UUID
    performed_on: date
    next_date: date | None
    next_date_mode: str
    source: str
    created_at: datetime
    superseded_at: datetime | None
    own: bool
    letter_reference: str | None = None
    has_certificate: bool = False


class PhysicianCase(BaseModel):
    id: uuid.UUID
    employee_name: str
    personnel_number: str
    measure_title: str
    measure_code: str
    type: str
    status: str
    due_date: date | None
    completions: list[OwnCompletion]


def _cases(db: Session, principal: Principal, stmt):  # noqa: ANN001, ANN202
    return db.execute(
        stmt.join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(case_condition(principal, PHYSICIAN_PERMISSION))
    ).all()


def _out(db: Session, principal: Principal, case: CareCase, emp: Employee, measure: Measure) -> PhysicianCase:
    comps = list(
        db.execute(
            select(Completion)
            .where(Completion.case_id == case.id, Completion.source != "hr_nachweis")
            .order_by(Completion.performed_on.desc())
            .limit(5)
        ).scalars()
    )
    refs = dict(
        db.execute(
            select(Letter.id, Letter.reference).where(Letter.id.in_([c.letter_id for c in comps if c.letter_id]))
        ).all()
    )
    with_file = set(
        db.execute(
            select(Certificate.completion_id).where(
                Certificate.completion_id.in_([c.id for c in comps]), Certificate.removed_at.is_(None)
            )
        ).scalars()
    )
    return PhysicianCase(
        id=case.id,
        employee_name=emp.display_name,
        personnel_number=emp.personnel_number,
        measure_title=measure.title,
        measure_code=measure.code,
        type=case.type,
        status=case.status,
        due_date=case.due_date,
        completions=[
            OwnCompletion(
                id=c.id,
                performed_on=c.performed_on,
                next_date=c.next_date,
                next_date_mode=c.next_date_mode,
                source=c.source,
                created_at=c.created_at,
                superseded_at=c.superseded_at,
                own=c.recorded_by == principal.user.id,
                letter_reference=refs.get(c.letter_id) if c.letter_id else None,
                has_certificate=c.id in with_file,
            )
            for c in comps
        ],
    )


@router.get("/cases", response_model=list[PhysicianCase])
def my_cases(
    q: str | None = Query(None, max_length=100),
    principal: Principal = Depends(_phys),
    db: Session = Depends(get_db),
) -> list[PhysicianCase]:
    """Offene Fälle der eigenen Dienste; Suche nach Name oder Personalnummer (autorisierte Suche, §7.2 Nr. 2)."""
    stmt = select(CareCase, Employee, Measure).where(CareCase.status != "beendet")
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Employee.last_name.ilike(like), Employee.first_name.ilike(like), Employee.personnel_number.ilike(like))
        )
    rows = _cases(db, principal, stmt.order_by(CareCase.due_date.asc().nulls_last()).limit(200))
    return [_out(db, principal, c, e, m) for c, e, m in rows]


def _one(db: Session, principal: Principal, case_id: uuid.UUID) -> PhysicianCase:
    rows = _cases(db, principal, select(CareCase, Employee, Measure).where(CareCase.id == case_id))
    if not rows:
        raise not_found()
    c, e, m = rows[0]
    return _out(db, principal, c, e, m)


@router.get("/cases/{case_id}", response_model=PhysicianCase)
def one(case_id: uuid.UUID, principal: Principal = Depends(_phys), db: Session = Depends(get_db)) -> PhysicianCase:
    return _one(db, principal, case_id)


def _input(body: CompletionIn) -> CompletionInput:
    return CompletionInput(
        performed_on=body.performed_on,
        next_date=body.next_date,
        next_date_mode=body.next_date_mode,
        idempotency_key=body.idempotency_key,
    )


@router.post("/cases/{case_id}/completions", response_model=PhysicianCase, status_code=201)
def confirm(
    case_id: uuid.UUID,
    body: CompletionIn,
    mobile: bool = False,
    principal: Principal = Depends(_phys),
    db: Session = Depends(get_db),
) -> PhysicianCase:
    """Ausdrückliche Bestätigung je Anlass. Wiederholte Übermittlung mit gleichem Schlüssel ist idempotent."""
    case = get_case(db, principal, PHYSICIAN_PERMISSION, case_id)
    completions.confirm(db, principal, case, _input(body), mobile=mobile)
    db.commit()
    return _one(db, principal, case_id)


@router.post("/cases/{case_id}/completions/{comp_id}/correct", response_model=PhysicianCase)
def correct(
    case_id: uuid.UUID,
    comp_id: uuid.UUID,
    body: CorrectionIn,
    principal: Principal = Depends(_phys),
    db: Session = Depends(get_db),
) -> PhysicianCase:
    case = get_case(db, principal, PHYSICIAN_PERMISSION, case_id)
    comp = db.get(Completion, comp_id)
    if comp is None or comp.case_id != case.id:
        raise not_found()
    if not body.withdraw and body.data is None:
        raise bad_request("Bitte die berichtigten Angaben eintragen oder die Quittierung zurücknehmen.")
    completions.correct(
        db,
        principal,
        case,
        comp,
        None if body.withdraw else _input(body.data),  # type: ignore[arg-type]
        body.reason,
    )
    db.commit()
    return _one(db, principal, case_id)


# --- Mobile Quittierung: QR-Code, Referenzsuche, Terminliste (§7.2) --------------------------------------


class AppointmentInfo(BaseModel):
    day: date
    start_time: time | None
    end_time: time | None
    place: str


class LetterView(BaseModel):
    """Nur erforderliche Angaben nach Berechtigungsprüfung (§7.2 Nr. 3) – keine Angebots- oder HR-Daten."""

    letter_id: uuid.UUID
    reference: str
    employee_name: str
    personnel_number: str
    appointment: AppointmentInfo | None
    qr_status: str | None
    qr_valid_until: date | None
    cases: list[PhysicianCase]


class ConfirmItem(BaseModel):
    model_config = ConfigDict(extra="forbid")  # keine Diagnosen, Befunde oder Freitexte (§7.2 Nr. 4)

    case_id: uuid.UUID
    performed_on: date
    next_date_mode: NextDateMode
    next_date: date | None = None
    idempotency_key: str = Field(min_length=8, max_length=200)


class ConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ConfirmItem] = Field(min_length=1, max_length=20)


class ConfirmResult(BaseModel):
    view: LetterView
    created: list[uuid.UUID]
    already: list[uuid.UUID]


_LOOKUP_STATUSES = ("freigegeben", "versandt", "anders_uebermittelt", "versandfehler")


def _letter_view(db: Session, principal: Principal, letter: Letter, qr: LetterQrCode | None) -> LetterView:
    """Anlässe des Schreibens, für die der Betriebsarzt zuständig ist. Keine → 404 wie unbekannt (A19)."""
    rows = _cases(
        db,
        principal,
        select(CareCase, Employee, Measure)
        .join(LetterCase, LetterCase.case_id == CareCase.id)
        .where(LetterCase.letter_id == letter.id),
    )
    if not rows or letter.status not in _LOOKUP_STATUSES:
        raise not_found()
    emp = rows[0][1]
    appt = db.get(Appointment, letter.appointment_id) if letter.appointment_id else None
    st = qrcodes.state(db, qr, letter) if qr else None
    return LetterView(
        letter_id=letter.id,
        reference=letter.reference,
        employee_name=emp.display_name,
        personnel_number=emp.personnel_number,
        appointment=AppointmentInfo(day=appt.day, start_time=appt.start_time, end_time=appt.end_time, place=appt.place)
        if appt and appt.status != "abgesagt"
        else None,
        qr_status=st.status if st else None,
        qr_valid_until=st.valid_until if st else None,
        cases=[_out(db, principal, c, e, m) for c, e, m in rows],
    )


def _confirm_items(
    db: Session, principal: Principal, letter: Letter, view: LetterView, body: ConfirmIn
) -> tuple[list[uuid.UUID], list[uuid.UUID]]:
    """Ausdrückliche Bestätigung je Anlass; nicht gewählte Anlässe bleiben offen (A21). Alles oder nichts."""
    allowed = {c.id for c in view.cases}
    created: list[uuid.UUID] = []
    already: list[uuid.UUID] = []
    if len({i.case_id for i in body.items}) != len(body.items):
        raise bad_request("Jeder Anlass darf nur einmal bestätigt werden.")
    for item in body.items:
        if item.case_id not in allowed:
            raise not_found()
        case = get_case(db, principal, PHYSICIAN_PERMISSION, item.case_id)
        _, is_new = completions.confirm(
            db,
            principal,
            case,
            CompletionInput(
                performed_on=item.performed_on,
                next_date=item.next_date,
                next_date_mode=item.next_date_mode,
                idempotency_key=item.idempotency_key,
                invitation_id=letter.id,
            ),
            mobile=True,
        )
        (created if is_new else already).append(item.case_id)
    return created, already


@router.get("/qr/{token}", response_model=LetterView)
def resolve_qr(token: str, principal: Principal = Depends(_phys), db: Session = Depends(get_db)) -> LetterView:
    """Gescannter Code → Person und Anlässe. Unbekannt, fremde Praxis oder Vorschau: 404 (A19)."""
    qr, letter = qrcodes.find(db, token)
    view = _letter_view(db, principal, letter, qr)  # erst Zuständigkeit, dann Gültigkeit
    qrcodes.require_usable(db, qr, letter)
    audit.record(db, "qr.resolved", principal.actor, object_type="letter", object_id=letter.id)
    db.commit()
    return view


@router.post("/qr/{token}/confirm", response_model=ConfirmResult)
def confirm_qr(
    token: str, body: ConfirmIn, principal: Principal = Depends(_phys), db: Session = Depends(get_db)
) -> ConfirmResult:
    """Quittierung über den QR-Code. Gesperrte oder abgelaufene Codes speichern nichts (A29)."""
    qr, letter = qrcodes.find(db, token)
    view = _letter_view(db, principal, letter, qr)
    qrcodes.require_usable(db, qr, letter)
    created, already = _confirm_items(db, principal, letter, view, body)
    db.commit()
    return ConfirmResult(view=_letter_view(db, principal, letter, qr), created=created, already=already)


def _by_reference(db: Session, reference: str) -> Letter:
    letter = db.execute(select(Letter).where(Letter.reference == reference.strip().upper())).scalar_one_or_none()
    if letter is None:
        raise not_found()
    return letter


@router.get("/letters/{reference}", response_model=LetterView)
def lookup_reference(
    reference: str, principal: Principal = Depends(_phys), db: Session = Depends(get_db)
) -> LetterView:
    """Autorisierte Suche über die Referenz – auch bei abgelaufenem oder gesperrtem Code (§7.2 Nr. 2)."""
    letter = _by_reference(db, reference)
    view = _letter_view(db, principal, letter, qrcodes.latest_for_letter(db, letter.id))
    audit.record(db, "letter.looked_up", principal.actor, object_type="letter", object_id=letter.id)
    db.commit()
    return view


@router.post("/letters/{reference}/confirm", response_model=ConfirmResult)
def confirm_reference(
    reference: str, body: ConfirmIn, principal: Principal = Depends(_phys), db: Session = Depends(get_db)
) -> ConfirmResult:
    letter = _by_reference(db, reference)
    qr = qrcodes.latest_for_letter(db, letter.id)
    view = _letter_view(db, principal, letter, qr)
    created, already = _confirm_items(db, principal, letter, view, body)
    db.commit()
    return ConfirmResult(view=_letter_view(db, principal, letter, qr), created=created, already=already)


class PersonOnDay(BaseModel):
    employee_name: str
    personnel_number: str
    letter_reference: str | None
    cases: list[PhysicianCase]


class PhysicianAppointment(BaseModel):
    id: uuid.UUID
    day: date
    start_time: time | None
    end_time: time | None
    place: str
    provider_name: str
    people: list[PersonOnDay]


@router.get("/appointments", response_model=list[PhysicianAppointment])
def my_appointments(
    day: date | None = None, principal: Principal = Depends(_phys), db: Session = Depends(get_db)
) -> list[PhysicianAppointment]:
    """Eigene Terminliste eines Tages (§7.2 Nr. 2): nur Termine der eigenen Dienste und deren Anlässe."""
    day = day or berlin_today()
    appts = db.execute(
        select(Appointment, Provider)
        .join(Provider, Provider.id == Appointment.provider_id)
        .where(
            Appointment.day == day,
            Appointment.status != "abgesagt",
            Appointment.provider_id.in_(own_provider_ids(principal)),
        )
        .order_by(Appointment.start_time.asc().nulls_last(), Appointment.place)
    ).all()
    out: list[PhysicianAppointment] = []
    for a, provider in appts:
        rows = _cases(
            db,
            principal,
            select(CareCase, Employee, Measure)
            .join(AppointmentCase, AppointmentCase.case_id == CareCase.id)
            .where(
                AppointmentCase.appointment_id == a.id,
                AppointmentCase.status.in_((*ACTIVE_ASSIGNMENT_STATUSES, "wahrgenommen")),
            )
            .order_by(Employee.last_name, Employee.first_name),
        )
        people: dict[uuid.UUID, PersonOnDay] = {}
        for c, e, m in rows:
            if e.id not in people:
                ref = db.execute(
                    select(Letter.reference)
                    .where(
                        Letter.appointment_id == a.id,
                        Letter.employee_id == e.id,
                        Letter.status.in_(_LOOKUP_STATUSES),
                    )
                    .order_by(Letter.created_at.desc())
                    .limit(1)
                ).scalar_one_or_none()
                people[e.id] = PersonOnDay(
                    employee_name=e.display_name, personnel_number=e.personnel_number, letter_reference=ref, cases=[]
                )
            people[e.id].cases.append(_out(db, principal, c, e, m))
        out.append(
            PhysicianAppointment(
                id=a.id,
                day=a.day,
                start_time=a.start_time,
                end_time=a.end_time,
                place=a.place,
                provider_name=provider.name,
                people=list(people.values()),
            )
        )
    return out


@router.post("/cases/{case_id}/completions/{comp_id}/certificate", response_model=PhysicianCase, status_code=201)
async def upload_certificate(
    case_id: uuid.UUID,
    comp_id: uuid.UUID,
    file: UploadFile = File(...),
    certificate_date: date | None = Form(None),
    principal: Principal = Depends(_phys),
    db: Session = Depends(get_db),
) -> PhysicianCase:
    """Arbeitgeberseitige Bescheinigung zur eigenen Quittierung hochladen (z. B. Foto in der App, §7.2)."""
    case = get_case(db, principal, PHYSICIAN_PERMISSION, case_id)
    comp = db.get(Completion, comp_id)
    if comp is None or comp.case_id != case.id:
        raise not_found()
    data = await file.read(certificates.MAX_BYTES + 1)
    certificates.upload(db, principal, case, comp, data, certificate_date)
    db.commit()
    return _one(db, principal, case_id)
