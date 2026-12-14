"""Betriebsarzt: zugewiesene Fälle datensparsam einsehen und Durchführung quittieren (§4, §7.2).

Angezeigt werden nur die erforderlichen Angaben: Name, Personalnummer als Identitätsmerkmal, Anlass, Typ,
Fälligkeit und ob bereits quittiert wurde. Keine Ablehnungen, keine Angebotshistorie, keine Bescheinigungen
der Personalabteilung. Die Quittierung prüft app/services/completions.py für jeden Zugangsweg.
"""

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import PHYSICIAN_PERMISSION, case_condition, get_case
from app.authz.principal import Principal
from app.core.errors import bad_request, not_found
from app.db.session import get_db
from app.models import CareCase, Completion, Employee, Measure
from app.schemas.health import CompletionIn, CorrectionIn
from app.services import completions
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
    comps = db.execute(
        select(Completion)
        .where(Completion.case_id == case.id, Completion.source != "hr_nachweis")
        .order_by(Completion.performed_on.desc())
        .limit(5)
    ).scalars()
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
