"""Termine und Terminzuordnung (Pflichtenheft §7).

Ein Termin ändert nie die Fälligkeit eines Falls (A25): Liegt er nach der Fälligkeit, wird das als
Konflikt angezeigt. Überschneidungen und Kapazitätsüberschreitungen werden angezeigt, nicht
verhindert. Änderungen und Absagen werden versioniert; zu bereits übermittelten Schreiben entstehen
Änderungsmitteilungen bzw. Absagen als Entwurf (keine stillschweigende Umbuchung, §7.1).
"""

import uuid
from dataclasses import dataclass, field
from datetime import date, time

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict, not_found
from app.core.time import utcnow
from app.models import Appointment, AppointmentCase, AppointmentChange, CareCase, Employee, Measure, Provider
from app.models.letters import ACTIVE_ASSIGNMENT_STATUSES
from app.services import audit
from app.services.audit import Actor


@dataclass
class AppointmentData:
    provider_id: uuid.UUID
    day: date
    start_time: time | None
    end_time: time | None
    place: str
    location_id: uuid.UUID | None = None
    capacity: int | None = None
    note: str | None = None


@dataclass
class Warning:
    code: str
    text: str
    case_id: uuid.UUID | None = None


@dataclass
class AssignResult:
    assigned: list[uuid.UUID] = field(default_factory=list)
    warnings: list[Warning] = field(default_factory=list)


def fmt_day(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def fmt_time(a: Appointment) -> str:
    if a.start_time and a.end_time:
        return f"{a.start_time:%H:%M}–{a.end_time:%H:%M} Uhr"
    if a.start_time:
        return f"{a.start_time:%H:%M} Uhr"
    return ""


def describe(a: Appointment) -> str:
    parts = [fmt_day(a.day), fmt_time(a), a.place]
    return ", ".join(p for p in parts if p)


def get(db: Session, appointment_id: uuid.UUID) -> Appointment:
    a = db.get(Appointment, appointment_id)
    if a is None:
        raise not_found()
    return a


def _snapshot(a: Appointment) -> dict:
    return {
        "day": a.day.isoformat(),
        "start_time": a.start_time.strftime("%H:%M") if a.start_time else None,
        "end_time": a.end_time.strftime("%H:%M") if a.end_time else None,
        "place": a.place,
        "provider_id": str(a.provider_id),
        "capacity": a.capacity,
        "status": a.status,
    }


def _validate(db: Session, data: AppointmentData) -> None:
    if not data.place.strip():
        raise bad_request("Bitte einen Ort angeben.", {"place": "Pflichtfeld"})
    if data.end_time and data.start_time and data.end_time <= data.start_time:
        raise bad_request("Das Ende muss nach dem Beginn liegen.", {"end_time": "vor Beginn"})
    if data.end_time and not data.start_time:
        raise bad_request("Ohne Beginn kann kein Ende angegeben werden.", {"start_time": "fehlt"})
    provider = db.get(Provider, data.provider_id)
    if provider is None or not provider.active:
        raise bad_request("Bitte einen aktiven arbeitsmedizinischen Dienst wählen.", {"provider_id": "ungültig"})


def create(db: Session, actor: Actor, data: AppointmentData) -> Appointment:
    _validate(db, data)
    a = Appointment(
        id=uuid.uuid4(),
        provider_id=data.provider_id,
        day=data.day,
        start_time=data.start_time,
        end_time=data.end_time,
        place=data.place.strip(),
        location_id=data.location_id,
        capacity=data.capacity,
        note=(data.note or "").strip() or None,
        status="geplant",
        created_by=actor.user_id,
    )
    db.add(a)
    db.flush()
    audit.record(db, "appointment.created", actor, object_type="appointment", object_id=a.id, details=_snapshot(a))
    return a


def active_assignments(db: Session, appointment_id: uuid.UUID) -> list[AppointmentCase]:
    return list(
        db.execute(
            select(AppointmentCase).where(
                AppointmentCase.appointment_id == appointment_id,
                AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            )
        ).scalars()
    )


def update(db: Session, actor: Actor, a: Appointment, data: AppointmentData, reason: str | None) -> dict:
    """Ändert einen Termin. Sind Fälle zugeordnet, ist ein Grund Pflicht; deren Status wird „verschoben“."""
    if a.status == "abgesagt":
        raise conflict("Ein abgesagter Termin kann nicht mehr geändert werden.", code="appointment_cancelled")
    _validate(db, data)
    before = _snapshot(a)
    a.provider_id, a.day, a.start_time, a.end_time = data.provider_id, data.day, data.start_time, data.end_time
    a.place, a.location_id, a.capacity = data.place.strip(), data.location_id, data.capacity
    a.note = (data.note or "").strip() or None
    after = _snapshot(a)
    relevant = {k for k in ("day", "start_time", "end_time", "place", "provider_id") if before[k] != after[k]}
    notices: list[uuid.UUID] = []
    assigned = active_assignments(db, a.id)
    if relevant and assigned:
        if not reason or len(reason.strip()) < 5:
            raise bad_request(
                "Dem Termin sind Personen zugeordnet. Bitte einen organisatorischen Grund für die Änderung angeben.",
                {"reason": "Grund fehlt"},
            )
        a.status = "verschoben"
        for ac in assigned:
            ac.status, ac.status_changed_at = "verschoben", utcnow()
        db.add(
            AppointmentChange(
                id=uuid.uuid4(),
                appointment_id=a.id,
                kind="geaendert",
                before=before,
                after=after,
                reason=reason.strip()[:300],
                changed_by=actor.user_id,
            )
        )
        db.flush()
        from app.services import letters

        notices = letters.after_appointment_change(db, actor, a, "terminaenderung", before)
    elif relevant:
        db.add(
            AppointmentChange(
                id=uuid.uuid4(),
                appointment_id=a.id,
                kind="geaendert",
                before=before,
                after=after,
                reason=(reason or "Änderung ohne zugeordnete Personen").strip()[:300],
                changed_by=actor.user_id,
            )
        )
    db.flush()
    audit.record(
        db,
        "appointment.updated",
        actor,
        object_type="appointment",
        object_id=a.id,
        details={"changed": sorted(relevant), "notices": len(notices)},
    )
    return {"notices": notices}


def cancel(db: Session, actor: Actor, a: Appointment, reason: str) -> dict:
    """Sagt einen Termin ab. Zuordnungen werden „abgesagt“; Fälligkeiten bleiben unverändert (A17)."""
    if a.status == "abgesagt":
        return {"notices": []}
    if len(reason.strip()) < 5:
        raise bad_request("Bitte einen organisatorischen Grund für die Absage angeben.", {"reason": "Grund fehlt"})
    before = _snapshot(a)
    a.status = "abgesagt"
    for ac in active_assignments(db, a.id):
        ac.status, ac.status_changed_at = "abgesagt", utcnow()
    db.add(
        AppointmentChange(
            id=uuid.uuid4(),
            appointment_id=a.id,
            kind="abgesagt",
            before=before,
            after=_snapshot(a),
            reason=reason.strip()[:300],
            changed_by=actor.user_id,
        )
    )
    db.flush()
    from app.services import letters

    notices = letters.after_appointment_change(db, actor, a, "absage", before)
    audit.record(
        db, "appointment.cancelled", actor, object_type="appointment", object_id=a.id, details={"notices": len(notices)}
    )
    return {"notices": notices}


def _overlaps(db: Session, a: Appointment) -> list[Appointment]:
    """Andere, nicht abgesagte Termine desselben Dienstes am selben Tag mit überlappender Zeit."""
    others = db.execute(
        select(Appointment).where(
            Appointment.provider_id == a.provider_id,
            Appointment.day == a.day,
            Appointment.id != a.id,
            Appointment.status != "abgesagt",
        )
    ).scalars()
    found = []
    for o in others:
        if not (a.start_time and o.start_time):
            found.append(o)  # ohne Uhrzeit: am selben Tag als mögliche Überschneidung zeigen
            continue
        a_end = a.end_time or a.start_time
        o_end = o.end_time or o.start_time
        if a.start_time <= o_end and o.start_time <= a_end:
            found.append(o)
    return found


def warnings_for(db: Session, a: Appointment) -> list[Warning]:
    out: list[Warning] = []
    count = len(active_assignments(db, a.id))
    if a.capacity is not None and count > a.capacity:
        out.append(Warning("kapazitaet", f"Kapazität überschritten: {count} Zuordnungen bei {a.capacity} Plätzen."))
    for o in _overlaps(db, a):
        out.append(
            Warning("ueberschneidung", f"Überschneidung mit einem anderen Termin desselben Dienstes: {describe(o)}.")
        )
    rows = db.execute(
        select(AppointmentCase.case_id, CareCase.due_date, Measure.title, Employee.first_name, Employee.last_name)
        .join(CareCase, CareCase.id == AppointmentCase.case_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .join(Employee, Employee.id == CareCase.employee_id)
        .where(AppointmentCase.appointment_id == a.id, AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES))
    ).all()
    for case_id, due, title, first, last in rows:
        if due and a.day > due:
            out.append(
                Warning(
                    "nach_faelligkeit",
                    f"{first} {last}, {title}: Termin liegt nach der Fälligkeit am {fmt_day(due)}. "
                    "Die Fälligkeit bleibt unverändert; bitte einen früheren Termin prüfen.",
                    case_id,
                )
            )
    return out


def assign(db: Session, actor: Actor, a: Appointment, cases: list[CareCase]) -> AssignResult:
    """Ordnet Fälle einem Termin zu (Bündelung mehrerer Anlässe, A13). Warnungen blockieren nicht."""
    if a.status == "abgesagt":
        raise conflict("Einem abgesagten Termin können keine Fälle zugeordnet werden.", code="appointment_cancelled")
    result = AssignResult()
    for case in cases:
        if case.status == "beendet":
            raise conflict("Ein beendeter Fall kann keinem Termin zugeordnet werden.", code="case_closed")
        current = db.execute(
            select(AppointmentCase).where(
                AppointmentCase.case_id == case.id, AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES)
            )
        ).scalar_one_or_none()
        if current is not None:
            if current.appointment_id == a.id:
                continue
            other = db.get(Appointment, current.appointment_id)
            raise conflict(
                f"Ein Fall ist bereits dem Termin {describe(other) if other else ''} zugeordnet. "
                "Bitte dort zuerst absagen bzw. umbuchen.",
                code="already_assigned",
            )
        if case.provider_id and case.provider_id != a.provider_id:
            result.warnings.append(
                Warning("anderer_dienst", "Der Fall ist einem anderen arbeitsmedizinischen Dienst zugeordnet.", case.id)
            )
        existing = db.execute(
            select(AppointmentCase).where(AppointmentCase.appointment_id == a.id, AppointmentCase.case_id == case.id)
        ).scalar_one_or_none()
        if existing is not None:
            existing.status, existing.status_changed_at, existing.assigned_by = "geplant", utcnow(), actor.user_id
        else:
            db.add(
                AppointmentCase(
                    id=uuid.uuid4(),
                    appointment_id=a.id,
                    case_id=case.id,
                    status="geplant",
                    status_changed_at=utcnow(),
                    assigned_by=actor.user_id,
                )
            )
        result.assigned.append(case.id)
    db.flush()
    # Dieselbe Person am selben Tag in einem anderen Termin
    emp_ids = {c.employee_id for c in cases}
    double = db.execute(
        select(func.count())
        .select_from(AppointmentCase)
        .join(Appointment, Appointment.id == AppointmentCase.appointment_id)
        .join(CareCase, CareCase.id == AppointmentCase.case_id)
        .where(
            CareCase.employee_id.in_(emp_ids),
            Appointment.day == a.day,
            Appointment.id != a.id,
            AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
        )
    ).scalar_one()
    if double:
        result.warnings.append(Warning("person_doppelt", "Eine Person hat am selben Tag einen weiteren Termin."))
    result.warnings.extend(w for w in warnings_for(db, a) if w.code in ("kapazitaet", "nach_faelligkeit"))
    audit.record(
        db,
        "appointment.assigned",
        actor,
        object_type="appointment",
        object_id=a.id,
        details={"cases": [str(c) for c in result.assigned]},
    )
    return result


ASSIGNMENT_TARGETS = ("abgesagt", "nicht_wahrgenommen", "wahrgenommen", "geplant")


def set_assignment_status(db: Session, actor: Actor, ac: AppointmentCase, status: str) -> None:
    """Terminstatus je Fall. Ändert nie den Durchführungsstatus – dafür ist eine Quittierung nötig (§7)."""
    if status not in ASSIGNMENT_TARGETS:
        raise bad_request("Unzulässiger Terminstatus.", {"status": "ungültig"})
    if status == "geplant":
        clash = db.execute(
            select(AppointmentCase.id).where(
                AppointmentCase.case_id == ac.case_id,
                AppointmentCase.id != ac.id,
                AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
            )
        ).first()
        if clash:
            raise conflict("Der Fall ist bereits einem anderen Termin zugeordnet.", code="already_assigned")
    ac.status, ac.status_changed_at = status, utcnow()
    db.flush()
    audit.record(
        db,
        "appointment.case_status",
        actor,
        object_type="appointment_case",
        object_id=ac.id,
        details={"status": status},
    )


def latest_for_cases(db: Session, case_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[AppointmentCase, Appointment]]:
    """Aktueller bzw. zuletzt geänderter Termin je Fall."""
    if not case_ids:
        return {}
    rows = db.execute(
        select(AppointmentCase, Appointment)
        .join(Appointment, Appointment.id == AppointmentCase.appointment_id)
        .where(AppointmentCase.case_id.in_(case_ids))
        .order_by(AppointmentCase.case_id, AppointmentCase.created_at)
    ).all()
    out: dict[uuid.UUID, tuple[AppointmentCase, Appointment]] = {}
    for ac, a in rows:
        prev = out.get(ac.case_id)
        if prev is None or ac.status in ACTIVE_ASSIGNMENT_STATUSES or prev[0].status not in ACTIVE_ASSIGNMENT_STATUSES:
            out[ac.case_id] = (ac, a)
    return out


def needs_new_appointment_condition():  # noqa: ANN201
    """Fälle, deren letzter Termin abgesagt oder nicht wahrgenommen wurde und die keinen aktiven Termin haben."""
    latest = (
        select(AppointmentCase.case_id, func.max(AppointmentCase.status_changed_at).label("at"))
        .group_by(AppointmentCase.case_id)
        .subquery()
    )
    missed = (
        select(AppointmentCase.case_id)
        .join(
            latest, and_(latest.c.case_id == AppointmentCase.case_id, latest.c.at == AppointmentCase.status_changed_at)
        )
        .where(AppointmentCase.status.in_(("abgesagt", "nicht_wahrgenommen")))
    )
    active = select(AppointmentCase.case_id).where(AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES))
    return CareCase.id.in_(missed) & CareCase.id.not_in(active)
