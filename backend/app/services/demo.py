"""Fiktive Demodaten für Entwicklung und Vorführung (nicht in Produktion).

Alle Namen, Personalnummern, Organisationseinheiten, Dienste und Maßnahmen sind erfunden. E-Mail-Adressen
verwenden die reservierte Domain example.invalid und können nicht zugestellt werden. Es werden keine
medizinischen Inhalte angelegt.
"""

import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authn import passwords
from app.core.time import berlin_today, utcnow
from app.models import (
    ActivityProfile,
    CareCase,
    Completion,
    Measure,
    OrgUnit,
    ProviderMember,
    Role,
    User,
    UserRoleAssignment,
)
from app.services import audit, cases, catalog, employees
from app.services.audit import SYSTEM

DEMO_PASSWORD = "Demo-Passwort-2026!"  # noqa: S105 – nur Demodaten; Produktionsstart verweigert seed-demo


def _unit(db: Session, type_: str, name: str, code: str, parent: OrgUnit | None) -> OrgUnit:
    unit = OrgUnit(type=type_, name=name, code=code, parent_id=parent.id if parent else None, path="", active=True)
    db.add(unit)
    db.flush()
    unit.path = f"{parent.path if parent else '/'}{unit.id}/"
    return unit


def _user(db: Session, username: str, first: str, last: str) -> User:
    user = User(
        account_type="local",
        username=username,
        first_name=first,
        last_name=last,
        email=f"{username}@example.invalid",
        is_active=True,
        password_hash=passwords.hash_password(DEMO_PASSWORD),
        must_change_password=False,
        password_changed_at=utcnow(),
    )
    db.add(user)
    db.flush()
    return user


def _grant(db: Session, user: User, role: Role, unit: OrgUnit | None = None) -> None:
    db.add(
        UserRoleAssignment(
            user_id=user.id,
            role_id=role.id,
            scope_type="org_unit" if unit else "global",
            scope_org_unit_id=unit.id if unit else None,
            reason="Demodaten",
        )
    )


def _measure(db: Session, code: str, title: str, type_: str, provider_id: uuid.UUID, **extra) -> Measure:  # noqa: ANN003
    data = {
        "code": code,
        "title": title,
        "hazard": "Fiktive Gefährdung (Demo)",
        "type": type_,
        "provider_id": provider_id,
        "lead_months": 3,
        "second_months": 12,
        "repeat_months": 36,
    } | extra
    m = catalog.save_measure(db, SYSTEM, None, data)
    catalog.set_measure_status(db, SYSTEM, m, "freigegeben")
    return m


def seed(db: Session) -> list[str]:
    if db.execute(select(OrgUnit.id).where(OrgUnit.code == "DEMO")).first():
        return ["Demodaten sind bereits vorhanden – nichts geändert."]
    today = berlin_today()
    roles = {r.key: r for r in db.execute(select(Role)).scalars()}
    company = _unit(db, "gesellschaft", "Muster-Gesellschaft gGmbH (Demo)", "DEMO", None)
    kita = _unit(db, "einrichtung", "Kita Regenbogen (Demo)", "DEMO-KITA", company)
    workshop = _unit(db, "einrichtung", "Werkstatt Beispieldorf (Demo)", "DEMO-WB", company)
    metal = _unit(db, "fachbereich", "Metallbearbeitung (Demo)", "DEMO-WB-MET", workshop)

    hr = _user(db, "demo.personal", "Paula", "Personal")
    lead = _user(db, "demo.leitung", "Lena", "Leitung")
    doctor = _user(db, "demo.arzt", "Dora", "Doktor")
    safety = _user(db, "demo.arbeitsschutz", "Arne", "Schutz")
    _user(db, "demo.ohnerechte", "Olga", "Ohnerecht")
    _grant(db, hr, roles["personalabteilung"])
    _grant(db, lead, roles["bereichsleitung"], workshop)
    _grant(db, doctor, roles["betriebsarzt"])
    _grant(db, safety, roles["arbeitsschutz"])

    location = catalog.save_location(db, SYSTEM, None, {"name": "Standort Beispieldorf (Demo)", "city": "Beispieldorf"})
    provider = catalog.save_provider(
        db,
        SYSTEM,
        None,
        {"name": "Betriebsarztdienst Muster (Demo)", "city": "Musterstadt", "exam_locations": ["Praxis Musterstadt"]},
    )
    db.add(ProviderMember(id=uuid.uuid4(), provider_id=provider.id, user_id=doctor.id))

    noise = _measure(db, "DEMO-P-LAERM", "Lärm (Demo)", "pflicht", provider.id)
    bio = _measure(db, "DEMO-P-BIO", "Tätigkeiten mit Kindern (Demo)", "pflicht", provider.id)
    screen = _measure(db, "DEMO-A-BILD", "Bildschirmarbeit (Demo)", "angebot", provider.id)
    back = _measure(db, "DEMO-F-RUECKEN", "Rückengesundheit (Demo)", "freiwillig", provider.id, is_health_offer=True)

    p_metal = catalog.save_profile(db, SYSTEM, None, {"name": "Metallbearbeitung (Demo)"})
    p_kita = catalog.save_profile(db, SYSTEM, None, {"name": "Pädagogische Fachkraft (Demo)"})
    p_office = catalog.save_profile(db, SYSTEM, None, {"name": "Verwaltung (Demo)"})
    for profile, measures in ((p_metal, [noise, back]), (p_kita, [bio, back]), (p_office, [screen])):
        for m in measures:
            catalog.set_profile_measure(
                db, SYSTEM, profile, m, type_override=None, second_months_override=None, repeat_months_override=None
            )
        catalog.release_profile(db, SYSTEM, profile, True)

    people: list[tuple[str, str, str, OrgUnit, ActivityProfile | None, date]] = [
        ("90101", "Mia", "Muster", metal, p_metal, today + timedelta(days=45)),
        ("90102", "Ben", "Beispiel", metal, p_metal, today - timedelta(days=400)),
        ("90103", "Lia", "Probe", kita, p_kita, today - timedelta(days=200)),
        ("90104", "Tim", "Test", kita, p_kita, today - timedelta(days=1300)),
        ("90105", "Eva", "Exempel", company, p_office, today - timedelta(days=30)),
        ("90106", "Kai", "Fiktiv", workshop, None, today - timedelta(days=90)),
    ]
    created = []
    for number, first, last, unit, prof, start in people:
        emp = employees.save(
            db,
            SYSTEM,
            None,
            {
                "personnel_number": number,
                "first_name": first,
                "last_name": last,
                "email": f"{first.lower()}.{last.lower()}@example.invalid",
                "org_unit_id": unit.id,
                "location_id": location.id,
                "employment_start": start,
            },
        )
        if prof:
            employees.assign_profile(db, SYSTEM, emp, prof, valid_from=start, valid_until=None, is_primary=True)
        created.append(emp)
    db.flush()
    # Eine dokumentierte Durchführung auf Nachweisgrundlage, damit der Fristverlauf sichtbar wird
    case = db.execute(
        select(CareCase).where(CareCase.employee_id == created[2].id, CareCase.measure_id == bio.id)
    ).scalar_one()
    case.history = "geklaert"
    db.add(
        Completion(
            id=uuid.uuid4(),
            case_id=case.id,
            performed_on=today - timedelta(days=190),
            source="hr_nachweis",
            evidence_basis="sonstiger_nachweis",
            next_date_mode="keine_angabe",
            certificate_status="vorhanden",
            recorded_by=hr.id,
        )
    )
    db.flush()
    cases.refresh(db, case)
    audit.record(db, "demo.seeded", SYSTEM, details={"employees": len(created)}, system=True)
    db.commit()
    return [
        "Fiktive Demodaten angelegt:",
        f"  4 Organisationseinheiten, {len(created)} Beschäftigte, 4 Maßnahmen, 3 Tätigkeitsprofile (example.invalid)",
        "  Benutzer demo.personal, demo.leitung, demo.arzt, demo.arbeitsschutz, demo.ohnerechte",
        f"  Passwort {DEMO_PASSWORD}",
    ]
