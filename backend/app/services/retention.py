"""Lösch- und Aufbewahrungskonzept (Pflichtenheft §9, TA-X06, docs/DATENSCHUTZ.md).

Grundsätze:

- Fristen je Kategorie pflegt die Personalabteilung; wirksam werden sie erst nach Freigabe durch eine zweite
  Person (Datenschutz). Ohne freigegebene Regel löscht die Anwendung in dieser Kategorie nichts.
- **Vorsorgekartei nach Beschäftigungsende:** Die Anwendung rechnet, ab wann die Löschung fällig ist, und
  zeigt die Prüfpunkte (Auszug, nachgehende Vorsorge, Löschsperre, laufende Schreiben und Termine). Gelöscht
  wird nur durch eine berechtigte Person nach bestandener Prüfung – das System entscheidet nicht.
- **Schreiben, Versandnachweise, Bescheinigungsdateien, Importprotokolle:** Nach freigegebener Frist entfernt
  die tägliche Routine Inhalte bzw. Einträge automatisch.
- Jede Löschung hinterlässt einen personenfreien Löschnachweis (`deletion_log`) und einen Audit-Eintrag.
  Löschungen der Kartei werden zusätzlich in ein Journal außerhalb der Datenbank geschrieben, damit sie nach
  einer Wiederherstellung aus einer älteren Datensicherung erneut angewendet werden (`hr-cli reapply-deletions`).
"""

import json
import logging
import os
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, cast

from sqlalchemy import CursorResult, Result, Select, and_, delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.config import get_settings
from app.core.errors import bad_request, conflict
from app.core.time import berlin_today, start_of_day_berlin, utcnow
from app.models import (
    Appointment,
    AppointmentCase,
    CareCase,
    Certificate,
    Completion,
    DeletionLog,
    EmailMessage,
    Employee,
    ImportRun,
    LegalHold,
    Letter,
    Offer,
    RecordExtract,
    RetentionRule,
)
from app.models.privacy import RETENTION_CATEGORIES, RETENTION_DEFAULTS
from app.services import audit
from app.services.deadlines import add_months

log = logging.getLogger("app.retention")

JOURNAL_FILE = "deletion-journal.jsonl"

LABELS = {
    "kartei": "Vorsorgekartei nach Beschäftigungsende",
    "schreiben": "Inhalt von Schreiben (PDF, E-Mail-Text)",
    "versandnachweise": "Schreiben und Versandnachweise",
    "bescheinigungen": "Dateien von Vorsorgebescheinigungen",
    "importprotokolle": "Protokolle des CSV-Imports",
}
#: Bezugspunkt der Frist je Kategorie (Anzeige)
STARTS = {
    "kartei": "ab Beschäftigungsende",
    "schreiben": "ab Versand, Übergabe oder Storno",
    "versandnachweise": "ab Versand, Übergabe oder Storno",
    "bescheinigungen": "ab Hochladen",
    "importprotokolle": "ab Import",
}
DEFAULTS = RETENTION_DEFAULTS
#: Kleinster zulässiger Wert; 0 bedeutet bei der Kartei „sofort nach Ende“, bei Bescheinigungen „mit der Kartei“
MIN_MONTHS = {"kartei": 0, "schreiben": 1, "versandnachweise": 1, "bescheinigungen": 0, "importprotokolle": 1}

OPEN_LETTER_STATUSES = ("entwurf", "freigegeben", "versandfehler")


# --------------------------------------------------------------------------- Regeln


def rules(db: Session) -> dict[str, RetentionRule]:
    return {r.category: r for r in db.execute(select(RetentionRule)).scalars()}


def released_months(db: Session, category: str) -> int | None:
    rule = db.get(RetentionRule, category)
    return rule.months if rule is not None and rule.status == "freigegeben" else None


def update_rule(db: Session, actor: audit.Actor, category: str, months: int, basis: str, version: int) -> RetentionRule:
    rule = db.get(RetentionRule, category)
    if rule is None or category not in RETENTION_CATEGORIES:
        raise bad_request("Unbekannte Kategorie.")
    if rule.version != version:
        raise conflict()
    errors: dict[str, str] = {}
    if months < MIN_MONTHS[category] or months > 600:
        errors["months"] = f"Bitte einen Wert zwischen {MIN_MONTHS[category]} und 600 Monaten angeben."
    other = rules(db)
    if category == "versandnachweise" and months < other["schreiben"].months:
        errors["months"] = "Versandnachweise dürfen nicht vor dem Inhalt der Schreiben gelöscht werden."
    if category == "schreiben" and months > other["versandnachweise"].months:
        errors["months"] = "Der Inhalt kann nicht länger aufbewahrt werden als der Versandnachweis."
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    before = {"months": rule.months, "status": rule.status}
    rule.months, rule.basis = months, basis.strip()[:500]
    rule.status, rule.released_at, rule.released_by = "entwurf", None, None
    rule.updated_by = actor.user_id
    db.flush()
    audit.record(
        db,
        "retention.rule_changed",
        actor,
        object_type="retention_rule",
        object_id=category,
        details={"before": before, "months": months},
    )
    return rule


def release_rule(db: Session, principal: Principal, category: str, version: int) -> RetentionRule:
    rule = db.get(RetentionRule, category)
    if rule is None:
        raise bad_request("Unbekannte Kategorie.")
    if rule.version != version:
        raise conflict()
    if rule.status == "freigegeben":
        raise conflict("Diese Frist ist bereits freigegeben.", code="already_released")
    if rule.updated_by is not None and rule.updated_by == principal.user.id:
        raise conflict(
            "Wer die Frist zuletzt geändert hat, kann sie nicht selbst freigeben (Vier-Augen-Prinzip).",
            code="four_eyes",
        )
    rule.status, rule.released_at, rule.released_by = "freigegeben", utcnow(), principal.user.id
    db.flush()
    audit.record(
        db,
        "retention.rule_released",
        principal.actor,
        object_type="retention_rule",
        object_id=category,
        details={"months": rule.months},
    )
    return rule


# --------------------------------------------------------------------------- Löschsperren


def active_holds(db: Session, employee_id: uuid.UUID) -> list[LegalHold]:
    return list(
        db.execute(
            select(LegalHold)
            .where(LegalHold.employee_id == employee_id, LegalHold.released_at.is_(None))
            .order_by(LegalHold.created_at)
        ).scalars()
    )


def add_hold(db: Session, actor: audit.Actor, emp: Employee, reason: str, review_on: date) -> LegalHold:
    errors: dict[str, str] = {}
    if not reason.strip():
        errors["reason"] = "Bitte die abweichende Aufbewahrungspflicht angeben (ohne medizinische Angaben)."
    if review_on <= berlin_today():
        errors["review_on"] = "Das Prüfdatum muss in der Zukunft liegen."
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    hold = LegalHold(
        id=uuid.uuid4(), employee_id=emp.id, reason=reason.strip()[:300], review_on=review_on, created_by=actor.user_id
    )
    db.add(hold)
    db.flush()
    audit.record(
        db,
        "retention.hold_added",
        actor,
        object_type="employee",
        object_id=emp.id,
        details={"hold_id": str(hold.id), "review_on": review_on.isoformat()},
    )
    return hold


def release_hold(db: Session, actor: audit.Actor, hold: LegalHold, reason: str) -> None:
    if hold.released_at is not None:
        raise conflict("Die Löschsperre ist bereits aufgehoben.")
    if not reason.strip():
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", {"reason": "Pflichtfeld"})
    hold.released_at, hold.released_by, hold.release_reason = utcnow(), actor.user_id, reason.strip()[:300]
    db.flush()
    audit.record(
        db,
        "retention.hold_released",
        actor,
        object_type="employee",
        object_id=hold.employee_id,
        details={"hold_id": str(hold.id)},
    )


# --------------------------------------------------------------------------- Löschprüfung der Kartei


@dataclass
class Check:
    key: str
    label: str
    ok: bool
    detail: str = ""


@dataclass
class Review:
    employee: Employee
    due_on: date | None
    checks: list[Check]

    @property
    def ready(self) -> bool:
        return all(c.ok for c in self.checks)


def review(db: Session, emp: Employee, today: date | None = None) -> Review:
    today = today or berlin_today()
    rule = db.get(RetentionRule, "kartei")
    ended = emp.employment_end is not None and emp.employment_end < today
    due_on = add_months(emp.employment_end, rule.months) if emp.employment_end and rule else None
    checks = [
        Check(
            "beendet",
            "Beschäftigung beendet",
            ended,
            f"Ende {emp.employment_end:%d.%m.%Y}" if emp.employment_end else "kein Beschäftigungsende erfasst",
        ),
        Check(
            "regel",
            "Löschfrist für die Vorsorgekartei freigegeben",
            rule is not None and rule.status == "freigegeben",
            "" if rule is not None and rule.status == "freigegeben" else "Frist ist noch nicht freigegeben",
        ),
        Check(
            "frist",
            "Aufbewahrungsfrist abgelaufen",
            due_on is not None and due_on <= today,
            f"fällig ab {due_on:%d.%m.%Y}" if due_on else "",
        ),
    ]
    last = db.execute(
        select(RecordExtract)
        .where(RecordExtract.employee_id == emp.id, RecordExtract.kind.in_(("auszug", "verzicht")))
        .order_by(RecordExtract.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    checks.append(
        Check(
            "auszug",
            "Auszug der Vorsorgekartei übergeben oder Verzicht dokumentiert",
            last is not None,
            ("Auszug" if last and last.kind == "auszug" else "Verzicht") + f" am {last.created_at:%d.%m.%Y}"
            if last
            else "",
        )
    )
    subsequent = db.execute(
        select(func.count())
        .select_from(CareCase)
        .where(CareCase.employee_id == emp.id, CareCase.status == "nachgehend")
    ).scalar_one()
    checks.append(
        Check(
            "nachgehend",
            "Keine nachgehende Vorsorge mehr offen",
            subsequent == 0,
            f"{subsequent} Anlass/Anlässe mit nachgehender Vorsorge – bitte klären und beenden" if subsequent else "",
        )
    )
    holds = active_holds(db, emp.id)
    checks.append(
        Check(
            "sperre",
            "Keine Löschsperre wegen abweichender Aufbewahrungspflicht",
            not holds,
            "; ".join(f"{h.reason} (Prüfung am {h.review_on:%d.%m.%Y})" for h in holds),
        )
    )
    open_letters = db.execute(
        select(func.count())
        .select_from(Letter)
        .where(Letter.employee_id == emp.id, Letter.status.in_(OPEN_LETTER_STATUSES))
    ).scalar_one()
    checks.append(
        Check(
            "schreiben",
            "Keine Schreiben in Bearbeitung oder im Versand",
            open_letters == 0,
            f"{open_letters} offene(s) Schreiben – bitte versenden oder stornieren" if open_letters else "",
        )
    )
    open_appointments = db.execute(
        select(func.count())
        .select_from(AppointmentCase)
        .join(Appointment, Appointment.id == AppointmentCase.appointment_id)
        .join(CareCase, CareCase.id == AppointmentCase.case_id)
        .where(
            CareCase.employee_id == emp.id,
            AppointmentCase.status.in_(("geplant", "verschoben")),
            Appointment.day >= today,
        )
    ).scalar_one()
    checks.append(
        Check(
            "termine",
            "Keine künftigen Terminzuordnungen",
            open_appointments == 0,
            f"{open_appointments} Termin(e) – bitte absagen" if open_appointments else "",
        )
    )
    return Review(emp, due_on, checks)


def ended_employees(today: date | None = None) -> Select:
    today = today or berlin_today()
    return select(Employee).where(Employee.employment_end.is_not(None), Employee.employment_end < today)


# --------------------------------------------------------------------------- Löschen


def _journal_path() -> Path:
    return get_settings().deletion_journal_dir / JOURNAL_FILE


def append_journal(employee_id: uuid.UUID, deleted_at: datetime) -> None:
    """Schreibt vor dem Commit in das Journal. Ohne Journaleintrag keine Löschung."""
    path = _journal_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    line = json.dumps(
        {"employee_id": str(employee_id), "deleted_at": deleted_at.isoformat(), "kind": "kartei"},
        separators=(",", ":"),
    )
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, (line + "\n").encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def read_journal() -> list[dict]:
    path = _journal_path()
    if not path.exists():
        return []
    entries = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        try:
            entries.append(json.loads(raw))
        except ValueError:
            log.error("Ungültige Zeile im Löschjournal übersprungen")
    return entries


def _rows(result: Result[Any]) -> int:
    return cast("CursorResult[Any]", result).rowcount or 0


def _count(db: Session, stmt: Select) -> int:
    return int(db.execute(stmt).scalar_one())


def delete_employee(
    db: Session, emp: Employee, *, kind: str, rule: str, actor: audit.Actor, system: bool = False
) -> DeletionLog:
    """Löscht Stammdaten und Vorsorgekartei der Person vollständig in der laufenden Transaktion.

    Per Kaskade: Profilzuordnungen, Vorsorgeanlässe, Angebote, Quittierungen, Bescheinigungen, Schreiben samt
    QR-Codes, Terminzuordnungen, Auszugsnachweise, Löschsperren. Zusätzlich die E-Mails zu den Schreiben.
    Termine selbst, Jahresplanung und Prüfeinsicht-Protokoll bleiben (ohne Bezug auf die Person).
    """
    case_ids = select(CareCase.id).where(CareCase.employee_id == emp.id)
    letter_ids = list(db.execute(select(Letter.id).where(Letter.employee_id == emp.id)).scalars())
    counts = {
        "anlaesse": _count(db, select(func.count()).select_from(CareCase).where(CareCase.employee_id == emp.id)),
        "quittierungen": _count(
            db, select(func.count()).select_from(Completion).where(Completion.case_id.in_(case_ids))
        ),
        "angebote": _count(db, select(func.count()).select_from(Offer).where(Offer.case_id.in_(case_ids))),
        "bescheinigungen": _count(
            db, select(func.count()).select_from(Certificate).where(Certificate.case_id.in_(case_ids))
        ),
        "schreiben": len(letter_ids),
    }
    if letter_ids:
        counts["emails"] = _rows(
            db.execute(
                delete(EmailMessage).where(
                    EmailMessage.related_type == "letter", EmailMessage.related_id.in_(letter_ids)
                )
            )
        )
    now = utcnow()
    entry = DeletionLog(
        id=uuid.uuid4(), employee_id=emp.id, kind=kind, rule=rule, executed_by=actor.user_id, items=counts
    )
    db.add(entry)
    emp_id = emp.id
    db.delete(emp)
    db.flush()
    audit.record(
        db,
        "record.deleted",
        actor,
        object_type="employee",
        object_id=emp_id,
        details={"kind": kind, "rule": rule, **counts},
        system=system,
    )
    if kind != "journal":
        append_journal(emp_id, now)
    return entry


def execute(db: Session, principal: Principal, emp: Employee, confirm: str) -> DeletionLog:
    if (confirm or "").strip().lower() != emp.personnel_number.lower():
        raise bad_request(
            "Bitte prüfen Sie die markierten Eingaben.",
            {"confirm": "Bitte geben Sie zur Bestätigung die Personalnummer ein."},
        )
    rv = review(db, emp)
    failed = [c.label for c in rv.checks if not c.ok]
    if failed:
        raise conflict("Die Löschprüfung ist nicht bestanden: " + "; ".join(failed) + ".", code="review_failed")
    rule = db.get(RetentionRule, "kartei")
    assert rule is not None
    return delete_employee(
        db, emp, kind="kartei", rule=f"{rule.months} Monate nach Beschäftigungsende", actor=principal.actor
    )


# --------------------------------------------------------------------------- Tägliche Routine


def _cutoff(today: date, months: int) -> datetime:
    return start_of_day_berlin(add_months(today, -months))


def _letter_closed_before(cutoff: datetime):  # noqa: ANN202
    """Abgeschlossene Schreiben, deren Bezugszeitpunkt vor dem Stichtag liegt."""
    handed = func.coalesce(Letter.sent_at, Letter.cancelled_at)
    return and_(
        ~Letter.status.in_(OPEN_LETTER_STATUSES),
        or_(
            handed < cutoff,
            and_(Letter.sent_at.is_(None), Letter.cancelled_at.is_(None), Letter.handed_over_on < cutoff.date()),
        ),
    )


def _log_run(db: Session, category: str, months: int, count: int) -> None:
    if not count:
        return
    db.add(
        DeletionLog(
            id=uuid.uuid4(),
            employee_id=None,
            kind=category,
            rule=f"{months} Monate",
            executed_by=None,
            items={"anzahl": count},
        )
    )
    audit.record(
        db, "retention.run", audit.SYSTEM, details={"category": category, "months": months, "count": count}, system=True
    )


def run_daily(db: Session, today: date | None = None) -> dict[str, int]:
    today = today or berlin_today()
    result = {c: 0 for c in RETENTION_CATEGORIES if c != "kartei"}

    months = released_months(db, "versandnachweise")
    if months:
        cutoff = _cutoff(today, months)
        ids = list(db.execute(select(Letter.id).where(_letter_closed_before(cutoff))).scalars())
        if ids:
            db.execute(
                delete(EmailMessage).where(EmailMessage.related_type == "letter", EmailMessage.related_id.in_(ids))
            )
            db.execute(delete(Letter).where(Letter.id.in_(ids)))
        result["versandnachweise"] = len(ids)
        _log_run(db, "versandnachweise", months, len(ids))

    months = released_months(db, "schreiben")
    if months:
        cutoff = _cutoff(today, months)
        ids = list(
            db.execute(
                select(Letter.id).where(_letter_closed_before(cutoff), Letter.content_removed_at.is_(None))
            ).scalars()
        )
        if ids:
            db.execute(
                update(Letter)
                .where(Letter.id.in_(ids))
                .values(pdf_data=None, email_body=None, content_removed_at=utcnow())
            )
            db.execute(
                update(EmailMessage)
                .where(EmailMessage.related_type == "letter", EmailMessage.related_id.in_(ids))
                .values(attachment_data=None, body_text="(Inhalt nach Ablauf der Aufbewahrungsfrist entfernt)")
            )
        result["schreiben"] = len(ids)
        _log_run(db, "schreiben", months, len(ids))

    months = released_months(db, "bescheinigungen")
    if months:
        cutoff = _cutoff(today, months)
        n = _rows(
            db.execute(
                update(Certificate)
                .where(Certificate.removed_at.is_(None), Certificate.uploaded_at < cutoff)
                .values(data=None, removed_at=utcnow(), removal_reason="Aufbewahrungsfrist abgelaufen")
            )
        )
        result["bescheinigungen"] = n
        _log_run(db, "bescheinigungen", months, n)

    months = released_months(db, "importprotokolle")
    if months:
        n = _rows(db.execute(delete(ImportRun).where(ImportRun.created_at < _cutoff(today, months))))
        result["importprotokolle"] = n
        _log_run(db, "importprotokolle", months, n)

    db.commit()
    return result


def due_reviews(db: Session, today: date | None = None) -> int:
    """Zahl der Personen, deren Löschprüfung fällig ist (für Benachrichtigung und Übersicht)."""
    today = today or berlin_today()
    months = released_months(db, "kartei")
    if months is None:
        return 0
    limit = add_months(today, -months)
    return _count(
        db,
        select(func.count())
        .select_from(Employee)
        .where(Employee.employment_end.is_not(None), Employee.employment_end < today, Employee.employment_end <= limit),
    )


def reapply_journal(db: Session) -> int:
    """Wendet alle Löschungen aus dem Journal erneut an (nach einer Wiederherstellung aus der Datensicherung)."""
    count = 0
    for item in read_journal():
        try:
            emp_id = uuid.UUID(item["employee_id"])
        except (KeyError, ValueError):
            continue
        emp = db.get(Employee, emp_id)
        if emp is None:
            continue
        delete_employee(db, emp, kind="journal", rule="journal", actor=audit.SYSTEM, system=True)
        db.commit()
        count += 1
    return count
