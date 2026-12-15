"""Export des Jahresplans als PDF, CSV oder XLSX (Pflichtenheft §7.1, A28).

- Ohne Bearbeitungsrecht (z. B. Arbeitsschutz, Betriebsarzt) wird immer der **zuletzt freigegebene Stand**
  exportiert. Gibt es noch keinen, ist kein Export möglich.
- Die Personalabteilung kann zusätzlich den aktuellen Bearbeitungsstand exportieren (deutlich gekennzeichnet).
- Inhalt: Planeinträge (organisatorisch) und je Monat Zählwerte zu Fälligkeit, Planung und Durchführung –
  ohne Namen, ohne Rückmeldungen, ohne Vorsorgehistorie einzelner Personen.
"""

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.principal import Principal
from app.core.errors import conflict
from app.models import AnnualPlan, Location, Measure, OrgUnit, PlanReview, Provider
from app.services import planning
from app.services.tabular import Document, Table, Value, text_of

KIND_LABELS = {"praxistag": "Praxistag", "zeitfenster": "Zeitfenster", "ersatztermin": "Ersatztermin"}
STATUS_LABELS = {
    "entwurf": "Entwurf",
    "in_abstimmung": "in Abstimmung",
    "abgestimmt": "abgestimmt",
    "freigegeben": "freigegeben",
    "geaendert": "geändert",
}
RESULT_LABELS = {"zugestimmt": "zugestimmt", "rueckmeldung": "Rückmeldung"}
CHANNEL_LABELS = {"konto": "eigenes Konto", "extern": "durch die Personalabteilung erfasst"}


def _names(db: Session, model, ids: set) -> dict[uuid.UUID, str]:  # noqa: ANN001
    ids = {uuid.UUID(str(i)) for i in ids if i}
    if not ids:
        return {}
    label = (lambda m: f"{m.code} – {m.title}") if model is Measure else (lambda m: m.name)
    return {m.id: label(m) for m in db.execute(select(model).where(model.id.in_(ids))).scalars()}


def _reviews(db: Session, plan: AnnualPlan, revision: int) -> list[PlanReview]:
    rows = db.execute(
        select(PlanReview)
        .where(PlanReview.plan_id == plan.id, PlanReview.revision <= revision)
        .order_by(PlanReview.party, PlanReview.created_at.desc())
    ).scalars()
    latest: dict[str, PlanReview] = {}
    for r in rows:
        latest.setdefault(r.party, r)
    return [latest[p] for p in sorted(latest)]


def _time(value: str | None) -> str:
    return value or ""


def items_for(db: Session, plan: AnnualPlan, stand: str) -> list[dict]:
    if stand == "freigegeben":
        if plan.released_revision is None or plan.released_snapshot is None:
            raise conflict("Für diesen Jahresplan gibt es noch keinen freigegebenen Stand.", code="not_released")
        return list(plan.released_snapshot)
    return [{"id": str(i.id), **planning.snapshot(i)} for i in planning._active_items(db, plan)]


def document(db: Session, principal: Principal, plan: AnnualPlan, stand: str) -> Document:
    items = sorted(items_for(db, plan, stand), key=lambda i: (i["day_from"], i.get("start_time") or ""))
    providers = _names(db, Provider, {i["provider_id"] for i in items})
    locations = _names(db, Location, {i["location_id"] for i in items})
    units = _names(db, OrgUnit, {i["org_unit_id"] for i in items})
    measures = _names(db, Measure, {i["measure_id"] for i in items})

    def name(table: dict[uuid.UUID, str], value: str | None) -> str:
        return table.get(uuid.UUID(value), "") if value else ""

    revision = plan.released_revision if stand == "freigegeben" else plan.revision
    if stand == "freigegeben":
        state = f"Freigegebener Stand {plan.released_revision} vom {text_of(plan.released_at)}"
    else:
        label = STATUS_LABELS.get(plan.status, plan.status)
        state = f"Aktueller Bearbeitungsstand {plan.revision} ({label}) – nicht freigegeben"
        if plan.released_revision == plan.revision:
            state = f"Aktueller Stand {plan.revision}, freigegeben am {text_of(plan.released_at)}"
    lines = [state]
    for r in _reviews(db, plan, revision or 0):
        who = f", {r.participant}" if r.participant else ""
        lines.append(
            f"Abstimmung {planning.PARTY_LABEL.get(r.party, r.party)}: {RESULT_LABELS.get(r.result, r.result)} "
            f"am {text_of(r.reviewed_on)} zu Stand {r.revision} ({CHANNEL_LABELS.get(r.channel, r.channel)}{who})"
        )
    lines.append(
        "Organisatorische Planung ohne Personenbezug: keine Namen, keine Rückmeldungen, keine Vorsorgehistorie."
    )

    rows: list[list[Value]] = []
    for i in items:
        start, end = _time(i.get("start_time")), _time(i.get("end_time"))
        rows.append(
            [
                KIND_LABELS.get(i["kind"], i["kind"]),
                date.fromisoformat(i["day_from"]),
                date.fromisoformat(i["day_to"]) if i.get("day_to") and i["day_to"] != i["day_from"] else None,
                f"{start}–{end}" if start and end else start,
                name(providers, i["provider_id"]),
                name(locations, i["location_id"]),
                i.get("place") or "",
                name(units, i["org_unit_id"]),
                name(measures, i["measure_id"]),
                i.get("capacity"),
                i.get("note") or "",
            ]
        )
    tables = [
        Table(
            "Planeinträge",
            ["Art", "Datum", "bis", "Zeit", "Dienst", "Standort", "Ort", "Bereich", "Maßnahme", "Plätze", "Hinweis"],
            rows,
            widths=[1.1, 1.3, 1.3, 1.5, 1.8, 1.3, 1.5, 1.3, 1.8, 0.8, 1.8],
            empty_text="Der Planstand enthält keine Einträge.",
        )
    ]

    per_month: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for i in items:
        month = i["day_from"][:7]
        per_month[month][0] += 1
        if i.get("capacity") is None:
            per_month[month][2] += 1
        else:
            per_month[month][1] += int(i["capacity"])
    analysis = planning.analyse(db, plan) if principal.holds("planning.aggregate") else None
    due = {m.month: m for m in analysis.months} if analysis else {}
    months = sorted(set(per_month) | {m for m in due if m.startswith(str(plan.year))})
    month_rows: list[list[Value]] = []
    for m in months:
        if not m.startswith(str(plan.year)):
            continue
        n_items, cap, open_cap = per_month.get(m, [0, 0, 0])
        row: list[Value] = [f"{m[5:]}.{m[:4]}", n_items, cap, open_cap]
        if analysis:
            row += [due[m].due if m in due else 0, due[m].performed if m in due else 0]
        month_rows.append(row)
    cols = ["Monat", "Planeinträge", "Plätze", "Einträge ohne Platzangabe"]
    if analysis:
        cols += ["Fällige Anlässe", "Durchgeführt"]
    tables.append(Table("Je Monat (Zählwerte)", cols, month_rows, widths=[1] * len(cols)))
    if analysis:
        lines.append(f"Bereits überfällige Anlässe (Stand heute): {analysis.overdue}")
    return Document(title=f"Jahresplan {plan.year} – {plan.title}", lines=lines, tables=tables, confidential=False)
