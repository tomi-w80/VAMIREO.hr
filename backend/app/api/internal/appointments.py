"""Termine: Ort, Dienst, Kapazität, Bündelung mehrerer Anlässe, Änderung und Absage (Pflichtenheft §7, A13, A25).

Termine selbst sind Organisationsdaten (Systemrecht). Zugeordnete Fälle werden nur angezeigt, soweit die
Person sie über ihren Geltungsbereich sehen darf; die übrigen erscheinen nur als Anzahl.
"""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.policy import case_condition, get_case
from app.authz.principal import Principal
from app.core.errors import conflict, forbidden, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import (
    Appointment,
    AppointmentCase,
    AppointmentChange,
    CareCase,
    Employee,
    Location,
    Measure,
    Provider,
    User,
)
from app.models.letters import ACTIVE_ASSIGNMENT_STATUSES
from app.schemas.letters import (
    AppointmentChangeOut,
    AppointmentChangeResult,
    AppointmentIn,
    AppointmentListItem,
    AppointmentOut,
    AppointmentReasonIn,
    AppointmentUpdate,
    AssignIn,
    AssignmentOut,
    AssignmentStatusIn,
    AssignOut,
    WarningOut,
)
from app.services import appointments as svc

router = APIRouter(prefix="/appointments", tags=["Termine"])
_read = require_system("appointment.read")
_manage = require_system("appointment.manage")


def _data(body: AppointmentIn) -> svc.AppointmentData:
    return svc.AppointmentData(
        provider_id=body.provider_id,
        day=body.day,
        start_time=body.start_time,
        end_time=body.end_time,
        place=body.place.strip(),
        location_id=body.location_id,
        capacity=body.capacity,
        note=(body.note or "").strip() or None,
    )


def _counts(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not ids:
        return {}
    return dict(
        db.execute(
            select(AppointmentCase.appointment_id, func.count())
            .where(AppointmentCase.appointment_id.in_(ids), AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES))
            .group_by(AppointmentCase.appointment_id)
        ).all()
    )


def _list_item(
    a: Appointment, provider: str, location: str | None, assigned: int, warnings: list[svc.Warning] | None = None
) -> dict:
    return {
        "id": a.id,
        "provider_id": a.provider_id,
        "provider_name": provider,
        "day": a.day,
        "start_time": a.start_time,
        "end_time": a.end_time,
        "place": a.place,
        "location_name": location,
        "capacity": a.capacity,
        "status": a.status,
        "assigned": assigned,
        "warnings": [WarningOut(code=w.code, text=w.text, case_id=w.case_id) for w in warnings or []],
    }


@router.get("", response_model=list[AppointmentListItem])
def list_appointments(
    date_from: date | None = None,
    date_to: date | None = None,
    provider_id: uuid.UUID | None = None,
    status: str | None = Query(None, pattern="^(geplant|verschoben|abgesagt)$"),
    _: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> list[AppointmentListItem]:
    start = date_from or berlin_today() - timedelta(days=30)
    stmt = (
        select(Appointment, Provider.name, Location.name)
        .join(Provider, Provider.id == Appointment.provider_id)
        .outerjoin(Location, Location.id == Appointment.location_id)
        .where(Appointment.day >= start)
    )
    if date_to:
        stmt = stmt.where(Appointment.day <= date_to)
    if provider_id:
        stmt = stmt.where(Appointment.provider_id == provider_id)
    if status:
        stmt = stmt.where(Appointment.status == status)
    rows = db.execute(stmt.order_by(Appointment.day, Appointment.start_time).limit(1000)).all()
    counts = _counts(db, [r[0].id for r in rows])
    return [
        AppointmentListItem(
            **_list_item(a, p, loc, counts.get(a.id, 0), svc.warnings_for(db, a) if a.status != "abgesagt" else [])
        )
        for a, p, loc in rows
    ]


def _detail(db: Session, principal: Principal, a: Appointment) -> AppointmentOut:
    from app.api.internal.letters import letter_items

    provider = db.get(Provider, a.provider_id)
    location = db.get(Location, a.location_id) if a.location_id else None
    visible = case_condition(principal, "case.read")
    rows = db.execute(
        select(AppointmentCase, CareCase, Employee, Measure)
        .join(CareCase, CareCase.id == AppointmentCase.case_id)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(AppointmentCase.appointment_id == a.id, visible)
        .order_by(Employee.last_name, Employee.first_name, Measure.title)
    ).all()
    total = db.execute(
        select(func.count()).select_from(AppointmentCase).where(AppointmentCase.appointment_id == a.id)
    ).scalar_one()
    changes = db.execute(
        select(AppointmentChange, User)
        .outerjoin(User, User.id == AppointmentChange.changed_by)
        .where(AppointmentChange.appointment_id == a.id)
        .order_by(AppointmentChange.created_at.desc())
    ).all()
    assigned = sum(1 for ac, *_ in rows if ac.status in ACTIVE_ASSIGNMENT_STATUSES)
    hidden_active = (
        db.execute(
            select(func.count())
            .select_from(AppointmentCase)
            .where(AppointmentCase.appointment_id == a.id, AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES))
        ).scalar_one()
        - assigned
    )
    return AppointmentOut(
        **_list_item(
            a,
            provider.name if provider else "",
            location.name if location else None,
            assigned + hidden_active,
            svc.warnings_for(db, a) if a.status != "abgesagt" else [],
        ),
        note=a.note,
        version=a.version,
        assignments=[
            AssignmentOut(
                id=ac.id,
                case_id=c.id,
                employee_id=e.id,
                employee_name=e.display_name,
                personnel_number=e.personnel_number,
                measure_title=m.title,
                type=c.type,
                due_date=c.due_date,
                status=ac.status,
                status_changed_at=ac.status_changed_at,
            )
            for ac, c, e, m in rows
        ],
        hidden_assignments=total - len(rows),
        changes=[
            AppointmentChangeOut(
                kind=ch.kind,
                before=ch.before,
                after=ch.after,
                reason=ch.reason,
                changed_at=ch.created_at,
                changed_by_name=user.display_name if user else None,
            )
            for ch, user in changes
        ],
        letters=letter_items(db, principal, appointment_id=a.id) if principal.holds("letter.manage") else [],
    )


@router.post("", response_model=AppointmentOut, status_code=201)
def create_appointment(
    body: AppointmentIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> AppointmentOut:
    a = svc.create(db, principal.actor, _data(body))
    db.commit()
    return _detail(db, principal, a)


@router.get("/{appointment_id}", response_model=AppointmentOut)
def get_appointment(
    appointment_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)
) -> AppointmentOut:
    return _detail(db, principal, svc.get(db, appointment_id))


@router.put("/{appointment_id}", response_model=AppointmentChangeResult)
def update_appointment(
    appointment_id: uuid.UUID,
    body: AppointmentUpdate,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> AppointmentChangeResult:
    a = svc.get(db, appointment_id)
    if a.version != body.version:
        raise conflict()
    result = svc.update(db, principal.actor, a, _data(body), body.reason)
    db.commit()
    notices = result.get("notices", [])
    msg = "Der Termin wurde gespeichert."
    if notices:
        msg += f" {len(notices)} Änderungsmitteilung(en) wurden als Entwurf angelegt und müssen freigegeben werden."
    return AppointmentChangeResult(message=msg, notices=notices)


@router.post("/{appointment_id}/cancel", response_model=AppointmentChangeResult)
def cancel_appointment(
    appointment_id: uuid.UUID,
    body: AppointmentReasonIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> AppointmentChangeResult:
    a = svc.get(db, appointment_id)
    result = svc.cancel(db, principal.actor, a, body.reason)
    db.commit()
    notices = result.get("notices", [])
    msg = "Der Termin wurde abgesagt. Die Fälle bleiben offen; die Fälligkeit ändert sich nicht."
    if notices:
        msg += f" {len(notices)} Absage(n) wurden als Entwurf angelegt und müssen freigegeben werden."
    return AppointmentChangeResult(message=msg, notices=notices)


@router.post("/{appointment_id}/cases", response_model=AssignOut)
def assign_cases(
    appointment_id: uuid.UUID,
    body: AssignIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> AssignOut:
    if not principal.holds("case.manage"):
        raise forbidden()
    a = svc.get(db, appointment_id)
    cases = [get_case(db, principal, "case.manage", cid) for cid in dict.fromkeys(body.case_ids)]
    result = svc.assign(db, principal.actor, a, cases)
    db.commit()
    return AssignOut(
        assigned=result.assigned,
        warnings=[WarningOut(code=w.code, text=w.text, case_id=w.case_id) for w in result.warnings],
    )


@router.put("/{appointment_id}/cases/{assignment_id}", response_model=AppointmentOut)
def set_assignment_status(
    appointment_id: uuid.UUID,
    assignment_id: uuid.UUID,
    body: AssignmentStatusIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    a = svc.get(db, appointment_id)
    ac = db.get(AppointmentCase, assignment_id)
    if ac is None or ac.appointment_id != a.id:
        raise not_found()
    get_case(db, principal, "case.manage", ac.case_id)
    if body.status == "geplant" and a.status == "abgesagt":
        raise conflict("Der Termin ist abgesagt.", code="appointment_cancelled")
    svc.set_assignment_status(db, principal.actor, ac, body.status)
    db.commit()
    return _detail(db, principal, a)
