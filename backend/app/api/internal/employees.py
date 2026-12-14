"""Beschäftigte, Profilzuordnungen und CSV-Import (§3.1, §3.2)."""

import json
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.authn.deps import require_object_permission, require_system
from app.authz.policy import case_condition, covers_unit, employee_condition, get_employee
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import ActivityProfile, CareCase, Employee, EmployeeProfile, Location, OrgUnit
from app.schemas.health import (
    EmployeeIn,
    EmployeeListItem,
    EmployeeOut,
    EmployeeProfileEnd,
    EmployeeProfileIn,
    EmployeeProfileOut,
    EmployeeUpdate,
    ImportOut,
    ImportRowOut,
)
from app.services import employees as svc

router = APIRouter(prefix="/employees", tags=["Beschäftigte"])
_read = require_object_permission("employee.read")
_manage = require_object_permission("employee.manage")
_import = require_system("employee.import")

_LIGHT_ORDER = {"rot": 0, "grau": 1, "gelb": 2, "gruen": 3}


def _names(db: Session) -> tuple[dict[uuid.UUID, str], dict[uuid.UUID, str]]:
    units = {u.id: u.name for u in db.execute(select(OrgUnit)).scalars()}
    locs = {loc.id: loc.name for loc in db.execute(select(Location)).scalars()}
    return units, locs


def _profiles_out(emp: Employee) -> list[EmployeeProfileOut]:
    today = berlin_today()
    return sorted(
        (
            EmployeeProfileOut(
                id=ep.id,
                profile_id=ep.profile_id,
                profile_name=ep.profile.name,
                valid_from=ep.valid_from,
                valid_until=ep.valid_until,
                is_primary=ep.is_primary,
                active=not (ep.valid_until and ep.valid_until < today),
            )
            for ep in emp.profiles
        ),
        key=lambda x: (not x.active, not x.is_primary, x.profile_name),
    )


def _worst(db: Session, principal: Principal, emp_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    """Schlechteste Ampel je Person – nur mit Recht auf die Vorsorgekartei bzw. den Handlungsstatus."""
    perm = (
        "case.read"
        if principal.holds("case.read")
        else "case.read_status"
        if principal.holds("case.read_status")
        else None
    )
    if perm is None or not emp_ids:
        return {}
    rows = db.execute(
        select(CareCase.employee_id, CareCase.light)
        .join(Employee, Employee.id == CareCase.employee_id)
        .where(CareCase.employee_id.in_(emp_ids), CareCase.status != "beendet", case_condition(principal, perm))
    ).all()
    worst: dict[uuid.UUID, str] = {}
    for emp_id, light in rows:
        if light and (emp_id not in worst or _LIGHT_ORDER[light] < _LIGHT_ORDER[worst[emp_id]]):
            worst[emp_id] = light
    return worst


@router.get("", response_model=list[EmployeeListItem])
def list_employees(
    q: str | None = Query(None, max_length=100),
    org_unit_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    status: str | None = Query(None, pattern="^(geplant|aktiv|ausgeschieden)$"),
    clarification: bool = False,
    principal: Principal = Depends(_read),
    db: Session = Depends(get_db),
) -> list[EmployeeListItem]:
    stmt = (
        select(Employee)
        .options(selectinload(Employee.profiles).selectinload(EmployeeProfile.profile))
        .where(employee_condition(principal, "employee.read"))
        .order_by(Employee.last_name, Employee.first_name)
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Employee.last_name.ilike(like), Employee.first_name.ilike(like), Employee.personnel_number.ilike(like))
        )
    if org_unit_id:
        stmt = stmt.where(Employee.org_unit_id == org_unit_id)
    if location_id:
        stmt = stmt.where(Employee.location_id == location_id)
    if status:
        stmt = stmt.where(Employee.status == status)
    emps = list(db.execute(stmt.limit(2000)).scalars())
    units, locs = _names(db)
    worst = _worst(db, principal, [e.id for e in emps])
    today = berlin_today()
    result = []
    for e in emps:
        clar = svc.clarifications(db, e, today)
        if clarification and not clar:
            continue
        result.append(
            EmployeeListItem(
                id=e.id,
                personnel_number=e.personnel_number,
                first_name=e.first_name,
                last_name=e.last_name,
                org_unit_name=units.get(e.org_unit_id) if e.org_unit_id else None,
                location_name=locs.get(e.location_id) if e.location_id else None,
                status=e.status,
                profile_names=[p.profile.name for p in e.profiles if not (p.valid_until and p.valid_until < today)],
                clarifications=clar,
                worst_light=worst.get(e.id),
            )
        )
    return result


def _out(db: Session, principal: Principal, emp: Employee) -> EmployeeOut:
    units, locs = _names(db)
    unit = db.get(OrgUnit, emp.org_unit_id) if emp.org_unit_id else None
    today = berlin_today()
    return EmployeeOut(
        id=emp.id,
        personnel_number=emp.personnel_number,
        salutation=emp.salutation,
        first_name=emp.first_name,
        last_name=emp.last_name,
        email=emp.email,
        street=emp.street,
        postal_code=emp.postal_code,
        city=emp.city,
        org_unit_id=emp.org_unit_id,
        location_id=emp.location_id,
        org_unit_name=units.get(emp.org_unit_id) if emp.org_unit_id else None,
        location_name=locs.get(emp.location_id) if emp.location_id else None,
        employment_start=emp.employment_start,
        employment_end=emp.employment_end,
        status=emp.status,
        version=emp.version,
        profiles=_profiles_out(emp),
        profile_names=[p.profile.name for p in emp.profiles if not (p.valid_until and p.valid_until < today)],
        clarifications=svc.clarifications(db, emp, today),
        worst_light=_worst(db, principal, [emp.id]).get(emp.id),
        can_manage=covers_unit(principal, "employee.manage", unit)
        or (unit is None and covers_unit(principal, "employee.manage", None)),
        can_read_cases=principal.holds("case.read") and covers_unit(principal, "case.read", unit),
    )


def _check_unit(db: Session, principal: Principal, org_unit_id: uuid.UUID | None) -> None:
    unit = db.get(OrgUnit, org_unit_id) if org_unit_id else None
    if org_unit_id and unit is None:
        raise bad_request("Organisationseinheit unbekannt.", {"org_unit_id": "Unbekannt"})
    if not covers_unit(principal, "employee.manage", unit):
        raise forbidden("Sie dürfen Beschäftigte nur in Ihrem Bereich pflegen.")


@router.post("", response_model=EmployeeOut, status_code=201)
def create_employee(
    body: EmployeeIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> EmployeeOut:
    _check_unit(db, principal, body.org_unit_id)
    emp = svc.save(db, principal.actor, None, body.model_dump())
    db.commit()
    return _out(db, principal, get_employee(db, principal, "employee.manage", emp.id))


@router.get("/{emp_id}", response_model=EmployeeOut)
def get_one(emp_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> EmployeeOut:
    return _out(db, principal, get_employee(db, principal, "employee.read", emp_id))


@router.put("/{emp_id}", response_model=EmployeeOut)
def update_employee(
    emp_id: uuid.UUID, body: EmployeeUpdate, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> EmployeeOut:
    emp = get_employee(db, principal, "employee.manage", emp_id)
    if emp.version != body.version:
        raise conflict()
    _check_unit(db, principal, body.org_unit_id)
    svc.save(db, principal.actor, emp, body.model_dump(exclude={"version"}))
    db.commit()
    return _out(db, principal, get_employee(db, principal, "employee.read", emp_id))


@router.post("/{emp_id}/profiles", response_model=EmployeeOut)
def add_profile(
    emp_id: uuid.UUID, body: EmployeeProfileIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> EmployeeOut:
    emp = get_employee(db, principal, "employee.manage", emp_id)
    prof = db.get(ActivityProfile, body.profile_id)
    if prof is None:
        raise not_found()
    svc.assign_profile(
        db,
        principal.actor,
        emp,
        prof,
        valid_from=body.valid_from,
        valid_until=body.valid_until,
        is_primary=body.is_primary,
    )
    db.commit()
    return _out(db, principal, get_employee(db, principal, "employee.read", emp_id))


@router.post("/{emp_id}/profiles/{ep_id}/end", response_model=EmployeeOut)
def end_profile(
    emp_id: uuid.UUID,
    ep_id: uuid.UUID,
    body: EmployeeProfileEnd,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> EmployeeOut:
    emp = get_employee(db, principal, "employee.manage", emp_id)
    ep = next((x for x in emp.profiles if x.id == ep_id), None)
    if ep is None:
        raise not_found()
    svc.end_profile(db, principal.actor, emp, ep, body.valid_until)
    db.commit()
    return _out(db, principal, get_employee(db, principal, "employee.read", emp_id))


# --- CSV-Import ---


@router.post("/import", response_model=ImportOut)
async def import_csv(
    file: UploadFile = File(...),
    mapping: str = Form("{}"),
    apply: bool = Form(False),
    principal: Principal = Depends(_import),
    db: Session = Depends(get_db),
) -> ImportOut:
    """Vorschau (apply=false) bzw. Übernahme. Ohne Zuordnung wird eine Zuordnung vorgeschlagen."""
    if not covers_unit(principal, "employee.manage", None):
        raise forbidden("Der Import erfordert das Recht, Beschäftigte aller Bereiche zu pflegen.")
    raw = await file.read(svc.MAX_IMPORT_BYTES + 1)
    headers, _rows = svc.parse_csv(raw)
    try:
        chosen = {k: v for k, v in json.loads(mapping or "{}").items() if v}
    except (ValueError, AttributeError) as exc:
        raise bad_request("Die Spaltenzuordnung ist ungültig.") from exc
    chosen = chosen or svc.suggest_mapping(headers)
    if not all(chosen.get(f) for f in ("personnel_number", "first_name", "last_name")):
        return ImportOut(headers=headers, mapping=chosen, fields=svc.IMPORT_FIELDS, rows=[], applied=False, summary={})
    results, run = svc.run_import(db, principal.actor, raw, chosen, apply=apply)
    if apply:
        db.commit()
    summary = {a: sum(r.action == a for r in results) for a in ("neu", "aktualisieren", "unverändert", "fehler")}
    return ImportOut(
        headers=headers,
        mapping=chosen,
        fields=svc.IMPORT_FIELDS,
        rows=[ImportRowOut(**r.__dict__) for r in results],
        applied=run is not None,
        summary=summary,
    )
