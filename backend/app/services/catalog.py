"""Katalog: Standorte, arbeitsmedizinische Dienste, Tätigkeitsprofile und Maßnahmen (§3.2, §3.3, §7).

Maßnahmen und Profile wirken erst nach fachlicher Freigabe auf Vorsorgefälle. Vor der Freigabe zeigt
`impact_*` die betroffenen Beschäftigten (§3.3). Änderungen an Typ oder Fristen einer freigegebenen
Maßnahme erhöhen die fachliche Fassung (`revision`) und wirken nachvollziehbar auf offene Fälle,
nicht auf abgeschlossene Nachweise.
"""

import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.core.time import utcnow
from app.models import ActivityProfile, CareCase, Employee, Location, Measure, ProfileMeasure, Provider
from app.services import audit, cases
from app.services.audit import Actor

_RULE_FIELDS = ("type", "lead_months", "second_months", "repeat_months", "subsequent")
MEASURE_FIELDS = (
    "code",
    "title",
    "description",
    "hazard",
    "type",
    "subsequent",
    "is_vaccination_offer",
    "is_health_offer",
    "legal_basis",
    "gbu_reference",
    "lead_months",
    "second_months",
    "repeat_months",
    "reminder_days",
    "provider_id",
    "valid_from",
    "valid_until",
)


def _unique(db: Session, model, column, value: str, own_id: uuid.UUID | None, field_: str, label: str) -> None:  # noqa: ANN001
    clash = db.execute(select(model.id).where(column == value)).scalar_one_or_none()
    if clash and clash != own_id:
        raise bad_request(f"{label} ist bereits vergeben.", {field_: "Doppelt"})


def save_location(db: Session, actor: Actor, loc: Location | None, data: dict) -> Location:
    name = (data.get("name") or "").strip()
    if not name:
        raise bad_request("Bitte einen Namen angeben.", {"name": "Pflichtfeld"})
    _unique(db, Location, Location.name, name, loc.id if loc else None, "name", "Der Name")
    created = loc is None
    loc = loc or Location(id=uuid.uuid4())
    for f in ("street", "postal_code", "city", "active"):
        if f in data:
            setattr(loc, f, data[f])
    loc.name = name
    db.add(loc)
    db.flush()
    audit.record(
        db, "location.created" if created else "location.updated", actor, object_type="location", object_id=loc.id
    )
    return loc


def save_provider(db: Session, actor: Actor, prov: Provider | None, data: dict) -> Provider:
    name = (data.get("name") or "").strip()
    if not name:
        raise bad_request("Bitte einen Namen angeben.", {"name": "Pflichtfeld"})
    _unique(db, Provider, Provider.name, name, prov.id if prov else None, "name", "Der Name")
    created = prov is None
    prov = prov or Provider(id=uuid.uuid4())
    for f in ("contact_person", "phone", "email", "street", "postal_code", "city", "booking_instructions", "active"):
        if f in data:
            setattr(prov, f, data[f])
    prov.exam_locations = [x.strip() for x in data.get("exam_locations") or [] if x and x.strip()]
    prov.name = name
    db.add(prov)
    db.flush()
    audit.record(
        db, "provider.created" if created else "provider.updated", actor, object_type="provider", object_id=prov.id
    )
    return prov


# --- Tätigkeitsprofile --------------------------------------------------------------------------------------


def save_profile(db: Session, actor: Actor, prof: ActivityProfile | None, data: dict) -> ActivityProfile:
    name = (data.get("name") or "").strip()
    if not name:
        raise bad_request("Bitte einen Namen angeben.", {"name": "Pflichtfeld"})
    _unique(db, ActivityProfile, ActivityProfile.name, name, prof.id if prof else None, "name", "Der Name")
    vf, vu = data.get("valid_from"), data.get("valid_until")
    if vf and vu and vu < vf:
        raise bad_request("Das Ende liegt vor dem Beginn.", {"valid_until": "Ungültig"})
    created = prof is None
    prof = prof or ActivityProfile(id=uuid.uuid4())
    prof.name = name
    for f in ("description", "gbu_reference", "valid_from", "valid_until"):
        if f in data:
            setattr(prof, f, data[f])
    db.add(prof)
    db.flush()
    audit.record(
        db,
        "profile.created" if created else "profile.updated",
        actor,
        object_type="activity_profile",
        object_id=prof.id,
    )
    if not created and prof.released:
        cases.sync_all(db, actor, cases.affected_by_profile(db, prof.id))
    return prof


def set_profile_measure(
    db: Session,
    actor: Actor,
    prof: ActivityProfile,
    measure: Measure,
    *,
    type_override: str | None,
    second_months_override: int | None,
    repeat_months_override: int | None,
) -> ProfileMeasure:
    """Profil–Maßnahme anlegen oder ändern. Abweichende Fristen dürfen nur kürzer sein (§3.3)."""
    if second_months_override and measure.second_months and second_months_override > measure.second_months:
        raise bad_request("Profilfristen dürfen nur kürzer sein als im Katalog.", {"second_months_override": "Länger"})
    if repeat_months_override and measure.repeat_months and repeat_months_override > measure.repeat_months:
        raise bad_request("Profilfristen dürfen nur kürzer sein als im Katalog.", {"repeat_months_override": "Länger"})
    pm = next((x for x in prof.measures if x.measure_id == measure.id), None)
    if pm is None:
        pm = ProfileMeasure(id=uuid.uuid4(), profile_id=prof.id, measure_id=measure.id)
        prof.measures.append(pm)
    pm.type_override = type_override
    pm.second_months_override = second_months_override
    pm.repeat_months_override = repeat_months_override
    db.flush()
    audit.record(
        db,
        "profile.measure_set",
        actor,
        object_type="activity_profile",
        object_id=prof.id,
        details={
            "measure": measure.code,
            "type_override": type_override,
            "second": second_months_override,
            "repeat": repeat_months_override,
        },
    )
    if prof.released:
        cases.sync_all(db, actor, cases.affected_by_profile(db, prof.id))
    return pm


def remove_profile_measure(db: Session, actor: Actor, prof: ActivityProfile, measure_id: uuid.UUID) -> None:
    pm = next((x for x in prof.measures if x.measure_id == measure_id), None)
    if pm is None:
        return
    prof.measures.remove(pm)
    db.flush()
    audit.record(
        db,
        "profile.measure_removed",
        actor,
        object_type="activity_profile",
        object_id=prof.id,
        details={"measure_id": str(measure_id)},
    )
    if prof.released:
        cases.sync_all(db, actor, cases.affected_by_profile(db, prof.id))


def release_profile(db: Session, actor: Actor, prof: ActivityProfile, released: bool) -> dict[str, int]:
    prof.released = released
    prof.released_at = utcnow() if released else None
    prof.released_by = actor.user_id if released else None
    db.flush()
    audit.record(
        db,
        "profile.released" if released else "profile.withdrawn",
        actor,
        object_type="activity_profile",
        object_id=prof.id,
    )
    return cases.sync_all(db, actor, cases.affected_by_profile(db, prof.id))


# --- Maßnahmen ---------------------------------------------------------------------------------------------


def validate_measure(data: dict) -> None:
    errors = {}
    if not (data.get("code") or "").strip():
        errors["code"] = "Pflichtfeld"
    if not (data.get("title") or "").strip():
        errors["title"] = "Pflichtfeld"
    days = data.get("reminder_days") or []
    if any(not isinstance(d, int) or d < 1 or d > 730 for d in days):
        errors["reminder_days"] = "Tage zwischen 1 und 730"
    vf, vu = data.get("valid_from"), data.get("valid_until")
    if vf and vu and vu < vf:
        errors["valid_until"] = "Ende vor Beginn"
    if errors:
        raise bad_request("Bitte prüfen Sie die Eingaben.", errors)


def save_measure(db: Session, actor: Actor, m: Measure | None, data: dict) -> Measure:
    validate_measure(data)
    code = data["code"].strip()
    _unique(db, Measure, Measure.code, code, m.id if m else None, "code", "Der Code")
    created = m is None
    m = m or Measure(id=uuid.uuid4(), status="entwurf", revision=1)
    before = {f: getattr(m, f, None) for f in _RULE_FIELDS}
    for f in MEASURE_FIELDS:
        if f in data:
            setattr(m, f, data[f])
    m.code = code
    m.reminder_days = sorted(set(data.get("reminder_days") or [90, 60, 30]), reverse=True)
    db.add(m)
    db.flush()
    rule_changed = not created and any(before[f] != getattr(m, f) for f in _RULE_FIELDS)
    if rule_changed and m.status == "freigegeben":
        # Regeländerung einer freigegebenen Maßnahme: neue Fassung, erneute Freigabe nötig
        m.revision += 1
        m.status = "entwurf"
        m.released_at = None
        m.released_by = None
    audit.record(
        db,
        "measure.created" if created else "measure.updated",
        actor,
        object_type="measure",
        object_id=m.id,
        details={
            "rule_changed": rule_changed,
            "revision": m.revision,
            "before": {k: str(v) for k, v in before.items()} if rule_changed else None,
        },
    )
    if rule_changed:
        cases.sync_all(db, actor, cases.affected_by_measure(db, m.id))
    return m


def impact_measure(db: Session, m: Measure) -> dict:
    affected = cases.affected_by_measure(db, m.id)
    open_count = len(
        db.execute(select(CareCase.id).where(CareCase.measure_id == m.id, CareCase.status != "beendet")).all()
    )
    return {"employees": len(affected), "open_cases": open_count}


def set_measure_status(db: Session, actor: Actor, m: Measure, status: str) -> dict[str, int]:
    if status == m.status:
        raise conflict("Der Status ist bereits gesetzt.", code="unchanged")
    m.status = status
    if status == "freigegeben":
        m.released_at, m.released_by = utcnow(), actor.user_id
    db.flush()
    audit.record(
        db, f"measure.{status}", actor, object_type="measure", object_id=m.id, details={"revision": m.revision}
    )
    return cases.sync_all(db, actor, cases.affected_by_measure(db, m.id))


def profiles_using(db: Session, measure_id: uuid.UUID) -> list[ActivityProfile]:
    return list(
        db.execute(
            select(ActivityProfile)
            .join(ProfileMeasure, ProfileMeasure.profile_id == ActivityProfile.id)
            .where(ProfileMeasure.measure_id == measure_id)
        ).scalars()
    )


def employees_for_profile_preview(db: Session, prof: ActivityProfile) -> list[Employee]:
    return cases.affected_by_profile(db, prof.id)


def today_valid(valid_from: date | None, valid_until: date | None, today: date) -> bool:
    return not (valid_from and valid_from > today) and not (valid_until and valid_until < today)
