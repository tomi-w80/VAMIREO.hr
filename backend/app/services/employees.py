"""Beschäftigte: Pflege, Profilzuordnung, Klärfälle und CSV-Import (Pflichtenheft §3.1, §3.2).

Der CSV-Import arbeitet in zwei Schritten: Vorschau (keine Änderung) und Übernahme. Bestehende
Personen werden ausschließlich über die Personalnummer erkannt; Profilzuordnungen werden nur ergänzt,
nie entfernt, und die Vorsorgehistorie wird nicht berührt.
"""

import csv
import io
import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.core.time import berlin_today
from app.models import ActivityProfile, Employee, EmployeeProfile, ImportRun, Location, OrgUnit
from app.services import audit, cases
from app.services.audit import Actor

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

#: Zielfelder des Imports mit Bezeichnung; die Spaltenzuordnung wählt dazu eine Spalte der Datei.
IMPORT_FIELDS: dict[str, str] = {
    "personnel_number": "Personalnummer (Pflicht)",
    "salutation": "Anrede",
    "first_name": "Vorname (Pflicht)",
    "last_name": "Nachname (Pflicht)",
    "email": "Dienstliche E-Mail",
    "street": "Straße und Hausnummer",
    "postal_code": "PLZ",
    "city": "Ort",
    "org_unit": "Organisationseinheit (Name oder Kürzel)",
    "location": "Standort (Name)",
    "employment_start": "Beschäftigungsbeginn",
    "employment_end": "Beschäftigungsende",
    "profiles": "Tätigkeitsprofile (mit ; getrennt)",
    "activity_start": "Beginn der Tätigkeit (für neue Profilzuordnungen)",
}
_ALIASES = {
    "personnel_number": ("personalnummer", "personalnr", "pers.-nr.", "persnr", "id", "externe id"),
    "salutation": ("anrede",),
    "first_name": ("vorname",),
    "last_name": ("nachname", "name"),
    "email": ("e-mail", "email", "mail", "dienstliche e-mail"),
    "street": ("straße", "strasse", "anschrift"),
    "postal_code": ("plz", "postleitzahl"),
    "city": ("ort", "stadt", "wohnort"),
    "org_unit": ("organisationseinheit", "bereich", "abteilung", "einheit"),
    "location": ("standort",),
    "employment_start": ("beschäftigungsbeginn", "eintritt", "eintrittsdatum", "beginn"),
    "employment_end": ("beschäftigungsende", "austritt", "austrittsdatum", "ende"),
    "profiles": ("tätigkeitsprofile", "taetigkeitsprofile", "profile", "tätigkeitsprofil"),
    "activity_start": ("tätigkeitsbeginn", "taetigkeitsbeginn", "expositionsbeginn"),
}
MAX_IMPORT_BYTES = 2 * 1024 * 1024
MAX_IMPORT_ROWS = 5000


def derive_status(emp: Employee, today: date | None = None) -> str:
    today = today or berlin_today()
    if emp.employment_end and emp.employment_end < today:
        return "ausgeschieden"
    if emp.employment_start and emp.employment_start > today:
        return "geplant"
    return "aktiv"


def clarifications(db: Session, emp: Employee, today: date | None = None) -> list[str]:
    """Klärfälle auf Ebene der Person (§3.1)."""
    today = today or berlin_today()
    issues: list[str] = []
    if emp.status == "ausgeschieden":
        return issues
    active = [p for p in emp.profiles if not (p.valid_until and p.valid_until < today)]
    if not active:
        issues.append("Kein Tätigkeitsprofil zugeordnet")
    if not emp.email and not (emp.street and emp.postal_code and emp.city):
        issues.append("Keine Kontaktmöglichkeit (weder E-Mail noch Postanschrift)")
    if emp.employment_start is None and any(p.valid_from is None for p in active):
        issues.append("Beginn der Tätigkeit fehlt")
    return issues


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def validate_fields(data: dict) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not _clean(data.get("personnel_number")):
        errors["personnel_number"] = "Pflichtfeld"
    if not _clean(data.get("first_name")):
        errors["first_name"] = "Pflichtfeld"
    if not _clean(data.get("last_name")):
        errors["last_name"] = "Pflichtfeld"
    email = _clean(data.get("email"))
    if email and not EMAIL_RE.match(email):
        errors["email"] = "Ungültige E-Mail-Adresse"
    start, end = data.get("employment_start"), data.get("employment_end")
    if start and end and end < start:
        errors["employment_end"] = "Ende liegt vor dem Beginn"
    return errors


_FIELDS = (
    "personnel_number",
    "salutation",
    "first_name",
    "last_name",
    "email",
    "street",
    "postal_code",
    "city",
    "org_unit_id",
    "location_id",
    "employment_start",
    "employment_end",
)


def save(db: Session, actor: Actor, emp: Employee | None, data: dict) -> Employee:
    errors = validate_fields(data)
    if errors:
        raise bad_request("Bitte prüfen Sie die Eingaben.", errors)
    number = _clean(data["personnel_number"])
    clash = db.execute(
        select(Employee.id).where(func.lower(Employee.personnel_number) == (number or "").lower())
    ).scalar_one_or_none()
    if clash and (emp is None or clash != emp.id):
        raise bad_request("Diese Personalnummer ist bereits vergeben.", {"personnel_number": "Doppelt"})
    created = emp is None
    if emp is None:
        emp = Employee(id=uuid.uuid4())
        db.add(emp)
    before = {f: str(getattr(emp, f, None)) for f in _FIELDS}
    for f in _FIELDS:
        value = data.get(f)
        setattr(emp, f, _clean(value) if isinstance(value, str) else value)
    emp.status = derive_status(emp)
    db.flush()
    after = {f: str(getattr(emp, f)) for f in _FIELDS}
    # Personenbezogene Werte stehen nicht im Audit-Protokoll, nur welche Felder sich geändert haben (§9).
    audit.record(
        db,
        "employee.created" if created else "employee.updated",
        actor,
        object_type="employee",
        object_id=emp.id,
        details={"changed": sorted(k for k in after if after[k] != before[k])},
    )
    cases.sync_employee(db, emp, actor)
    return emp


def assign_profile(
    db: Session,
    actor: Actor,
    emp: Employee,
    profile: ActivityProfile,
    *,
    valid_from: date | None,
    valid_until: date | None,
    is_primary: bool,
) -> EmployeeProfile:
    if valid_from and valid_until and valid_until < valid_from:
        raise bad_request("Das Ende liegt vor dem Beginn.", {"valid_until": "Ungültig"})
    for ep in emp.profiles:
        if ep.profile_id == profile.id and (ep.valid_until is None or ep.valid_until >= (valid_from or date.min)):
            raise conflict("Das Profil ist der Person bereits zugeordnet.", code="profile_assigned")
    if is_primary:
        for ep in emp.profiles:
            ep.is_primary = False
    ep = EmployeeProfile(
        id=uuid.uuid4(),
        employee_id=emp.id,
        profile_id=profile.id,
        valid_from=valid_from,
        valid_until=valid_until,
        is_primary=is_primary,
    )
    emp.profiles.append(ep)
    db.flush()
    audit.record(
        db,
        "employee.profile_assigned",
        actor,
        object_type="employee",
        object_id=emp.id,
        details={"profile_id": str(profile.id), "valid_from": str(valid_from)},
    )
    cases.sync_employee(db, emp, actor)
    return ep


def end_profile(db: Session, actor: Actor, emp: Employee, ep: EmployeeProfile, valid_until: date) -> None:
    """Profilwechsel: Zuordnung beenden statt löschen; Fälle werden beendet, Nachweise bleiben (A06)."""
    if ep.valid_from and valid_until < ep.valid_from:
        raise bad_request("Das Ende liegt vor dem Beginn.", {"valid_until": "Ungültig"})
    ep.valid_until = valid_until
    db.flush()
    audit.record(
        db,
        "employee.profile_ended",
        actor,
        object_type="employee",
        object_id=emp.id,
        details={"profile_id": str(ep.profile_id), "valid_until": str(valid_until)},
    )
    cases.sync_employee(db, emp, actor)


# --- CSV-Import ---------------------------------------------------------------------------------------------


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise bad_request("Die Datei ist keine lesbare Textdatei (UTF-8 oder Windows-1252).")


def parse_csv(raw: bytes) -> tuple[list[str], list[dict[str, str]]]:
    if len(raw) > MAX_IMPORT_BYTES:
        raise bad_request("Die Datei ist zu groß (höchstens 2 MB).")
    text = _decode(raw)
    if "\x00" in text:
        raise bad_request("Die Datei ist keine CSV-Datei.")
    first = text.splitlines()[0] if text else ""
    delimiter = ";" if first.count(";") >= first.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [h.strip() for h in (reader.fieldnames or []) if h]
    if not headers:
        raise bad_request("Die Datei enthält keine Kopfzeile.")
    rows = []
    for i, row in enumerate(reader):
        if i >= MAX_IMPORT_ROWS:
            raise bad_request(f"Höchstens {MAX_IMPORT_ROWS} Zeilen je Import.")
        rows.append({(k or "").strip(): (v or "").strip() for k, v in row.items() if k})
    return headers, rows


def suggest_mapping(headers: list[str]) -> dict[str, str]:
    lower = {h.lower(): h for h in headers}
    mapping: dict[str, str] = {}
    for field_, aliases in _ALIASES.items():
        for alias in aliases:
            if alias in lower:
                mapping[field_] = lower[alias]
                break
    return mapping


def _date(value: str | None) -> date | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d.%m.%y"):
        try:
            return datetime.strptime(value, fmt).date()  # noqa: DTZ007 – reines Datum
        except ValueError:
            continue
    raise ValueError(f"Datum „{value}“ nicht erkannt (TT.MM.JJJJ)")


@dataclass
class RowResult:
    line: int
    personnel_number: str | None
    action: str  # neu | aktualisieren | unverändert | fehler
    errors: list[str] = field(default_factory=list)
    changes: list[str] = field(default_factory=list)
    profiles_added: list[str] = field(default_factory=list)


def _lookups(db: Session) -> tuple[dict[str, OrgUnit], dict[str, Location], dict[str, ActivityProfile]]:
    units: dict[str, OrgUnit] = {}
    for u in db.execute(select(OrgUnit).where(OrgUnit.active.is_(True))).scalars():
        units[u.name.lower()] = u
        if u.code:
            units[u.code.lower()] = u
    locs = {loc.name.lower(): loc for loc in db.execute(select(Location)).scalars()}
    profiles = {p.name.lower(): p for p in db.execute(select(ActivityProfile)).scalars()}
    return units, locs, profiles


def run_import(
    db: Session, actor: Actor, raw: bytes, mapping: dict[str, str], *, apply: bool
) -> tuple[list[RowResult], ImportRun | None]:
    headers, rows = parse_csv(raw)
    unknown = sorted(set(mapping) - set(IMPORT_FIELDS))
    if unknown:
        raise bad_request("Unbekannte Zielfelder: " + ", ".join(unknown))
    missing_cols = sorted(c for c in mapping.values() if c and c not in headers)
    if missing_cols:
        raise bad_request("Spalten nicht in der Datei: " + ", ".join(missing_cols))
    for required in ("personnel_number", "first_name", "last_name"):
        if not mapping.get(required):
            raise bad_request(f"Bitte eine Spalte für „{IMPORT_FIELDS[required]}“ zuordnen.")
    units, locs, profiles = _lookups(db)
    seen: dict[str, int] = {}
    results: list[RowResult] = []
    for idx, row in enumerate(rows, start=2):

        def col(name: str, _row: dict[str, str] = row) -> str | None:
            src = mapping.get(name)
            return _clean(_row.get(src)) if src else None

        number = col("personnel_number")
        res = RowResult(idx, number, "fehler")
        results.append(res)
        if number and number.lower() in seen:
            res.errors.append(f"Dublette: gleiche Personalnummer wie Zeile {seen[number.lower()]}")
            continue
        if number:
            seen[number.lower()] = idx
        data: dict = {
            f: col(f)
            for f in (
                "personnel_number",
                "salutation",
                "first_name",
                "last_name",
                "email",
                "street",
                "postal_code",
                "city",
            )
        }
        try:
            data["employment_start"] = _date(col("employment_start"))
            data["employment_end"] = _date(col("employment_end"))
            activity_start = _date(col("activity_start"))
        except ValueError as exc:
            res.errors.append(str(exc))
            continue
        unit_name = col("org_unit")
        if unit_name:
            unit = units.get(unit_name.lower())
            if unit is None:
                res.errors.append(f"Organisationseinheit „{unit_name}“ unbekannt")
            data["org_unit_id"] = unit.id if unit else None
        loc_name = col("location")
        if loc_name:
            loc = locs.get(loc_name.lower())
            if loc is None:
                res.errors.append(f"Standort „{loc_name}“ unbekannt")
            data["location_id"] = loc.id if loc else None
        wanted: list[ActivityProfile] = []
        for name in [p.strip() for p in (col("profiles") or "").split(";") if p.strip()]:
            prof = profiles.get(name.lower())
            if prof is None:
                res.errors.append(f"Tätigkeitsprofil „{name}“ unbekannt")
            else:
                wanted.append(prof)
        res.errors.extend(f"{k}: {v}" for k, v in validate_fields(data).items())
        if res.errors:
            continue
        existing = db.execute(
            select(Employee).where(func.lower(Employee.personnel_number) == (number or "").lower())
        ).scalar_one_or_none()
        merged = data.copy()
        if existing is not None:
            # Nur zugeordnete Spalten ändern; leere Zellen überschreiben keine vorhandenen Werte.
            for f in _FIELDS:
                if f not in merged or merged[f] in (None, ""):
                    merged[f] = getattr(existing, f)
            res.changes = [f for f in _FIELDS if str(merged.get(f)) != str(getattr(existing, f))]
        current = {ep.profile_id for ep in existing.profiles if not ep.valid_until} if existing else set()
        res.profiles_added = [p.name for p in wanted if p.id not in current]
        if existing is None:
            res.action = "neu"
        elif res.changes or res.profiles_added:
            res.action = "aktualisieren"
        else:
            res.action = "unverändert"
        if apply:
            emp = existing
            if res.action == "neu" or res.changes:
                emp = save(db, actor, existing, merged)
            assert emp is not None
            for prof in wanted:
                if prof.id not in current:
                    assign_profile(
                        db,
                        actor,
                        emp,
                        prof,
                        valid_from=activity_start or emp.employment_start,
                        valid_until=None,
                        is_primary=not emp.profiles,
                    )
    run = None
    if apply:
        run = ImportRun(
            id=uuid.uuid4(),
            created_by=actor.user_id,
            created=sum(r.action == "neu" for r in results),
            updated=sum(r.action == "aktualisieren" for r in results),
            unchanged=sum(r.action == "unverändert" for r in results),
            # Fehlerprotokoll ohne Namen: nur Zeile, Personalnummer und Fehlertext
            errors=[
                {"line": r.line, "personnel_number": r.personnel_number, "errors": r.errors}
                for r in results
                if r.action == "fehler"
            ],
        )
        db.add(run)
        audit.record(
            db,
            "employee.import",
            actor,
            object_type="import_run",
            object_id=run.id,
            details={"created": run.created, "updated": run.updated, "errors": len(run.errors)},
        )
    return results, run
