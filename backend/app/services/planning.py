"""Anpassbare Jahresplanung (Pflichtenheft §7.1, A24–A26).

Grundsätze:
- Der Plan ist organisatorisch: Praxistage, Zeitfenster und Ersatztermine mit Dienst, Standort, Bereich,
  Maßnahme und Kapazität. Er enthält keine Personen und keine medizinischen Angaben.
- Fälligkeiten werden nie durch den Plan verändert. Die Auswertung zeigt, welche Fälle rechtzeitig
  abgedeckt sind, und macht Konflikte sichtbar; sie trifft keine Entscheidung (CLAUDE.md Regel 2).
- Planstände: Wurde einem Stand zugestimmt oder wurde er freigegeben, eröffnet die nächste Änderung einen
  neuen Stand. Freigabe erst, wenn nach der letzten wesentlichen Änderung beide Beteiligten zugestimmt haben.
  Ob eine Änderung wesentlich ist, legt die Personalabteilung fest; das System schlägt einen Wert vor.
- Termine entstehen nur ausdrücklich über die Terminverwaltung. Änderungen an Planeinträgen mit Termin
  laufen über app/services/appointments.py (Änderungsmitteilung statt stillschweigender Umbuchung).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, forbidden, not_found
from app.core.time import berlin_today, utcnow
from app.models import (
    AnnualPlan,
    Appointment,
    AppointmentCase,
    CareCase,
    Completion,
    Employee,
    Location,
    Measure,
    OrgUnit,
    PlanChange,
    PlanItem,
    PlanProposal,
    PlanReview,
    Provider,
)
from app.models.letters import ACTIVE_ASSIGNMENT_STATUSES
from app.models.planning import REVIEW_PARTIES
from app.services import appointments as appt_svc
from app.services import audit
from app.services.audit import Actor
from app.services.deadlines import add_months

PROPOSE_PERMISSION = "plan.propose"
REVIEW_PERMISSION = {"betriebsarzt": "plan.review_physician", "arbeitsschutz": "plan.review_safety"}
PARTY_LABEL = {"betriebsarzt": "Betriebsarzt", "arbeitsschutz": "Arbeitsschutz", "bereichsleitung": "Bereichsleitung"}
KIND_LABEL = {"praxistag": "Praxistag", "zeitfenster": "Zeitfenster", "ersatztermin": "Ersatztermin"}
SERIES_INTERVALS = ("woechentlich", "zweiwoechentlich", "monatlich")
#: Felder, deren Änderung standardmäßig als wesentlich vorgeschlagen wird
SUBSTANTIAL_FIELDS = ("kind", "provider_id", "location_id", "org_unit_id", "measure_id", "day_from", "day_to")
APPOINTMENT_FIELDS = ("day_from", "start_time", "end_time", "place", "provider_id")


# --------------------------------------------------------------------------- Grundfunktionen


def get_plan(db: Session, plan_id: uuid.UUID) -> AnnualPlan:
    plan = db.get(AnnualPlan, plan_id)
    if plan is None:
        raise not_found()
    return plan


def get_item(db: Session, plan: AnnualPlan, item_id: uuid.UUID) -> PlanItem:
    item = db.get(PlanItem, item_id)
    if item is None or item.plan_id != plan.id:
        raise not_found()
    return item


def _fmt(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def describe_item(item: PlanItem) -> str:
    when = _fmt(item.day_from) if item.day_from == item.day_to else f"{_fmt(item.day_from)}–{_fmt(item.day_to)}"
    return f"{KIND_LABEL[item.kind]} {when}"


def snapshot(item: PlanItem) -> dict:
    def s(v: object) -> object:
        if isinstance(v, date | time):
            return v.isoformat()[:5] if isinstance(v, time) else v.isoformat()
        if isinstance(v, uuid.UUID):
            return str(v)
        return v

    keys = (
        "kind",
        "status",
        "provider_id",
        "location_id",
        "org_unit_id",
        "measure_id",
        "day_from",
        "day_to",
        "start_time",
        "end_time",
        "place",
        "capacity",
        "note",
    )
    return {k: s(getattr(item, k)) for k in keys}


def _record(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    action: str,
    summary: str,
    *,
    item: PlanItem | None = None,
    before: dict | None = None,
    after: dict | None = None,
    substantial: bool = False,
    reason: str | None = None,
    new_revision: bool = True,
) -> PlanChange:
    """Protokolliert eine Planänderung. Ist der aktuelle Stand eingefroren, entsteht ein neuer Stand."""
    if new_revision and plan.frozen_revision == plan.revision:
        plan.revision += 1
    if substantial and plan.review_started_at is not None and new_revision:
        plan.substantial_revision = plan.revision
    change = PlanChange(
        id=uuid.uuid4(),
        plan_id=plan.id,
        revision=plan.revision,
        action=action,
        item_id=item.id if item else None,
        substantial=bool(substantial and plan.review_started_at is not None),
        summary=summary[:500],
        before=before,
        after=after,
        reason=(reason or "").strip()[:300] or None,
        actor_id=actor.user_id,
    )
    db.add(change)
    refresh_status(db, plan)
    db.flush()
    audit.record(
        db,
        f"plan.{action}",
        actor,
        object_type="annual_plan",
        object_id=plan.id,
        details={"revision": plan.revision, "item_id": str(item.id) if item else None, "substantial": substantial},
    )
    return change


# --------------------------------------------------------------------------- Abstimmung und Status


def approvals(db: Session, plan: AnnualPlan) -> dict[str, PlanReview | None]:
    """Maßgebliche Abstimmung je Beteiligtem: jüngste Erklärung seit der letzten wesentlichen Änderung."""
    result: dict[str, PlanReview | None] = dict.fromkeys(REVIEW_PARTIES)
    if plan.review_started_at is None:
        return result
    rows = db.execute(
        select(PlanReview)
        .where(PlanReview.plan_id == plan.id, PlanReview.revision >= plan.substantial_revision)
        .order_by(PlanReview.created_at, PlanReview.id)
    ).scalars()
    for r in rows:
        result[r.party] = r
    return result


def approvals_complete(db: Session, plan: AnnualPlan) -> bool:
    return all(r is not None and r.result == "zugestimmt" for r in approvals(db, plan).values())


def refresh_status(db: Session, plan: AnnualPlan) -> None:
    db.flush()
    if plan.review_started_at is None:
        plan.status = "entwurf"
    elif plan.released_revision == plan.revision:
        plan.status = "freigegeben"
    elif plan.released_revision is not None:
        plan.status = "geaendert"
    elif approvals_complete(db, plan):
        plan.status = "abgestimmt"
    else:
        plan.status = "in_abstimmung"


def create_plan(db: Session, actor: Actor, year: int, title: str | None) -> AnnualPlan:
    if db.execute(select(AnnualPlan.id).where(AnnualPlan.year == year)).first():
        raise conflict(f"Für {year} gibt es bereits einen Jahresplan.", code="plan_exists")
    plan = AnnualPlan(
        id=uuid.uuid4(),
        year=year,
        title=(title or "").strip() or f"Jahresplanung {year}",
        status="entwurf",
        revision=1,
        substantial_revision=1,
        created_by=actor.user_id,
    )
    db.add(plan)
    db.flush()
    _record(db, actor, plan, "angelegt", f"Jahresplan {year} angelegt", new_revision=False)
    return plan


def start_review(db: Session, actor: Actor, plan: AnnualPlan) -> None:
    if plan.review_started_at is not None:
        raise conflict("Die Abstimmung wurde bereits begonnen.", code="review_started")
    if not _active_items(db, plan):
        raise bad_request("Der Plan enthält noch keine Einträge.", code="plan_empty")
    plan.review_started_at = utcnow()
    plan.substantial_revision = plan.revision
    _record(db, actor, plan, "abstimmung_begonnen", f"Abstimmung zu Stand {plan.revision} begonnen", new_revision=False)


@dataclass
class ReviewData:
    party: str
    result: str
    channel: str
    reviewed_on: date
    participant: str | None = None
    method: str | None = None
    comment: str | None = None


def record_review(db: Session, principal: Principal, plan: AnnualPlan, data: ReviewData) -> PlanReview:
    """Abstimmung erfassen: Beteiligte selbst (Konto) oder HR für eine externe Abstimmung."""
    if plan.review_started_at is None:
        raise conflict("Die Abstimmung wurde noch nicht begonnen.", code="review_not_started")
    if data.reviewed_on > berlin_today():
        raise bad_request("Das Abstimmungsdatum darf nicht in der Zukunft liegen.", {"reviewed_on": "in der Zukunft"})
    if data.channel == "konto":
        if not principal.has_system(REVIEW_PERMISSION[data.party]):
            raise forbidden(f"Sie können keine Abstimmung als {PARTY_LABEL[data.party]} erklären.")
        participant, method = None, None
    else:
        if not principal.has_system("plan.manage"):
            raise forbidden("Externe Abstimmungen erfasst die Personalabteilung.")
        participant = (data.participant or "").strip()
        method = (data.method or "").strip()
        if len(participant) < 2 or len(method) < 2:
            raise bad_request(
                "Bitte Beteiligte und Art der externen Abstimmung angeben.",
                {"participant": "Pflichtfeld" if len(participant) < 2 else "", "method": "Pflichtfeld"},
            )
    comment = (data.comment or "").strip() or None
    if data.result == "rueckmeldung" and not comment:
        raise bad_request("Bitte die organisatorische Rückmeldung kurz beschreiben.", {"comment": "Pflichtfeld"})
    review = PlanReview(
        id=uuid.uuid4(),
        plan_id=plan.id,
        revision=plan.revision,
        party=data.party,
        result=data.result,
        channel=data.channel,
        participant=participant,
        method=method,
        reviewed_on=data.reviewed_on,
        comment=comment,
        user_id=principal.user.id,
    )
    db.add(review)
    # Der abgestimmte Stand wird eingefroren; die nächste Änderung eröffnet einen neuen Stand.
    plan.frozen_revision = plan.revision
    verb = "zugestimmt" if data.result == "zugestimmt" else "Rückmeldung gegeben"
    how = "eigenes Konto" if data.channel == "konto" else f"extern: {participant}, {method}"
    _record(
        db,
        principal.actor,
        plan,
        "abstimmung",
        f"{PARTY_LABEL[data.party]} hat Stand {plan.revision} {verb} ({how}, {_fmt(data.reviewed_on)})",
        new_revision=False,
    )
    return review


def release(db: Session, principal: Principal, plan: AnnualPlan) -> None:
    if plan.review_started_at is None:
        raise conflict("Vor der Freigabe muss die Abstimmung begonnen werden.", code="review_not_started")
    if plan.released_revision == plan.revision:
        raise conflict("Dieser Planstand ist bereits freigegeben.", code="already_released")
    current = approvals(db, plan)
    missing = [PARTY_LABEL[p] for p, r in current.items() if r is None or r.result != "zugestimmt"]
    if missing:
        raise conflict(
            "Freigabe erst nach dokumentierter Zustimmung beider Beteiligten zum aktuellen Stand. Es fehlt: "
            + ", ".join(missing)
            + ".",
            code="approval_missing",
        )
    if any(r is not None and r.channel == "konto" and r.user_id == principal.user.id for r in current.values()):
        raise conflict(
            "Wer selbst als Beteiligte zugestimmt hat, kann den Plan nicht freigeben (Vier-Augen-Prinzip).",
            code="four_eyes",
        )
    plan.released_revision = plan.revision
    plan.frozen_revision = plan.revision
    plan.released_at = utcnow()
    plan.released_by = principal.user.id
    # Stand der Freigabe festhalten: Grundlage des Exports für Rollen ohne Bearbeitungsrecht (A28)
    plan.released_snapshot = [{"id": str(i.id), **snapshot(i)} for i in _active_items(db, plan)]
    _record(db, principal.actor, plan, "freigegeben", f"Stand {plan.revision} freigegeben", new_revision=False)


# --------------------------------------------------------------------------- Planeinträge


@dataclass
class ItemData:
    kind: str
    provider_id: uuid.UUID
    day_from: date
    day_to: date | None = None
    location_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    measure_id: uuid.UUID | None = None
    start_time: time | None = None
    end_time: time | None = None
    place: str | None = None
    capacity: int | None = None
    note: str | None = None
    replaces_item_id: uuid.UUID | None = None


@dataclass
class SeriesSpec:
    interval: str
    count: int


@dataclass
class ChangeResult:
    items: list[PlanItem] = field(default_factory=list)
    notices: list[uuid.UUID] = field(default_factory=list)


def _active_items(db: Session, plan: AnnualPlan) -> list[PlanItem]:
    return list(
        db.execute(
            select(PlanItem).where(PlanItem.plan_id == plan.id, PlanItem.status == "aktiv").order_by(PlanItem.day_from)
        ).scalars()
    )


def _validate(db: Session, plan: AnnualPlan, data: ItemData) -> ItemData:
    day_to = data.day_to if data.kind == "zeitfenster" and data.day_to else data.day_from
    if data.kind == "zeitfenster" and data.day_to is None:
        raise bad_request("Bitte das Ende des Zeitfensters angeben.", {"day_to": "Pflichtfeld"})
    if day_to < data.day_from:
        raise bad_request("Das Ende des Zeitfensters liegt vor dem Beginn.", {"day_to": "vor Beginn"})
    if data.day_from.year != plan.year or day_to.year != plan.year:
        raise bad_request(f"Planeinträge müssen im Jahr {plan.year} liegen.", {"day_from": "außerhalb des Planjahres"})
    if data.end_time and not data.start_time:
        raise bad_request("Ohne Beginn kann kein Ende angegeben werden.", {"start_time": "fehlt"})
    if data.end_time and data.start_time and data.end_time <= data.start_time:
        raise bad_request("Das Ende muss nach dem Beginn liegen.", {"end_time": "vor Beginn"})
    if data.capacity is not None and data.capacity < 1:
        raise bad_request("Die Kapazität muss mindestens 1 sein.", {"capacity": "ungültig"})
    provider = db.get(Provider, data.provider_id)
    if provider is None or not provider.active:
        raise bad_request("Bitte einen aktiven arbeitsmedizinischen Dienst wählen.", {"provider_id": "ungültig"})
    if data.location_id and db.get(Location, data.location_id) is None:
        raise bad_request("Unbekannter Standort.", {"location_id": "ungültig"})
    if data.org_unit_id and db.get(OrgUnit, data.org_unit_id) is None:
        raise bad_request("Unbekannte Organisationseinheit.", {"org_unit_id": "ungültig"})
    if data.measure_id and db.get(Measure, data.measure_id) is None:
        raise bad_request("Unbekannte Maßnahme.", {"measure_id": "ungültig"})
    if data.kind == "ersatztermin":
        orig = db.get(PlanItem, data.replaces_item_id) if data.replaces_item_id else None
        if orig is None or orig.plan_id != plan.id:
            raise bad_request("Ein Ersatztermin braucht den ersetzten Planeintrag.", {"replaces_item_id": "fehlt"})
    elif data.replaces_item_id:
        raise bad_request("Nur Ersatztermine verweisen auf einen anderen Eintrag.", {"replaces_item_id": "unzulässig"})
    return replace(
        data,
        day_to=day_to,
        place=(data.place or "").strip() or None,
        note=(data.note or "").strip() or None,
    )


def _apply(item: PlanItem, data: ItemData) -> None:
    item.kind, item.provider_id = data.kind, data.provider_id
    item.location_id, item.org_unit_id, item.measure_id = data.location_id, data.org_unit_id, data.measure_id
    item.day_from, item.day_to = data.day_from, data.day_to or data.day_from
    item.start_time, item.end_time = data.start_time, data.end_time
    item.place, item.capacity, item.note = data.place, data.capacity, data.note
    item.replaces_item_id = data.replaces_item_id


def _series_days(start: date, spec: SeriesSpec) -> list[date]:
    if spec.interval not in SERIES_INTERVALS or not 2 <= spec.count <= 52:
        raise bad_request("Ungültige Serie (2 bis 52 Termine).", {"series": "ungültig"})
    if spec.interval == "monatlich":
        return [add_months(start, i) for i in range(spec.count)]
    step = 7 if spec.interval == "woechentlich" else 14
    return [start + timedelta(days=step * i) for i in range(spec.count)]


def add_items(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    data: ItemData,
    *,
    series: SeriesSpec | None = None,
    substantial: bool | None = None,
    reason: str | None = None,
) -> ChangeResult:
    data = _validate(db, plan, data)
    days = [data.day_from]
    series_id = None
    if series is not None:
        if data.kind != "praxistag":
            raise bad_request("Serien sind nur für Praxistage vorgesehen.", {"series": "nur Praxistage"})
        days = _series_days(data.day_from, series)
        if days[-1].year != plan.year:
            raise bad_request(
                f"Die Serie reicht über das Jahr {plan.year} hinaus. Bitte weniger Termine wählen.",
                {"series": "über das Planjahr hinaus"},
            )
        series_id = uuid.uuid4()
    result = ChangeResult()
    for d in days:
        item = PlanItem(id=uuid.uuid4(), plan_id=plan.id, status="aktiv", series_id=series_id, created_by=actor.user_id)
        _apply(item, replace(data, day_from=d, day_to=d if data.kind != "zeitfenster" else data.day_to))
        db.add(item)
        result.items.append(item)
    db.flush()
    first = result.items[0]
    if series_id:
        summary = f"Serie mit {len(days)} Praxistagen ab {_fmt(days[0])} angelegt"
    else:
        summary = f"{describe_item(first)} angelegt"
    _record(
        db,
        actor,
        plan,
        "eintrag_angelegt",
        summary,
        item=first,
        after=snapshot(first) | ({"series_count": len(days)} if series_id else {}),
        substantial=True if substantial is None else substantial,
        reason=reason,
    )
    return result


def update_item(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    item: PlanItem,
    data: ItemData,
    *,
    substantial: bool | None = None,
    reason: str | None = None,
) -> ChangeResult:
    if item.status != "aktiv":
        raise conflict("Ein entfallener Eintrag kann nicht mehr geändert werden.", code="item_dropped")
    if data.kind != item.kind and (item.kind == "ersatztermin" or data.kind == "ersatztermin"):
        raise bad_request("Die Art eines Ersatztermins kann nicht geändert werden.", {"kind": "unzulässig"})
    if item.appointment_id and data.kind == "zeitfenster":
        raise bad_request("Ein Eintrag mit Termin kann kein Zeitfenster werden.", {"kind": "unzulässig"})
    data = _validate(db, plan, replace(data, replaces_item_id=item.replaces_item_id))
    before = snapshot(item)
    _apply(item, data)
    after = snapshot(item)
    changed = [k for k in after if before[k] != after[k]]
    if not changed:
        return ChangeResult(items=[item])
    result = ChangeResult(items=[item])
    if item.appointment_id and any(k in changed for k in (*APPOINTMENT_FIELDS, "capacity", "location_id", "note")):
        appt = db.get(Appointment, item.appointment_id)
        if appt is not None and appt.status != "abgesagt":
            place = item.place or appt.place
            res = appt_svc.update(
                db,
                actor,
                appt,
                appt_svc.AppointmentData(
                    provider_id=item.provider_id,
                    day=item.day_from,
                    start_time=item.start_time,
                    end_time=item.end_time,
                    place=place,
                    location_id=item.location_id,
                    capacity=item.capacity,
                    note=item.note,
                ),
                reason,
            )
            result.notices = list(res.get("notices", []))
    default_substantial = any(k in SUBSTANTIAL_FIELDS for k in changed)
    _record(
        db,
        actor,
        plan,
        "eintrag_geaendert",
        f"{describe_item(item)} geändert: {', '.join(changed)}",
        item=item,
        before={k: before[k] for k in changed},
        after={k: after[k] for k in changed},
        substantial=default_substantial if substantial is None else substantial,
        reason=reason,
    )
    return result


def drop_item(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    item: PlanItem,
    reason: str,
    *,
    substantial: bool | None = None,
) -> ChangeResult:
    if item.status != "aktiv":
        raise conflict("Der Eintrag ist bereits entfallen.", code="item_dropped")
    if len((reason or "").strip()) < 5:
        raise bad_request("Bitte einen organisatorischen Grund angeben.", {"reason": "Grund fehlt"})
    result = ChangeResult(items=[item])
    if item.appointment_id:
        appt = db.get(Appointment, item.appointment_id)
        if appt is not None:
            result.notices = list(appt_svc.cancel(db, actor, appt, reason).get("notices", []))
    before = snapshot(item)
    item.status = "entfallen"
    _record(
        db,
        actor,
        plan,
        "eintrag_entfallen",
        f"{describe_item(item)} entfällt",
        item=item,
        before=before,
        after=snapshot(item),
        substantial=True if substantial is None else substantial,
        reason=reason,
    )
    return result


def split_item(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    item: PlanItem,
    day: date,
    capacity: int | None,
    *,
    substantial: bool | None = None,
    reason: str | None = None,
) -> ChangeResult:
    """Aufteilen: Zeitfenster am Tag `day` teilen bzw. für einen Praxistag einen weiteren Tag mit Teilkapazität."""
    if item.status != "aktiv":
        raise conflict("Ein entfallener Eintrag kann nicht aufgeteilt werden.", code="item_dropped")
    before = snapshot(item)
    new = PlanItem(id=uuid.uuid4(), plan_id=plan.id, status="aktiv", created_by=actor.user_id)
    data = ItemData(
        kind=item.kind if item.kind != "ersatztermin" else "praxistag",
        provider_id=item.provider_id,
        day_from=day,
        day_to=day,
        location_id=item.location_id,
        org_unit_id=item.org_unit_id,
        measure_id=item.measure_id,
        start_time=item.start_time,
        end_time=item.end_time,
        place=item.place,
        capacity=capacity,
        note=item.note,
    )
    if item.kind == "zeitfenster":
        if not item.day_from < day <= item.day_to:
            raise bad_request("Der Teilungstag muss innerhalb des Zeitfensters liegen.", {"day": "außerhalb"})
        data = replace(data, day_to=item.day_to, capacity=capacity)
        item.day_to = day - timedelta(days=1)
    elif capacity is not None and item.capacity is not None:
        if capacity >= item.capacity:
            raise bad_request("Die abgeteilte Kapazität muss kleiner als die bisherige sein.", {"capacity": "zu groß"})
        item.capacity -= capacity
    data = _validate(db, plan, data)
    _apply(new, data)
    db.add(new)
    db.flush()
    _record(
        db,
        actor,
        plan,
        "eintrag_aufgeteilt",
        f"{describe_item(item)} aufgeteilt; neu: {describe_item(new)}",
        item=item,
        before=before,
        after={"original": snapshot(item), "neu": snapshot(new)},
        substantial=True if substantial is None else substantial,
        reason=reason,
    )
    return ChangeResult(items=[item, new])


def merge_items(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    target: PlanItem,
    others: list[PlanItem],
    *,
    substantial: bool | None = None,
    reason: str | None = None,
) -> ChangeResult:
    """Zusammenfassen: weitere Einträge desselben Dienstes und derselben Art gehen im Ziel auf."""
    if not others:
        raise bad_request("Bitte mindestens einen weiteren Eintrag wählen.", {"item_ids": "leer"})
    for o in [target, *others]:
        if o.status != "aktiv":
            raise conflict("Entfallene Einträge können nicht zusammengefasst werden.", code="item_dropped")
    for o in others:
        if o.id == target.id or o.kind != target.kind or o.provider_id != target.provider_id:
            raise bad_request(
                "Zusammenfassen nur für Einträge derselben Art und desselben Dienstes.", {"item_ids": "ungleich"}
            )
        if o.appointment_id:
            raise conflict(
                "Zu einem der Einträge gibt es bereits einen Termin. Bitte zuerst den Termin absagen oder "
                "die Personen in der Terminverwaltung umbuchen.",
                code="item_has_appointment",
            )
    before = snapshot(target)
    if target.capacity is not None and all(o.capacity is not None for o in others):
        target.capacity += sum(o.capacity or 0 for o in others)
    else:
        target.capacity = None
    if target.kind == "zeitfenster":
        target.day_from = min([target.day_from, *(o.day_from for o in others)])
        target.day_to = max([target.day_to, *(o.day_to for o in others)])
    for o in others:
        o.status = "entfallen"
    _record(
        db,
        actor,
        plan,
        "eintraege_zusammengefasst",
        f"{len(others) + 1} Einträge zu {describe_item(target)} zusammengefasst",
        item=target,
        before=before | {"zusammengefasst": [str(o.id) for o in others]},
        after=snapshot(target),
        substantial=True if substantial is None else substantial,
        reason=reason,
    )
    return ChangeResult(items=[target, *others])


def create_appointment(db: Session, actor: Actor, plan: AnnualPlan, item: PlanItem) -> Appointment:
    """Legt aus einem Praxistag bzw. Ersatztermin einen Termin an (ausdrücklich, durch die Personalabteilung)."""
    if plan.released_revision is None:
        raise conflict(
            "Termine aus dem Plan entstehen nach der ersten Freigabe. Dringende Einzeltermine können jederzeit "
            "direkt unter „Termine“ angelegt werden.",
            code="plan_not_released",
        )
    if item.status != "aktiv" or item.kind == "zeitfenster":
        raise bad_request("Termine entstehen nur aus aktiven Praxistagen oder Ersatzterminen.", code="item_kind")
    if item.appointment_id:
        raise conflict("Zu diesem Eintrag gibt es bereits einen Termin.", code="item_has_appointment")
    place = item.place
    if not place and item.location_id:
        loc = db.get(Location, item.location_id)
        place = loc.name if loc else None
    if not place:
        raise bad_request("Bitte am Planeintrag einen Ort oder Standort angeben.", {"place": "Pflichtfeld"})
    appt = appt_svc.create(
        db,
        actor,
        appt_svc.AppointmentData(
            provider_id=item.provider_id,
            day=item.day_from,
            start_time=item.start_time,
            end_time=item.end_time,
            place=place,
            location_id=item.location_id,
            capacity=item.capacity,
            note=item.note,
        ),
    )
    item.appointment_id = appt.id
    _record(
        db,
        actor,
        plan,
        "termin_angelegt",
        f"Termin aus {describe_item(item)} angelegt",
        item=item,
        new_revision=False,
    )
    return appt


# --------------------------------------------------------------------------- Vorschläge


def _unit_in_scope(db: Session, principal: Principal, org_unit_id: uuid.UUID | None) -> bool:
    grants = principal.grants_for(PROPOSE_PERMISSION)
    if any(g.scope_type == "global" for g in grants):
        return True
    if org_unit_id is None:
        return False
    unit = db.get(OrgUnit, org_unit_id)
    if unit is None:
        return False
    return any(g.org_unit_path and unit.path.startswith(g.org_unit_path) for g in grants)


@dataclass
class ProposalData:
    party: str
    kind: str
    comment: str
    item_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    proposed: dict = field(default_factory=dict)


def propose(db: Session, principal: Principal, plan: AnnualPlan, data: ProposalData) -> PlanProposal:
    if data.party in REVIEW_PERMISSION:
        if not principal.has_system(REVIEW_PERMISSION[data.party]):
            raise forbidden(f"Sie können keine Vorschläge als {PARTY_LABEL[data.party]} einreichen.")
        if data.org_unit_id and not _unit_in_scope(db, principal, data.org_unit_id):
            raise not_found()
    else:
        if data.org_unit_id is None:
            raise bad_request("Bitte den eigenen Bereich angeben.", {"org_unit_id": "Pflichtfeld"})
        if not _unit_in_scope(db, principal, data.org_unit_id):
            raise not_found()
    if data.org_unit_id and db.get(OrgUnit, data.org_unit_id) is None:
        raise not_found()
    if data.item_id is not None:
        get_item(db, plan, data.item_id)
    elif data.kind != "neu":
        raise bad_request("Bitte den betroffenen Planeintrag wählen.", {"item_id": "Pflichtfeld"})
    comment = data.comment.strip()
    if len(comment) < 5:
        raise bad_request("Bitte den Vorschlag kurz organisatorisch begründen.", {"comment": "Pflichtfeld"})
    p = PlanProposal(
        id=uuid.uuid4(),
        plan_id=plan.id,
        item_id=data.item_id,
        revision=plan.revision,
        party=data.party,
        kind=data.kind,
        org_unit_id=data.org_unit_id,
        proposed=data.proposed,
        comment=comment,
        status="offen",
        author_id=principal.user.id,
    )
    db.add(p)
    db.flush()
    audit.record(
        db,
        "plan.proposal_created",
        principal.actor,
        object_type="annual_plan",
        object_id=plan.id,
        details={"proposal_id": str(p.id), "party": data.party, "kind": data.kind},
    )
    return p


def proposal_item_data(p: PlanProposal, base: PlanItem | None) -> ItemData:
    """Vorschlagsangaben über den bestehenden Eintrag legen (bei „Änderung“) bzw. neu aufbauen."""
    v = p.proposed

    def u(key: str) -> uuid.UUID | None:
        return uuid.UUID(v[key]) if v.get(key) else None

    def d(key: str) -> date | None:
        return date.fromisoformat(v[key]) if v.get(key) else None

    def t(key: str) -> time | None:
        return time.fromisoformat(v[key]) if v.get(key) else None

    if base is not None:
        return ItemData(
            kind=v.get("kind") or base.kind,
            provider_id=u("provider_id") or base.provider_id,
            day_from=d("day_from") or base.day_from,
            day_to=d("day_to") or base.day_to,
            location_id=u("location_id") if "location_id" in v else base.location_id,
            org_unit_id=u("org_unit_id") if "org_unit_id" in v else base.org_unit_id,
            measure_id=u("measure_id") if "measure_id" in v else base.measure_id,
            start_time=t("start_time") if "start_time" in v else base.start_time,
            end_time=t("end_time") if "end_time" in v else base.end_time,
            place=v.get("place") if "place" in v else base.place,
            capacity=v.get("capacity") if "capacity" in v else base.capacity,
            note=base.note,
            replaces_item_id=base.replaces_item_id,
        )
    provider_id, day_from = u("provider_id"), d("day_from")
    if provider_id is None or day_from is None:
        raise bad_request(
            "Der Vorschlag enthält keinen Dienst oder kein Datum. Bitte den Eintrag selbst anlegen und den "
            "Vorschlag ohne automatische Übernahme als übernommen markieren.",
            code="proposal_incomplete",
        )
    return ItemData(
        kind=v.get("kind") or "praxistag",
        provider_id=provider_id,
        day_from=day_from,
        day_to=d("day_to"),
        location_id=u("location_id"),
        org_unit_id=u("org_unit_id") or p.org_unit_id,
        measure_id=u("measure_id"),
        start_time=t("start_time"),
        end_time=t("end_time"),
        place=v.get("place"),
        capacity=v.get("capacity"),
    )


def decide_proposal(
    db: Session,
    actor: Actor,
    plan: AnnualPlan,
    p: PlanProposal,
    *,
    accept: bool,
    apply: bool,
    note: str | None,
    substantial: bool | None = None,
) -> ChangeResult:
    if p.plan_id != plan.id:
        raise not_found()
    if p.status != "offen":
        raise conflict("Über diesen Vorschlag wurde bereits entschieden.", code="proposal_decided")
    note = (note or "").strip() or None
    if not accept and (note is None or len(note) < 5):
        raise bad_request("Bitte kurz begründen, warum der Vorschlag nicht übernommen wird.", {"note": "Pflichtfeld"})
    result = ChangeResult()
    reason = f"Vorschlag {PARTY_LABEL[p.party]}: {p.comment}"[:300]
    if accept and apply:
        base = get_item(db, plan, p.item_id) if p.item_id else None
        if p.kind == "neu":
            result = add_items(db, actor, plan, proposal_item_data(p, None), substantial=substantial, reason=reason)
        elif base is None:
            raise conflict("Der betroffene Planeintrag existiert nicht mehr.", code="item_missing")
        elif p.kind == "aenderung":
            result = update_item(
                db, actor, plan, base, proposal_item_data(p, base), substantial=substantial, reason=reason
            )
        else:
            result = drop_item(db, actor, plan, base, reason, substantial=substantial)
    p.status = "uebernommen" if accept else "abgelehnt"
    p.decided_by, p.decided_at, p.decision_note = actor.user_id, utcnow(), note
    _record(
        db,
        actor,
        plan,
        "vorschlag_entschieden",
        f"Vorschlag {PARTY_LABEL[p.party]} {'übernommen' if accept else 'nicht übernommen'}",
        new_revision=False,
        reason=note,
    )
    return result


# --------------------------------------------------------------------------- Auswertung (aggregiert)


@dataclass
class _Case:
    due: date
    provider_id: uuid.UUID | None
    location_id: uuid.UUID | None
    measure_id: uuid.UUID
    org_path: str | None
    lead_months: int
    appointment_day: date | None


@dataclass
class MonthRow:
    month: str
    due: int = 0
    covered: int = 0
    scheduled: int = 0
    uncovered: int = 0
    capacity: int = 0
    items: int = 0
    items_without_capacity: int = 0
    performed: int = 0


@dataclass
class Gap:
    month: str
    provider_id: uuid.UUID | None
    location_id: uuid.UUID | None
    measure_id: uuid.UUID
    count: int
    earliest_due: date
    reason: str  # "nicht_geplant" | "kapazitaet" | "termin_nach_faelligkeit" | "ohne_dienst"


@dataclass
class Analysis:
    months: list[MonthRow]
    gaps: list[Gap]
    overdue: int
    load: dict[uuid.UUID, int]
    overlaps: list[tuple[uuid.UUID, uuid.UUID]]


def _covers(item: PlanItem, c: _Case, today: date, paths: dict[uuid.UUID, str]) -> bool:
    if item.provider_id != c.provider_id:
        return False
    if item.location_id and item.location_id != c.location_id:
        return False
    if item.measure_id and item.measure_id != c.measure_id:
        return False
    if item.org_unit_id:
        path = paths.get(item.org_unit_id)
        if not path or not c.org_path or not c.org_path.startswith(path):
            return False
    lower = max(today, add_months(c.due, -c.lead_months))
    return item.day_from <= c.due and item.day_to >= lower


def analyse(db: Session, plan: AnnualPlan) -> Analysis:
    """Fälligkeit, Planung und Durchführung je Monat getrennt; Lücken und Konflikte nur als Anzahl (A25, A26)."""
    today = berlin_today()
    start, end = date(plan.year, 1, 1), date(plan.year, 12, 31)
    paths = {u.id: u.path for u in db.execute(select(OrgUnit)).scalars()}
    items = _active_items(db, plan)
    rows = db.execute(
        select(CareCase.id, CareCase.due_date, CareCase.provider_id, Measure.provider_id, Employee.location_id)
        .add_columns(CareCase.measure_id, Employee.org_unit_id, Measure.lead_months)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(CareCase.status != "beendet", CareCase.due_date.is_not(None), CareCase.due_date <= end)
    ).all()
    case_ids = [r[0] for r in rows]
    appt_days: dict[uuid.UUID, date] = {}
    if case_ids:
        for case_id, day in db.execute(
            select(AppointmentCase.case_id, Appointment.day)
            .join(Appointment, Appointment.id == AppointmentCase.appointment_id)
            .where(
                AppointmentCase.case_id.in_(case_ids),
                AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
                Appointment.status != "abgesagt",
            )
        ).all():
            appt_days[case_id] = min(day, appt_days.get(case_id, day))
    months = {f"{plan.year}-{m:02d}": MonthRow(month=f"{plan.year}-{m:02d}") for m in range(1, 13)}
    overdue = 0
    cases: list[_Case] = []
    for case_id, due, case_provider, measure_provider, location_id, measure_id, unit_id, lead in rows:
        if due < today:
            overdue += 1
        if due < start:
            continue
        cases.append(
            _Case(
                due=due,
                provider_id=case_provider or measure_provider,
                location_id=location_id,
                measure_id=measure_id,
                org_path=paths.get(unit_id) if unit_id else None,
                lead_months=lead or 3,
                appointment_day=appt_days.get(case_id),
            )
        )
    cases.sort(key=lambda c: c.due)
    # Restkapazität je Praxistag; None = ohne Kapazitätsangabe (unbegrenzt)
    remaining: dict[uuid.UUID, int | None] = {i.id: i.capacity for i in items if i.kind != "zeitfenster"}

    def has_room(i: PlanItem) -> bool:
        left = remaining.get(i.id)
        return i.kind == "zeitfenster" or left is None or left > 0

    load: dict[uuid.UUID, int] = defaultdict(int)
    gap_map: dict[tuple, Gap] = {}

    def gap(c: _Case, reason: str) -> None:
        key = (c.due.strftime("%Y-%m"), c.provider_id, c.location_id, c.measure_id, reason)
        g = gap_map.get(key)
        if g is None:
            gap_map[key] = Gap(key[0], c.provider_id, c.location_id, c.measure_id, 1, c.due, reason)
        else:
            g.count += 1
            g.earliest_due = min(g.earliest_due, c.due)

    for c in cases:
        row = months[c.due.strftime("%Y-%m")]
        row.due += 1
        if c.appointment_day is not None:
            if c.appointment_day <= c.due:
                row.scheduled += 1
                row.covered += 1
            else:
                row.uncovered += 1
                gap(c, "termin_nach_faelligkeit")
            continue
        if c.due < today:
            row.uncovered += 1
            continue  # überfällig: gesondert gezählt, kein Planungsvorschlag
        if c.provider_id is None:
            row.uncovered += 1
            gap(c, "ohne_dienst")
            continue
        options = [i for i in items if _covers(i, c, today, paths)]
        chosen = next(
            (i for i in options if has_room(i)),
            None,
        )
        if chosen is None:
            row.uncovered += 1
            gap(c, "kapazitaet" if options else "nicht_geplant")
            continue
        row.covered += 1
        load[chosen.id] += 1
        left = remaining.get(chosen.id)
        if chosen.kind != "zeitfenster" and left is not None:
            remaining[chosen.id] = left - 1
    for i in items:
        if i.kind == "zeitfenster":
            continue
        row = months[i.day_from.strftime("%Y-%m")]
        row.items += 1
        if i.capacity is None:
            row.items_without_capacity += 1
        else:
            row.capacity += i.capacity
    for (performed_on,) in db.execute(
        select(Completion.performed_on).where(
            Completion.superseded_at.is_(None), Completion.performed_on >= start, Completion.performed_on <= end
        )
    ).all():
        months[performed_on.strftime("%Y-%m")].performed += 1
    overlaps = []
    day_items = [i for i in items if i.kind != "zeitfenster"]
    for idx, a in enumerate(day_items):
        for b in day_items[idx + 1 :]:
            if a.provider_id != b.provider_id or a.day_from != b.day_from:
                continue
            if a.start_time and b.start_time:
                a_end, b_end = a.end_time or a.start_time, b.end_time or b.start_time
                if not (a.start_time < b_end and b.start_time < a_end):
                    continue
            overlaps.append((a.id, b.id))
    gaps = sorted(gap_map.values(), key=lambda g: (g.earliest_due, g.reason))
    return Analysis(list(months.values()), gaps, overdue, dict(load), overlaps)


def gap_window(plan: AnnualPlan, g: Gap) -> tuple[date, date]:
    """Zeitfenster-Vorschlag für eine Lücke: ab Vormonat (frühestens heute) bis zur frühesten Fälligkeit."""
    today = berlin_today()
    month_start = date(plan.year, int(g.month[5:7]), 1)
    start = max(today, add_months(month_start, -1), date(plan.year, 1, 1))
    return start, max(start, g.earliest_due)
