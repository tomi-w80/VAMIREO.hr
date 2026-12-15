"""Vorsorgefälle: Bildung aus Profilzuordnungen, individuelle Anlässe, Angebote und Fristen (§3.4, §5, §7).

`sync_employee` ist die einzige Stelle, die profilbasierte Fälle anlegt oder beendet. Mehrfachzuordnungen
erzeugen höchstens einen offenen Fall je Person und Anlass (A01). Wegfallende Anforderungen werden beendet,
nie gelöscht (A06); nachgehende Vorsorge bleibt gesondert offen.
"""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.core.time import berlin_today, utcnow
from app.models import ActivityProfile, CareCase, Completion, Employee, EmployeeProfile, Measure, Offer, ProfileMeasure
from app.services import audit
from app.services.audit import Actor
from app.services.deadlines import CompletionEvent, DeadlineResult, OfferEvent, Rule, compute, merge_rules


def rule_for(case: CareCase, measure: Measure) -> Rule:
    return Rule(
        type=case.type,
        lead_months=measure.lead_months,
        second_months=case.second_months,
        repeat_months=case.repeat_months,
        horizon_days=max(measure.reminder_days or [90]),
    )


def active_offers(db: Session, case_id: uuid.UUID) -> list[Offer]:
    return list(
        db.execute(
            select(Offer).where(Offer.case_id == case_id, Offer.voided_at.is_(None)).order_by(Offer.offered_on)
        ).scalars()
    )


def active_completions(db: Session, case_id: uuid.UUID) -> list[Completion]:
    return list(
        db.execute(
            select(Completion)
            .where(Completion.case_id == case_id, Completion.superseded_at.is_(None))
            .order_by(Completion.performed_on)
        ).scalars()
    )


def evaluate(db: Session, case: CareCase, today: date | None = None) -> DeadlineResult:
    measure = db.get(Measure, case.measure_id)
    assert measure is not None
    return compute(
        rule_for(case, measure),
        today=today or berlin_today(),
        activity_start=case.activity_start,
        offers=[OfferEvent(o.offered_on, o.response) for o in active_offers(db, case.id)],
        completions=[CompletionEvent(c.performed_on, c.next_date) for c in active_completions(db, case.id)],
        history=case.history,
        target_date=case.target_date,
        status=case.status,
    )


def refresh(db: Session, case: CareCase, today: date | None = None) -> DeadlineResult:
    """Fristberechnung ausführen und Momentaufnahme für Listen speichern (§5.1: bei Datenänderung)."""
    result = evaluate(db, case, today)
    clar = list(result.clarifications)
    if case.conflict and not case.conflict_confirmed_at:
        clar.append(case.conflict)
    light = "grau" if clar and case.status != "beendet" else result.light
    if (case.due_date, case.light, case.clarifications) != (result.due_date, light, clar):
        case.due_date, case.light, case.clarifications = result.due_date, light, clar
    case.computed_at = utcnow()
    return result


@dataclass
class _Requirement:
    measure: Measure
    candidates: list[tuple[str, int | None, int | None]]
    starts: list[date]
    profile_ids: list[uuid.UUID]


def _profile_active(ep: EmployeeProfile, profile: ActivityProfile, today: date) -> bool:
    if ep.valid_until and ep.valid_until < today:
        return False
    if profile.valid_until and profile.valid_until < today:
        return False
    return profile.released


def _measure_active(m: Measure, today: date) -> bool:
    return m.status == "freigegeben" and not (m.valid_until and m.valid_until < today)


def required_measures(db: Session, employee: Employee, today: date | None = None) -> dict[uuid.UUID, _Requirement]:
    today = today or berlin_today()
    reqs: dict[uuid.UUID, _Requirement] = {}
    if employee.status == "ausgeschieden":
        return reqs
    rows = db.execute(
        select(EmployeeProfile, ActivityProfile, ProfileMeasure, Measure)
        .join(ActivityProfile, ActivityProfile.id == EmployeeProfile.profile_id)
        .join(ProfileMeasure, ProfileMeasure.profile_id == ActivityProfile.id)
        .join(Measure, Measure.id == ProfileMeasure.measure_id)
        .where(EmployeeProfile.employee_id == employee.id)
    ).all()
    for ep, profile, pm, measure in rows:
        if not (_profile_active(ep, profile, today) and _measure_active(measure, today)):
            continue
        second = (
            min(v for v in (measure.second_months, pm.second_months_override) if v)
            if (measure.second_months or pm.second_months_override)
            else None
        )
        repeat = (
            min(v for v in (measure.repeat_months, pm.repeat_months_override) if v)
            if (measure.repeat_months or pm.repeat_months_override)
            else None
        )
        req = reqs.setdefault(measure.id, _Requirement(measure, [], [], []))
        req.candidates.append((pm.type_override or measure.type, second, repeat))
        start = ep.valid_from or employee.employment_start
        if start:
            req.starts.append(start)
        req.profile_ids.append(profile.id)
    return reqs


def open_cases(db: Session, employee_id: uuid.UUID) -> list[CareCase]:
    return list(
        db.execute(select(CareCase).where(CareCase.employee_id == employee_id, CareCase.status != "beendet")).scalars()
    )


def _end(case: CareCase, measure: Measure, reason: str, today: date, *, allow_subsequent: bool = True) -> str:
    case.activity_end = case.activity_end or today
    case.end_reason = reason
    if allow_subsequent and measure.subsequent and case.status == "aktiv":
        case.status = "nachgehend"
        return "nachgehend"
    case.status = "beendet"
    case.ended_at = utcnow()
    return "beendet"


def sync_employee(db: Session, employee: Employee, actor: Actor, today: date | None = None) -> dict[str, int]:
    """Profilbasierte Fälle mit den aktiven Zuordnungen abgleichen und alle offenen Fälle neu berechnen."""
    today = today or berlin_today()
    counts = {"created": 0, "updated": 0, "ended": 0, "subsequent": 0}
    reqs = required_measures(db, employee, today)
    existing = {c.measure_id: c for c in open_cases(db, employee.id)}
    for measure_id, req in reqs.items():
        type_, second, repeat, conflict_text = merge_rules(req.candidates)
        start = min(req.starts) if req.starts else None
        case = existing.get(measure_id)
        if case is None:
            case = CareCase(
                id=uuid.uuid4(),
                employee_id=employee.id,
                measure_id=measure_id,
                origin="profil",
                type=type_,
                status="aktiv",
                activity_start=start,
                second_months=second,
                repeat_months=repeat,
                source_profile_ids=sorted(set(req.profile_ids)),
                conflict=conflict_text,
                # Tätigkeitsbeginn in der Vergangenheit ohne bekannte Historie: Klärfall statt Annahme (A14)
                history="unbekannt" if start and start < today else "neu",
                provider_id=req.measure.provider_id,
            )
            db.add(case)
            db.flush()
            audit.record(
                db,
                "case.created",
                actor,
                object_type="care_case",
                object_id=case.id,
                details={"origin": "profil", "measure": req.measure.code},
            )
            counts["created"] += 1
        else:
            changed = False
            if case.origin == "profil" or case.type != type_:
                if (case.type, case.second_months, case.repeat_months) != (type_, second, repeat):
                    case.type, case.second_months, case.repeat_months = type_, second, repeat
                    changed = True
            if sorted(case.source_profile_ids or []) != sorted(set(req.profile_ids)):
                case.source_profile_ids = sorted(set(req.profile_ids))
                changed = True
            if case.conflict != conflict_text:
                case.conflict = conflict_text
                case.conflict_confirmed_at = None
                case.conflict_confirmed_by = None
                changed = True
            if case.activity_start is None and start:
                case.activity_start = start
                changed = True
            if case.status == "nachgehend":  # erneut exponiert
                case.status, case.activity_end, case.end_reason = "aktiv", None, None
                changed = True
            if changed:
                counts["updated"] += 1
                audit.record(
                    db,
                    "case.updated",
                    actor,
                    object_type="care_case",
                    object_id=case.id,
                    details={"type": type_, "second_months": second, "repeat_months": repeat},
                )
    for measure_id, case in existing.items():
        if measure_id in reqs or case.origin != "profil" or case.status != "aktiv":
            if employee.status == "ausgeschieden" and case.status == "aktiv" and case.origin == "individuell":
                measure = db.get(Measure, case.measure_id)
                assert measure is not None
                _end(case, measure, "Beschäftigung beendet", employee.employment_end or today)
                counts["ended"] += 1
            continue
        measure = db.get(Measure, measure_id)
        assert measure is not None
        reason = "Beschäftigung beendet" if employee.status == "ausgeschieden" else "Anforderung aus Profil entfallen"
        outcome = _end(case, measure, reason, employee.employment_end or today)
        counts["subsequent" if outcome == "nachgehend" else "ended"] += 1
        audit.record(
            db,
            "case.ended",
            actor,
            object_type="care_case",
            object_id=case.id,
            details={"reason": reason, "status": outcome},
        )
    db.flush()
    for case in open_cases(db, employee.id):
        refresh(db, case, today)
    return counts


def affected_by_profile(db: Session, profile_id: uuid.UUID) -> list[Employee]:
    """Betroffene Beschäftigte einer Profil- oder Regeländerung (§3.3: Prüfung vor Aktivierung)."""
    return list(
        db.execute(
            select(Employee)
            .join(EmployeeProfile, EmployeeProfile.employee_id == Employee.id)
            .where(EmployeeProfile.profile_id == profile_id, Employee.status != "ausgeschieden")
            .distinct()
        ).scalars()
    )


def affected_by_measure(db: Session, measure_id: uuid.UUID) -> list[Employee]:
    return list(
        db.execute(
            select(Employee)
            .join(EmployeeProfile, EmployeeProfile.employee_id == Employee.id)
            .join(ProfileMeasure, ProfileMeasure.profile_id == EmployeeProfile.profile_id)
            .where(ProfileMeasure.measure_id == measure_id, Employee.status != "ausgeschieden")
            .distinct()
        ).scalars()
    )


def sync_all(db: Session, actor: Actor, employees: list[Employee] | None = None) -> dict[str, int]:
    totals = {"employees": 0, "created": 0, "updated": 0, "ended": 0, "subsequent": 0}
    if employees is None:
        employees = list(db.execute(select(Employee)).scalars())
    for emp in employees:
        counts = sync_employee(db, emp, actor)
        totals["employees"] += 1
        for k, v in counts.items():
            totals[k] += v
    return totals


# --- Individuelle Anlässe und Fallbearbeitung ------------------------------------------------------------


def create_individual(
    db: Session,
    actor: Actor,
    employee: Employee,
    measure: Measure,
    *,
    reason: str,
    type_: str | None,
    activity_start: date | None,
    target_date: date | None,
) -> CareCase:
    """HR ergänzt einen Anlass ohne Profil, z. B. Wunschvorsorge (A15) oder geänderte Gefährdung."""
    if measure.status != "freigegeben":
        raise bad_request("Die Maßnahme ist nicht freigegeben.", {"measure_id": "Nicht freigegeben"})
    if employee.status == "ausgeschieden" and not measure.subsequent:
        raise bad_request("Die Beschäftigung ist beendet.", {"employee_id": "Ausgeschieden"})
    if any(c.measure_id == measure.id for c in open_cases(db, employee.id)):
        raise conflict("Für diesen Anlass besteht bereits ein offener Fall.", code="case_exists")
    reason = reason.strip()
    if len(reason) < 5:
        raise bad_request("Bitte begründen Sie den individuellen Anlass.", {"reason": "Begründung fehlt"})
    case = CareCase(
        id=uuid.uuid4(),
        employee_id=employee.id,
        measure_id=measure.id,
        origin="individuell",
        reason=reason[:500],
        type=type_ or measure.type,
        status="aktiv",
        activity_start=activity_start,
        second_months=measure.second_months,
        repeat_months=measure.repeat_months,
        history="neu",
        target_date=target_date,
        provider_id=measure.provider_id,
        created_by=actor.user_id,
    )
    db.add(case)
    db.flush()
    refresh(db, case)
    audit.record(
        db,
        "case.created",
        actor,
        object_type="care_case",
        object_id=case.id,
        details={"origin": "individuell", "measure": measure.code, "type": case.type},
    )
    return case


def end_case(db: Session, actor: Actor, case: CareCase, reason: str) -> None:
    if case.status == "beendet":
        raise conflict("Der Fall ist bereits beendet.", code="case_closed")
    if len(reason.strip()) < 5:
        raise bad_request("Bitte geben Sie einen organisatorischen Grund an.", {"reason": "Grund fehlt"})
    measure = db.get(Measure, case.measure_id)
    assert measure is not None
    # Ein manuelles Ende beendet auch eine nachgehende Vorsorge (Entscheidung liegt bei HR)
    _end(case, measure, reason.strip()[:300], berlin_today(), allow_subsequent=False)
    refresh(db, case)
    audit.record(
        db,
        "case.ended",
        actor,
        object_type="care_case",
        object_id=case.id,
        details={"reason": "manuell", "status": case.status},
    )


def confirm_conflict(db: Session, actor: Actor, case: CareCase) -> None:
    if not case.conflict:
        raise bad_request("Für diesen Fall besteht kein Konflikt.")
    case.conflict_confirmed_at = utcnow()
    case.conflict_confirmed_by = actor.user_id
    refresh(db, case)
    audit.record(db, "case.conflict_confirmed", actor, object_type="care_case", object_id=case.id)


def resolve_history(db: Session, actor: Actor, case: CareCase) -> None:
    """Klärfall „Historie unbekannt“ abschließen: erfasste Altnachweise gelten, sonst gilt der Fall als offen."""
    if case.history != "unbekannt":
        raise bad_request("Die Vorsorgehistorie ist bereits geklärt.")
    case.history = "geklaert"
    refresh(db, case)
    audit.record(db, "case.history_resolved", actor, object_type="care_case", object_id=case.id)


def update_case(
    db: Session,
    actor: Actor,
    case: CareCase,
    *,
    activity_start: date | None,
    target_date: date | None,
    provider_id: uuid.UUID | None,
) -> None:
    before = {
        "activity_start": str(case.activity_start),
        "target_date": str(case.target_date),
        "provider_id": str(case.provider_id),
    }
    case.activity_start, case.target_date, case.provider_id = activity_start, target_date, provider_id
    refresh(db, case)
    audit.record(
        db,
        "case.updated",
        actor,
        object_type="care_case",
        object_id=case.id,
        details={
            "before": before,
            "after": {
                "activity_start": str(activity_start),
                "target_date": str(target_date),
                "provider_id": str(provider_id),
            },
        },
    )


# --- Angebote ----------------------------------------------------------------------------------------------


def record_offer(
    db: Session, actor: Actor, case: CareCase, *, offered_on: date, channel: str, invitation_id: uuid.UUID | None = None
) -> Offer:
    """Angebotsunterbreitung bzw. Veranlassung dokumentieren. Für Pflichtvorsorge ist das keine Teilnahme (A04)."""
    if case.status == "beendet":
        raise conflict("Der Fall ist beendet.", code="case_closed")
    if offered_on > berlin_today():
        raise bad_request("Das Datum darf nicht in der Zukunft liegen.", {"offered_on": "Zukunft"})
    offer = Offer(id=uuid.uuid4(), case_id=case.id, offered_on=offered_on, channel=channel, recorded_by=actor.user_id)
    db.add(offer)
    db.flush()
    refresh(db, case)
    audit.record(
        db,
        "offer.recorded",
        actor,
        object_type="offer",
        object_id=offer.id,
        details={"case_id": str(case.id), "channel": channel, "invitation_id": str(invitation_id or "")},
    )
    return offer


def set_response(db: Session, actor: Actor, case: CareCase, offer: Offer, response: str, on: date | None) -> None:
    """Rückmeldung erfassen. Eine Ablehnung wird ohne Begründung gespeichert (§9)."""
    if offer.voided_at:
        raise conflict("Das Angebot wurde annulliert.", code="offer_voided")
    offer.response = response
    offer.response_on = on if response != "offen" else None
    refresh(db, case)
    audit.record(db, "offer.response", actor, object_type="offer", object_id=offer.id, details={"response": response})


def void_offer(db: Session, actor: Actor, case: CareCase, offer: Offer, reason: str) -> None:
    if offer.voided_at:
        return
    if len(reason.strip()) < 5:
        raise bad_request("Bitte geben Sie einen organisatorischen Grund an.", {"reason": "Grund fehlt"})
    offer.voided_at, offer.voided_by, offer.void_reason = utcnow(), actor.user_id, reason.strip()[:300]
    refresh(db, case)
    audit.record(db, "offer.voided", actor, object_type="offer", object_id=offer.id)
