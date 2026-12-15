"""Objektbezogene Berechtigungsprüfung (TA-R03, Pflichtenheft §4).

Jede Abfrage fachlicher Objekte wird mit der passenden Bedingung gefiltert. Ein Objekt außerhalb des
Geltungsbereichs ist für die anfragende Person nicht existent (404 statt 403, A10).

Geltungsbereiche:

* ``global``   – alle Beschäftigten bzw. Fälle (Regelfall Personalabteilung)
* ``org_unit`` – Beschäftigte der zugewiesenen Einheit samt Untereinheiten (Bereichsleitung)
* ``assigned`` – Betriebsarzt: Fälle der Dienste, für die das persönliche Konto aktiv freigeschaltet ist

Die Quittierung durch den Betriebsarzt ist **immer** auf die eigenen Dienste begrenzt, auch wenn die
Rolle versehentlich mit globalem Geltungsbereich vergeben wurde.
"""

import uuid

from sqlalchemy import ColumnElement, false, or_, select, true
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import not_found
from app.core.time import berlin_today
from app.models import CareCase, Employee, OrgUnit, ProviderMember

PHYSICIAN_PERMISSION = "completion.confirm_physician"


def _org_subtree(path: str):  # noqa: ANN202
    return select(OrgUnit.id).where(OrgUnit.path.startswith(path, autoescape=True))


def own_provider_ids(principal: Principal):  # noqa: ANN201
    """Dienste, für die das Konto als Betriebsarzt freigeschaltet ist (Ende der Beauftragung beachtet)."""
    return select(ProviderMember.provider_id).where(
        ProviderMember.user_id == principal.user.id,
        or_(ProviderMember.valid_until.is_(None), ProviderMember.valid_until >= berlin_today()),
    )


def employee_condition(principal: Principal, permission: str) -> ColumnElement[bool]:
    conditions: list[ColumnElement[bool]] = []
    for grant in principal.grants_for(permission):
        if grant.scope_type == "global":
            return true()
        if grant.scope_type == "org_unit" and grant.org_unit_path:
            conditions.append(Employee.org_unit_id.in_(_org_subtree(grant.org_unit_path)))
    return or_(*conditions) if conditions else false()


def case_condition(principal: Principal, permission: str) -> ColumnElement[bool]:
    """Bedingung auf `CareCase` (Abfrage muss `Employee` über `CareCase.employee_id` verbinden)."""
    if permission == PHYSICIAN_PERMISSION:
        if not principal.holds(permission):
            return false()
        return CareCase.provider_id.in_(own_provider_ids(principal))
    base = employee_condition(principal, permission)
    if permission == "case.read_status":
        # Bereichsleitung: nur notwendiger Handlungsstatus bei Pflichtvorsorge (§4)
        return base & (CareCase.type == "pflicht")
    return base


def get_employee(db: Session, principal: Principal, permission: str, employee_id: uuid.UUID) -> Employee:
    emp = db.execute(
        select(Employee).where(Employee.id == employee_id, employee_condition(principal, permission))
    ).scalar_one_or_none()
    if emp is None:
        raise not_found()
    return emp


def get_case(db: Session, principal: Principal, permission: str, case_id: uuid.UUID) -> CareCase:
    case = db.execute(
        select(CareCase)
        .join(Employee, Employee.id == CareCase.employee_id)
        .where(CareCase.id == case_id, case_condition(principal, permission))
    ).scalar_one_or_none()
    if case is None:
        raise not_found()
    return case


def can_case(db: Session, principal: Principal, permission: str, case_id: uuid.UUID) -> bool:
    return (
        db.execute(
            select(CareCase.id)
            .join(Employee, Employee.id == CareCase.employee_id)
            .where(CareCase.id == case_id, case_condition(principal, permission))
        ).first()
        is not None
    )


def covers_unit(principal: Principal, permission: str, unit: OrgUnit | None) -> bool:
    """Hält die Person das Recht global oder für die Einheit bzw. eine übergeordnete Einheit?"""
    for grant in principal.grants_for(permission):
        if grant.scope_type == "global":
            return True
        if (
            unit
            and grant.scope_type == "org_unit"
            and grant.org_unit_path
            and unit.path.startswith(grant.org_unit_path)
        ):
            return True
    return False
