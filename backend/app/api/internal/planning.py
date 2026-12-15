"""Anpassbare Jahresplanung: Planstände, Einträge, Vorschläge, Abstimmung, Freigabe, Historie (§7.1, A24–A26).

Der Plan ist organisatorisch und enthält keine Personen. Die Auswertung zählt nur (Recht
`planning.aggregate`). Vorschläge der Bereichsleitung sind auf den eigenen Bereich begrenzt (`plan.propose`
mit Geltungsbereich); Personen ohne Bearbeitungs- oder Abstimmungsrecht sehen nur ihre eigenen Vorschläge.
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.internal.reports import download
from app.authn.deps import require_any_system, require_object_permission, require_system
from app.authz.principal import Principal
from app.core.errors import conflict, forbidden, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import (
    AnnualPlan,
    Appointment,
    Location,
    Measure,
    OrgUnit,
    PlanChange,
    PlanItem,
    PlanProposal,
    PlanReview,
    Provider,
    User,
)
from app.schemas.planning import (
    AnalysisOut,
    ApprovalOut,
    ChangeOut,
    ChangeResultOut,
    DecideIn,
    DropIn,
    GapOut,
    ItemFields,
    ItemIn,
    ItemOut,
    ItemUpdate,
    MergeIn,
    MonthOut,
    PlanCan,
    PlanIn,
    PlanListItem,
    PlanOut,
    ProposalIn,
    ProposalOut,
    ReviewIn,
    ReviewOut,
    SplitIn,
)
from app.services import audit, plan_export, tabular
from app.services import planning as svc

router = APIRouter(prefix="/plans", tags=["Jahresplanung"])
_read = require_system("plan.read")
_manage = require_system("plan.manage")
_release = require_system("plan.release")
_review = require_any_system("plan.manage", "plan.review_physician", "plan.review_safety")
_propose = require_object_permission(svc.PROPOSE_PERMISSION)
_analysis = require_system("plan.read", "planning.aggregate")
_appointment = require_system("plan.manage", "appointment.manage")
_export = require_system("plan.read", "plan.export")


def _names(db: Session, model: Any, ids: set) -> dict[Any, Any]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {r.id: r for r in db.execute(select(model).where(model.id.in_(ids))).scalars()}


def _user_names(db: Session, ids: set) -> dict[Any, str]:
    return {k: v.display_name for k, v in _names(db, User, ids).items()}


def _measure_label(m: Measure | None) -> str | None:
    return f"{m.code} – {m.title}" if m else None


def _items_out(db: Session, items: list[PlanItem]) -> list[ItemOut]:
    providers = _names(db, Provider, {i.provider_id for i in items})
    locations = _names(db, Location, {i.location_id for i in items})
    units = _names(db, OrgUnit, {i.org_unit_id for i in items})
    measures = _names(db, Measure, {i.measure_id for i in items})
    appts = _names(db, Appointment, {i.appointment_id for i in items})
    out = []
    for i in items:
        loc, unit, appt = locations.get(i.location_id), units.get(i.org_unit_id), appts.get(i.appointment_id)
        out.append(
            ItemOut(
                id=i.id,
                kind=i.kind,
                status=i.status,
                provider_id=i.provider_id,
                provider_name=providers[i.provider_id].name if i.provider_id in providers else "",
                location_id=i.location_id,
                location_name=loc.name if loc else None,
                org_unit_id=i.org_unit_id,
                org_unit_name=unit.name if unit else None,
                measure_id=i.measure_id,
                measure_label=_measure_label(measures.get(i.measure_id)),
                day_from=i.day_from,
                day_to=i.day_to,
                start_time=i.start_time,
                end_time=i.end_time,
                place=i.place,
                capacity=i.capacity,
                note=i.note,
                series_id=i.series_id,
                replaces_item_id=i.replaces_item_id,
                appointment_id=i.appointment_id,
                appointment_status=appt.status if appt else None,
                version=i.version,
            )
        )
    return out


def _review_out(r: PlanReview, names: dict, current: set[uuid.UUID]) -> ReviewOut:
    return ReviewOut(
        id=r.id,
        revision=r.revision,
        party=r.party,
        result=r.result,
        channel=r.channel,
        participant=r.participant,
        method=r.method,
        reviewed_on=r.reviewed_on,
        comment=r.comment,
        recorded_by=names.get(r.user_id),
        created_at=r.created_at,
        current=r.id in current,
    )


def _can(principal: Principal) -> PlanCan:
    return PlanCan(
        manage=principal.has_system("plan.manage"),
        release=principal.has_system("plan.release"),
        propose=principal.holds(svc.PROPOSE_PERMISSION),
        review_physician=principal.has_system("plan.review_physician"),
        review_safety=principal.has_system("plan.review_safety"),
        analysis=principal.has_system("planning.aggregate"),
        appointments=principal.has_system("appointment.manage"),
        export=principal.has_system("plan.export"),
        export_current=principal.has_system("plan.export") and principal.has_system("plan.manage"),
    )


def _blockers(db: Session, plan: AnnualPlan, approvals: dict) -> list[str]:
    if plan.review_started_at is None:
        return ["Die Abstimmung wurde noch nicht begonnen."]
    if plan.released_revision == plan.revision:
        return ["Der aktuelle Stand ist freigegeben."]
    out = []
    for party, r in approvals.items():
        label = svc.PARTY_LABEL[party]
        if r is None:
            out.append(f"Zustimmung {label} zum aktuellen Stand fehlt.")
        elif r.result != "zugestimmt":
            out.append(f"{label} hat eine Rückmeldung gegeben; eine erneute Zustimmung fehlt.")
    return out


def _plan_out(db: Session, principal: Principal, plan: AnnualPlan) -> PlanOut:
    items = list(
        db.execute(
            select(PlanItem).where(PlanItem.plan_id == plan.id).order_by(PlanItem.day_from, PlanItem.created_at)
        ).scalars()
    )
    reviews = list(
        db.execute(
            select(PlanReview).where(PlanReview.plan_id == plan.id).order_by(PlanReview.created_at.desc())
        ).scalars()
    )
    can = _can(principal)
    see_all = can.manage or can.review_physician or can.review_safety
    q = select(PlanProposal).where(PlanProposal.plan_id == plan.id)
    if not see_all:
        q = q.where(PlanProposal.author_id == principal.user.id)
    proposals = list(db.execute(q.order_by(PlanProposal.created_at.desc())).scalars())
    changes = list(
        db.execute(
            select(PlanChange)
            .where(PlanChange.plan_id == plan.id)
            .order_by(PlanChange.created_at.desc(), PlanChange.id.desc())
        ).scalars()
    )
    names = _user_names(
        db,
        {plan.released_by}
        | {r.user_id for r in reviews}
        | {p.author_id for p in proposals}
        | {p.decided_by for p in proposals}
        | {c.actor_id for c in changes},
    )
    units = _names(db, OrgUnit, {p.org_unit_id for p in proposals})
    approvals = svc.approvals(db, plan)
    current = {r.id for r in approvals.values() if r is not None}
    return PlanOut(
        id=plan.id,
        year=plan.year,
        title=plan.title,
        status=plan.status,
        revision=plan.revision,
        substantial_revision=plan.substantial_revision,
        review_started_at=plan.review_started_at,
        released_revision=plan.released_revision,
        released_at=plan.released_at,
        released_by=names.get(plan.released_by),
        approvals=[
            ApprovalOut(party=p, review=_review_out(r, names, current) if r else None) for p, r in approvals.items()
        ],
        release_blockers=_blockers(db, plan, approvals),
        items=_items_out(db, items),
        reviews=[_review_out(r, names, current) for r in reviews],
        proposals=[
            ProposalOut(
                id=p.id,
                revision=p.revision,
                party=p.party,
                kind=p.kind,
                item_id=p.item_id,
                org_unit_id=p.org_unit_id,
                org_unit_name=units[p.org_unit_id].name if p.org_unit_id in units else None,
                proposed=p.proposed,
                comment=p.comment,
                status=p.status,
                author=names.get(p.author_id),
                created_at=p.created_at,
                decided_by=names.get(p.decided_by),
                decided_at=p.decided_at,
                decision_note=p.decision_note,
                own=p.author_id == principal.user.id,
            )
            for p in proposals
        ],
        changes=[
            ChangeOut(
                id=c.id,
                revision=c.revision,
                action=c.action,
                item_id=c.item_id,
                substantial=c.substantial,
                summary=c.summary,
                before=c.before,
                after=c.after,
                reason=c.reason,
                actor=names.get(c.actor_id),
                created_at=c.created_at,
            )
            for c in changes
        ],
        can=can,
        version=plan.version,
    )


def _item_data(body: ItemFields, replaces: uuid.UUID | None = None) -> svc.ItemData:
    return svc.ItemData(
        kind=body.kind,
        provider_id=body.provider_id,
        day_from=body.day_from,
        day_to=body.day_to,
        location_id=body.location_id,
        org_unit_id=body.org_unit_id,
        measure_id=body.measure_id,
        start_time=body.start_time,
        end_time=body.end_time,
        place=body.place,
        capacity=body.capacity,
        note=body.note,
        replaces_item_id=replaces,
    )


def _result(res: svc.ChangeResult) -> ChangeResultOut:
    return ChangeResultOut(items=[i.id for i in res.items], notices=res.notices)


@router.get("", response_model=list[PlanListItem])
def list_plans(principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> list[PlanListItem]:
    counts = dict(
        db.execute(
            select(PlanItem.plan_id, func.count()).where(PlanItem.status == "aktiv").group_by(PlanItem.plan_id)
        ).all()
    )
    plans = db.execute(select(AnnualPlan).order_by(AnnualPlan.year.desc())).scalars()
    return [
        PlanListItem(
            id=p.id,
            year=p.year,
            title=p.title,
            status=p.status,
            revision=p.revision,
            released_revision=p.released_revision,
            released_at=p.released_at,
            items=counts.get(p.id, 0),
        )
        for p in plans
    ]


@router.post("", response_model=PlanOut, status_code=201)
def create_plan(body: PlanIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> PlanOut:
    plan = svc.create_plan(db, principal.actor, body.year, body.title)
    db.commit()
    return _plan_out(db, principal, plan)


@router.get("/{plan_id}/export", response_model=None)
def export_plan(
    plan_id: uuid.UUID,
    format: str = Query("pdf", pattern="^(pdf|csv|xlsx)$"),  # noqa: A002
    stand: str = Query("freigegeben", pattern="^(freigegeben|aktuell)$"),
    principal: Principal = Depends(_export),
    db: Session = Depends(get_db),
) -> Response:
    """Jahresplan exportieren (A28). Ohne Bearbeitungsrecht nur der zuletzt freigegebene Stand."""
    plan = svc.get_plan(db, plan_id)
    if stand == "aktuell" and not principal.has_system("plan.manage"):
        raise forbidden("Der aktuelle Bearbeitungsstand kann nur von der Personalabteilung exportiert werden.")
    doc = plan_export.document(db, principal, plan, stand)
    content = tabular.render(doc, format)
    audit.record(
        db,
        "plan.exported",
        principal.actor,
        object_type="annual_plan",
        object_id=plan.id,
        details={
            "format": format,
            "stand": stand,
            "revision": plan.released_revision if stand == "freigegeben" else plan.revision,
        },
    )
    db.commit()
    return download(content, format, f"Jahresplan-{plan.year}")


@router.get("/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: uuid.UUID, principal: Principal = Depends(_read), db: Session = Depends(get_db)) -> PlanOut:
    return _plan_out(db, principal, svc.get_plan(db, plan_id))


@router.post("/{plan_id}/review/start", response_model=PlanOut)
def start_review(plan_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> PlanOut:
    plan = svc.get_plan(db, plan_id)
    svc.start_review(db, principal.actor, plan)
    db.commit()
    return _plan_out(db, principal, plan)


@router.post("/{plan_id}/reviews", response_model=PlanOut, status_code=201)
def record_review(
    plan_id: uuid.UUID, body: ReviewIn, principal: Principal = Depends(_review), db: Session = Depends(get_db)
) -> PlanOut:
    if not principal.has_system("plan.read"):
        raise forbidden()
    plan = svc.get_plan(db, plan_id)
    svc.record_review(
        db,
        principal,
        plan,
        svc.ReviewData(
            party=body.party,
            result=body.result,
            channel=body.channel,
            reviewed_on=body.reviewed_on,
            participant=body.participant,
            method=body.method,
            comment=body.comment,
        ),
    )
    db.commit()
    return _plan_out(db, principal, plan)


@router.post("/{plan_id}/release", response_model=PlanOut)
def release(plan_id: uuid.UUID, principal: Principal = Depends(_release), db: Session = Depends(get_db)) -> PlanOut:
    plan = svc.get_plan(db, plan_id)
    svc.release(db, principal, plan)
    db.commit()
    return _plan_out(db, principal, plan)


@router.post("/{plan_id}/items", response_model=ChangeResultOut, status_code=201)
def add_item(
    plan_id: uuid.UUID, body: ItemIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    series = svc.SeriesSpec(body.series.interval, body.series.count) if body.series else None
    res = svc.add_items(
        db,
        principal.actor,
        plan,
        _item_data(body, body.replaces_item_id),
        series=series,
        substantial=body.substantial,
        reason=body.reason,
    )
    db.commit()
    return _result(res)


@router.put("/{plan_id}/items/{item_id}", response_model=ChangeResultOut)
def update_item(
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    body: ItemUpdate,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    item = svc.get_item(db, plan, item_id)
    if item.version != body.version:
        raise conflict("Der Eintrag wurde zwischenzeitlich geändert. Bitte neu laden.", code="stale")
    res = svc.update_item(
        db, principal.actor, plan, item, _item_data(body), substantial=body.substantial, reason=body.reason
    )
    db.commit()
    return _result(res)


@router.post("/{plan_id}/items/{item_id}/drop", response_model=ChangeResultOut)
def drop_item(
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    body: DropIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    res = svc.drop_item(
        db, principal.actor, plan, svc.get_item(db, plan, item_id), body.reason, substantial=body.substantial
    )
    db.commit()
    return _result(res)


@router.post("/{plan_id}/items/{item_id}/split", response_model=ChangeResultOut)
def split_item(
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    body: SplitIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    res = svc.split_item(
        db,
        principal.actor,
        plan,
        svc.get_item(db, plan, item_id),
        body.day,
        body.capacity,
        substantial=body.substantial,
        reason=body.reason,
    )
    db.commit()
    return _result(res)


@router.post("/{plan_id}/items/{item_id}/merge", response_model=ChangeResultOut)
def merge_items(
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    body: MergeIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    target = svc.get_item(db, plan, item_id)
    others = [svc.get_item(db, plan, i) for i in dict.fromkeys(body.item_ids)]
    res = svc.merge_items(db, principal.actor, plan, target, others, substantial=body.substantial, reason=body.reason)
    db.commit()
    return _result(res)


@router.post("/{plan_id}/items/{item_id}/appointment", response_model=ChangeResultOut, status_code=201)
def create_appointment(
    plan_id: uuid.UUID,
    item_id: uuid.UUID,
    principal: Principal = Depends(_appointment),
    db: Session = Depends(get_db),
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    item = svc.get_item(db, plan, item_id)
    svc.create_appointment(db, principal.actor, plan, item)
    db.commit()
    return ChangeResultOut(items=[item.id], notices=[])


@router.post("/{plan_id}/proposals", response_model=PlanOut, status_code=201)
def propose(
    plan_id: uuid.UUID, body: ProposalIn, principal: Principal = Depends(_propose), db: Session = Depends(get_db)
) -> PlanOut:
    if not principal.has_system("plan.read"):
        raise forbidden()
    plan = svc.get_plan(db, plan_id)
    svc.propose(
        db,
        principal,
        plan,
        svc.ProposalData(
            party=body.party,
            kind=body.kind,
            comment=body.comment,
            item_id=body.item_id,
            org_unit_id=body.org_unit_id,
            proposed=body.proposed.model_dump(mode="json", exclude_unset=True),
        ),
    )
    db.commit()
    return _plan_out(db, principal, plan)


@router.post("/{plan_id}/proposals/{proposal_id}/decide", response_model=ChangeResultOut)
def decide(
    plan_id: uuid.UUID,
    proposal_id: uuid.UUID,
    body: DecideIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> ChangeResultOut:
    plan = svc.get_plan(db, plan_id)
    p = db.get(PlanProposal, proposal_id)
    if p is None or p.plan_id != plan.id:
        raise not_found()
    res = svc.decide_proposal(
        db, principal.actor, plan, p, accept=body.accept, apply=body.apply, note=body.note, substantial=body.substantial
    )
    db.commit()
    return _result(res)


@router.get("/{plan_id}/analysis", response_model=AnalysisOut)
def analysis(
    plan_id: uuid.UUID, principal: Principal = Depends(_analysis), db: Session = Depends(get_db)
) -> AnalysisOut:
    plan = svc.get_plan(db, plan_id)
    a = svc.analyse(db, plan)
    providers = _names(db, Provider, {g.provider_id for g in a.gaps})
    locations = _names(db, Location, {g.location_id for g in a.gaps})
    measures = _names(db, Measure, {g.measure_id for g in a.gaps})
    gaps = []
    for g in a.gaps:
        window = svc.gap_window(plan, g) if g.reason in ("nicht_geplant", "kapazitaet") else (None, None)
        gaps.append(
            GapOut(
                month=g.month,
                reason=g.reason,
                count=g.count,
                earliest_due=g.earliest_due,
                provider_id=g.provider_id,
                provider_name=providers[g.provider_id].name if g.provider_id in providers else None,
                location_id=g.location_id,
                location_name=locations[g.location_id].name if g.location_id in locations else None,
                measure_id=g.measure_id,
                measure_label=_measure_label(measures.get(g.measure_id)) or "",
                suggested_from=window[0],
                suggested_to=window[1],
            )
        )
    return AnalysisOut(
        year=plan.year,
        today=berlin_today(),
        months=[MonthOut(**m.__dict__) for m in a.months],
        gaps=gaps,
        overdue=a.overdue,
        load={str(k): v for k, v in a.load.items()},
        overlaps=a.overlaps,
    )
