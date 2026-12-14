"""Dashboard der Personalabteilung und aggregierte Jahresvorschau (§6, §7.1, §10).

Die Jahresvorschau zählt nur – ohne Namen, Ablehnungen oder Vorsorgehistorie – und ist damit auch für die
datensparsame Planungsrolle (Arbeitsschutz) geeignet (A28).
"""

import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.authn.deps import require_object_permission, require_system
from app.authz.policy import case_condition, employee_condition
from app.authz.principal import Principal
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import CareCase, Employee, EmployeeProfile, Letter, Measure, OrgUnit
from app.services import employees as emp_svc

from .cases import worklist_filter

router = APIRouter(tags=["Übersicht"])
_dash = require_object_permission("dashboard.read")
_plan = require_system("planning.aggregate")


class Kpi(BaseModel):
    key: str
    label: str
    count: int


class DashboardOut(BaseModel):
    days: int
    kpis: list[Kpi]
    lights: dict[str, int]
    employee_clarifications: int
    letters_drafts: int | None = None
    letters_failed: int | None = None


_KPIS = (
    ("ueberfaellig", "Überfällig"),
    ("demnaechst", "Demnächst fällig"),
    ("erstvorsorge", "Erstvorsorge offen"),
    ("klaerfaelle", "Klärfälle"),
    ("offene_rueckmeldung", "Offene Rückmeldungen"),
    ("bescheinigung_fehlt", "Bescheinigung ausstehend"),
    ("konflikte", "Regelkonflikte"),
    ("nachgehend", "Nachgehende Vorsorge"),
    ("termin_erforderlich", "Neuer Termin erforderlich"),
)


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    days: int = Query(90, ge=1, le=730), principal: Principal = Depends(_dash), db: Session = Depends(get_db)
) -> DashboardOut:
    today = berlin_today()
    scope = case_condition(principal, "case.read")
    kpis = []
    for key, label in _KPIS:
        count = db.execute(
            select(func.count(CareCase.id))
            .join(Employee, Employee.id == CareCase.employee_id)
            .where(scope, worklist_filter(key, today, days))
        ).scalar_one()
        kpis.append(Kpi(key=key, label=label, count=count))
    lights = dict(
        db.execute(
            select(CareCase.light, func.count(CareCase.id))
            .join(Employee, Employee.id == CareCase.employee_id)
            .where(scope, CareCase.status != "beendet")
            .group_by(CareCase.light)
        ).all()
    )
    emps = db.execute(
        select(Employee)
        .options(selectinload(Employee.profiles).selectinload(EmployeeProfile.profile))
        .where(employee_condition(principal, "employee.read"), Employee.status != "ausgeschieden")
    ).scalars()
    clar = sum(1 for e in emps if emp_svc.clarifications(db, e, today))
    drafts = failed = None
    if principal.holds("letter.manage"):
        letter_scope = employee_condition(principal, "letter.manage")
        counts = dict(
            db.execute(
                select(Letter.status, func.count(Letter.id))
                .join(Employee, Employee.id == Letter.employee_id)
                .where(letter_scope, Letter.status.in_(("entwurf", "versandfehler")))
                .group_by(Letter.status)
            ).all()
        )
        drafts, failed = counts.get("entwurf", 0), counts.get("versandfehler", 0)
    return DashboardOut(
        days=days,
        kpis=kpis,
        lights={k or "ohne": v for k, v in lights.items()},
        employee_clarifications=clar,
        letters_drafts=drafts,
        letters_failed=failed,
    )


class MonthCell(BaseModel):
    month: str  # JJJJ-MM
    org_unit_id: uuid.UUID | None
    org_unit_name: str
    measure_code: str | None
    measure_title: str | None
    count: int
    overdue: int


class PlanningOut(BaseModel):
    start: date
    months: list[str]
    cells: list[MonthCell]
    undated: int
    overdue_total: int


@router.get("/planning/preview", response_model=PlanningOut)
def planning_preview(
    year: int | None = Query(None, ge=2000, le=2100),
    by_measure: bool = False,
    principal: Principal = Depends(_plan),
    db: Session = Depends(get_db),
) -> PlanningOut:
    """Rollierende Jahresvorschau (ohne `year`) bzw. Kalenderjahr: anstehende Maßnahmen je Monat und Bereich."""
    today = berlin_today()
    start = date(year, 1, 1) if year else today.replace(day=1)
    end = date(start.year + 1, start.month, 1)
    months = []
    cur = start
    while cur < end:
        months.append(cur.strftime("%Y-%m"))
        cur = (cur + timedelta(days=32)).replace(day=1)
    month_expr = func.to_char(CareCase.due_date, "YYYY-MM")
    cols = [month_expr, Employee.org_unit_id, OrgUnit.name]
    if by_measure:
        cols += [Measure.code, Measure.title]
    rows = db.execute(
        select(*cols, func.count(CareCase.id))
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .outerjoin(OrgUnit, OrgUnit.id == Employee.org_unit_id)
        .where(CareCase.status != "beendet", CareCase.due_date >= start, CareCase.due_date < end)
        .group_by(*cols)
    ).all()
    cells = [
        MonthCell(
            month=r[0],
            org_unit_id=r[1],
            org_unit_name=r[2] or "ohne Einheit",
            measure_code=r[3] if by_measure else None,
            measure_title=r[4] if by_measure else None,
            count=r[-1],
            overdue=0,
        )
        for r in rows
    ]
    undated = db.execute(
        select(func.count(CareCase.id)).where(CareCase.status != "beendet", CareCase.due_date.is_(None))
    ).scalar_one()
    overdue = db.execute(
        select(func.count(CareCase.id)).where(CareCase.status != "beendet", CareCase.due_date < today)
    ).scalar_one()
    return PlanningOut(start=start, months=months, cells=cells, undated=undated, overdue_total=overdue)
