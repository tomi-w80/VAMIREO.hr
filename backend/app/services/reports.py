"""Berichte und Exporte (Pflichtenheft §10).

Jeder Bericht prüft sein Recht und filtert nach dem Geltungsbereich der anfragenden Person. Auswertungen über
Annahme oder Ablehnung freiwilliger Angebote gibt es bewusst nicht (keine Leistungs- oder Verhaltenskontrolle);
Rückmeldungen erscheinen in keinem Bericht. Bereichsberichte sind aggregiert und auf Pflichtvorsorge beschränkt.
"""

import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import ColumnElement, and_, func, or_, select, true
from sqlalchemy.orm import Session

from app.authz.policy import case_condition, employee_condition
from app.authz.principal import Principal
from app.core.errors import bad_request
from app.core.time import berlin_today
from app.models import (
    Appointment,
    AppointmentCase,
    CareCase,
    Completion,
    Employee,
    Location,
    Measure,
    Offer,
    OrgUnit,
    Provider,
)
from app.models.letters import ACTIVE_ASSIGNMENT_STATUSES
from app.services import appointments
from app.services.tabular import Document, Table, Value, text_of


@dataclass
class Params:
    days: int = 90
    org_unit_id: uuid.UUID | None = None
    measure_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    year: int | None = None
    persons: bool = False


@dataclass(frozen=True)
class ReportDef:
    key: str
    title: str
    description: str
    personal: bool
    filters: tuple[str, ...]
    allowed: Callable[[Principal], bool]


def _holds(*perms: str) -> Callable[[Principal], bool]:
    return lambda p: all(p.holds(x) for x in perms)


REPORTS: tuple[ReportDef, ...] = (
    ReportDef(
        "pflicht_offen",
        "Offene und überfällige Pflichtvorsorge",
        "Pflichtvorsorge, die überfällig ist, im gewählten Zeitraum fällig wird oder geklärt werden muss.",
        True,
        ("days", "org_unit_id", "measure_id"),
        _holds("report.read"),
    ),
    ReportDef(
        "angebot_offen",
        "Noch offene Angebotsfälle",
        "Angebotsvorsorge, die überfällig ist, im gewählten Zeitraum anzubieten ist oder geklärt werden muss.",
        True,
        ("days", "org_unit_id", "measure_id"),
        _holds("report.read"),
    ),
    ReportDef(
        "angebot_stand",
        "Fristgerechte Angebotsunterbreitung",
        "Je Maßnahme: Stand der Angebotsvorsorge (fristgerecht, demnächst fällig, überfällig, Klärfall) und Zahl der "
        "im Zeitraum unterbreiteten Angebote. Ohne Rückmeldungen.",
        False,
        ("date_from", "date_to", "org_unit_id"),
        _holds("report.read"),
    ),
    ReportDef(
        "termine",
        "Terminplanung",
        "Termine im Zeitraum mit Kapazität und Belegung. Teilnehmerlisten nur mit dem Recht für personenbezogene "
        "Auswertungen.",
        False,
        ("date_from", "date_to", "persons"),
        _holds("appointment.read"),
    ),
    ReportDef(
        "jahresvorschau",
        "Jahresvorschau",
        "Anzahl der fälligen Vorsorgeanlässe je Monat und Maßnahme, ohne Personenbezug.",
        False,
        ("year",),
        _holds("planning.aggregate"),
    ),
    ReportDef(
        "bereich",
        "Bereichsübersicht Pflichtvorsorge",
        "Je Organisationseinheit: Beschäftigte und Handlungsbedarf bei Pflichtvorsorge, ohne Namen, ohne Angebote "
        "und ohne Rückmeldungen.",
        False,
        ("org_unit_id",),
        _holds("report.area"),
    ),
)
BY_KEY = {r.key: r for r in REPORTS}

LIGHT_STATUS = {"rot": "überfällig", "gelb": "demnächst fällig", "gruen": "fristgerecht", "grau": "Klärfall"}


def available(principal: Principal) -> list[ReportDef]:
    return [r for r in REPORTS if r.allowed(principal)]


def personal_variant(report: ReportDef, params: Params, principal: Principal) -> bool:
    return report.personal or (report.key == "termine" and params.persons and principal.holds("report.read"))


# --------------------------------------------------------------------------- Hilfen


def _unit(db: Session, unit_id: uuid.UUID | None) -> OrgUnit | None:
    if unit_id is None:
        return None
    unit = db.get(OrgUnit, unit_id)
    if unit is None:
        raise bad_request("Unbekannte Organisationseinheit.", {"org_unit_id": "Unbekannt"})
    return unit


def _unit_condition(unit: OrgUnit | None) -> ColumnElement[bool]:
    if unit is None:
        return true()
    return Employee.org_unit_id.in_(select(OrgUnit.id).where(OrgUnit.path.startswith(unit.path, autoescape=True)))


def _status(case: CareCase, today: date) -> str:
    if case.light == "grau":
        return "Klärfall"
    if case.due_date is not None and case.due_date < today:
        return "überfällig"
    return LIGHT_STATUS.get(case.light or "", "offen")


def _filter_lines(db: Session, params: Params, report: ReportDef, today: date) -> list[str]:
    lines = [f"Stand: {text_of(today)}"]
    if "days" in report.filters:
        lines.append(f"Zeitraum: überfällig, Klärfälle und fällig bis {text_of(today + timedelta(days=params.days))}")
    if "date_from" in report.filters:
        lines.append(f"Zeitraum: {text_of(params.date_from)} bis {text_of(params.date_to)}")
    if params.org_unit_id:
        unit = db.get(OrgUnit, params.org_unit_id)
        lines.append(f"Bereich: {unit.name if unit else '–'} (mit Untereinheiten)")
    if params.measure_id:
        m = db.get(Measure, params.measure_id)
        lines.append(f"Maßnahme: {m.title if m else '–'}")
    return lines


def _defaults(report: ReportDef, params: Params, today: date) -> Params:
    if report.key == "angebot_stand":
        params.date_from = params.date_from or date(today.year, 1, 1)
        params.date_to = params.date_to or date(today.year, 12, 31)
    if report.key == "termine":
        params.date_from = params.date_from or today
        params.date_to = params.date_to or today + timedelta(days=params.days)
    if params.date_from and params.date_to and params.date_to < params.date_from:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", {"date_to": "Ende liegt vor dem Beginn"})
    return params


def _case_rows(db: Session, principal: Principal, params: Params, case_type: str, today: date) -> list:
    unit = _unit(db, params.org_unit_id)
    stmt = (
        select(CareCase, Employee, Measure, OrgUnit.name, Location.name)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .outerjoin(OrgUnit, OrgUnit.id == Employee.org_unit_id)
        .outerjoin(Location, Location.id == Employee.location_id)
        .where(
            case_condition(principal, "report.read"),
            _unit_condition(unit),
            CareCase.type == case_type,
            CareCase.status == "aktiv",
            or_(CareCase.light == "grau", CareCase.due_date <= today + timedelta(days=params.days)),
        )
        .order_by(CareCase.due_date.asc().nulls_first(), Employee.last_name, Employee.first_name)
    )
    if params.measure_id:
        stmt = stmt.where(CareCase.measure_id == params.measure_id)
    return list(db.execute(stmt).all())


# --------------------------------------------------------------------------- Berichte


def _pflicht_offen(db: Session, principal: Principal, params: Params, today: date) -> list[Table]:
    rows = _case_rows(db, principal, params, "pflicht", today)
    ids = [r[0].id for r in rows]
    last = (
        dict(
            db.execute(
                select(Completion.case_id, func.max(Completion.performed_on))
                .where(Completion.case_id.in_(ids), Completion.superseded_at.is_(None))
                .group_by(Completion.case_id)
            ).all()
        )
        if ids
        else {}
    )
    latest = appointments.latest_for_cases(db, ids)
    planned = {
        cid: a.day for cid, (ac, a) in latest.items() if ac.status in ("geplant", "verschoben") and a.day >= today
    }
    return [
        Table(
            "Pflichtvorsorge",
            [
                "Personalnummer",
                "Name",
                "Bereich",
                "Standort",
                "Maßnahme",
                "Fällig am",
                "Status",
                "Letzte Teilnahme",
                "Geplanter Termin",
            ],
            [
                [
                    e.personnel_number,
                    e.display_name,
                    u,
                    loc,
                    m.title,
                    c.due_date,
                    _status(c, today),
                    last.get(c.id),
                    planned.get(c.id),
                ]
                for c, e, m, u, loc in rows
            ],
            widths=[1.1, 1.8, 1.5, 1.2, 2.2, 1, 1.1, 1, 1],
        )
    ]


def _angebot_offen(db: Session, principal: Principal, params: Params, today: date) -> list[Table]:
    rows = _case_rows(db, principal, params, "angebot", today)
    ids = [r[0].id for r in rows]
    last = (
        dict(
            db.execute(
                select(Offer.case_id, func.max(Offer.offered_on))
                .where(Offer.case_id.in_(ids), Offer.voided_at.is_(None))
                .group_by(Offer.case_id)
            ).all()
        )
        if ids
        else {}
    )
    return [
        Table(
            "Angebotsvorsorge",
            ["Personalnummer", "Name", "Bereich", "Standort", "Maßnahme", "Fällig am", "Status", "Letztes Angebot"],
            [
                [e.personnel_number, e.display_name, u, loc, m.title, c.due_date, _status(c, today), last.get(c.id)]
                for c, e, m, u, loc in rows
            ],
            widths=[1.1, 1.8, 1.5, 1.2, 2.2, 1, 1.1, 1],
        )
    ]


def _angebot_stand(db: Session, principal: Principal, params: Params, today: date) -> list[Table]:
    unit = _unit(db, params.org_unit_id)
    scope = and_(case_condition(principal, "report.read"), _unit_condition(unit))
    states: dict[str, Counter] = defaultdict(Counter)
    for title, light, due in db.execute(
        select(Measure.title, CareCase.light, CareCase.due_date)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(scope, CareCase.type == "angebot", CareCase.status == "aktiv")
    ).all():
        status = (
            "Klärfall"
            if light == "grau"
            else ("überfällig" if due and due < today else LIGHT_STATUS.get(light or "", "offen"))
        )
        states[title][status] += 1
        states[title]["Fälle"] += 1
    offered = dict(
        db.execute(
            select(Measure.title, func.count(Offer.id))
            .join(CareCase, CareCase.id == Offer.case_id)
            .join(Employee, Employee.id == CareCase.employee_id)
            .join(Measure, Measure.id == CareCase.measure_id)
            .where(
                scope,
                CareCase.type == "angebot",
                Offer.voided_at.is_(None),
                Offer.offered_on >= params.date_from,
                Offer.offered_on <= params.date_to,
            )
            .group_by(Measure.title)
        ).all()
    )
    titles = sorted(set(states) | set(offered))
    cols = ["Fälle", "fristgerecht", "demnächst fällig", "überfällig", "Klärfall"]
    numbers = [[*(states[t][c] for c in cols), int(offered.get(t, 0))] for t in titles]
    rows: list[list[Value]] = [[t, *n] for t, n in zip(titles, numbers, strict=True)]
    if numbers:
        rows.append(["Summe", *(sum(col) for col in zip(*numbers, strict=True))])
    return [
        Table(
            "Angebotsvorsorge je Maßnahme",
            [
                "Maßnahme",
                "Aktive Fälle",
                "fristgerecht",
                "demnächst fällig",
                "überfällig",
                "Klärfall",
                "Angebote im Zeitraum",
            ],
            rows,
            widths=[3, 1, 1, 1.1, 1, 1, 1.3],
        )
    ]


def _termine(db: Session, principal: Principal, params: Params, today: date) -> list[Table]:
    rows = db.execute(
        select(Appointment, Provider.name, Location.name)
        .join(Provider, Provider.id == Appointment.provider_id)
        .outerjoin(Location, Location.id == Appointment.location_id)
        .where(Appointment.day >= params.date_from, Appointment.day <= params.date_to)
        .order_by(Appointment.day, Appointment.start_time.asc().nulls_first())
    ).all()
    ids = [a.id for a, _, _ in rows]
    booked = (
        dict(
            db.execute(
                select(AppointmentCase.appointment_id, func.count(AppointmentCase.id))
                .where(
                    AppointmentCase.appointment_id.in_(ids),
                    AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
                )
                .group_by(AppointmentCase.appointment_id)
            ).all()
        )
        if ids
        else {}
    )

    def when(a: Appointment) -> str:
        if a.start_time and a.end_time:
            return f"{a.start_time:%H:%M}–{a.end_time:%H:%M}"
        return f"{a.start_time:%H:%M}" if a.start_time else ""

    tables = [
        Table(
            "Termine",
            ["Datum", "Zeit", "Dienst", "Ort", "Standort", "Kapazität", "Belegt", "Frei", "Status"],
            [
                [
                    a.day,
                    when(a),
                    prov,
                    a.place,
                    loc,
                    a.capacity,
                    int(booked.get(a.id, 0)),
                    (a.capacity - int(booked.get(a.id, 0))) if a.capacity is not None else None,
                    a.status,
                ]
                for a, prov, loc in rows
            ],
            widths=[1, 1, 2, 2, 1.4, 0.9, 0.8, 0.8, 1],
        )
    ]
    if params.persons and principal.holds("report.read"):
        people = db.execute(
            select(Appointment, AppointmentCase.status, Employee, Measure.title)
            .join(AppointmentCase, AppointmentCase.appointment_id == Appointment.id)
            .join(CareCase, CareCase.id == AppointmentCase.case_id)
            .join(Employee, Employee.id == CareCase.employee_id)
            .join(Measure, Measure.id == CareCase.measure_id)
            .where(
                Appointment.day >= params.date_from,
                Appointment.day <= params.date_to,
                AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
                case_condition(principal, "report.read"),
            )
            .order_by(Appointment.day, Appointment.start_time.asc().nulls_first(), Employee.last_name)
        ).all()
        tables.append(
            Table(
                "Teilnehmende",
                ["Datum", "Zeit", "Ort", "Personalnummer", "Name", "Anlass"],
                [[a.day, when(a), a.place, e.personnel_number, e.display_name, m] for a, _s, e, m in people],
                widths=[1, 1, 2, 1.1, 1.8, 2.5],
            )
        )
    return tables


def _jahresvorschau(db: Session, principal: Principal, params: Params, today: date) -> list[Table]:
    start = date(params.year, 1, 1) if params.year else today.replace(day=1)
    end = date(start.year + 1, start.month, 1)
    month = func.to_char(CareCase.due_date, "YYYY-MM")
    rows = db.execute(
        select(month, Measure.title, func.count(CareCase.id))
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(CareCase.status != "beendet", CareCase.due_date >= start, CareCase.due_date < end)
        .group_by(month, Measure.title)
        .order_by(month, Measure.title)
    ).all()
    overdue = db.execute(
        select(func.count(CareCase.id)).where(CareCase.status != "beendet", CareCase.due_date < today)
    ).scalar_one()
    return [
        Table(
            "Fällige Anlässe je Monat",
            ["Monat", "Maßnahme", "Anzahl"],
            [[f"{m[5:]}.{m[:4]}", t, int(n)] for m, t, n in rows],
            widths=[1, 4, 1],
        ),
        Table("Bereits überfällig", ["Anzahl"], [[int(overdue)]], widths=[1]),
    ]


def _bereich(db: Session, principal: Principal, params: Params, today: date) -> list[Table]:
    unit = _unit(db, params.org_unit_id)
    scope = and_(employee_condition(principal, "report.area"), _unit_condition(unit))
    staff = dict(
        db.execute(
            select(Employee.org_unit_id, func.count(Employee.id))
            .where(scope, Employee.status != "ausgeschieden")
            .group_by(Employee.org_unit_id)
        ).all()
    )
    soon = today + timedelta(days=params.days)
    counts: dict[uuid.UUID | None, Counter] = defaultdict(Counter)
    case_rows = db.execute(
        select(Employee.org_unit_id, CareCase.id, CareCase.light, CareCase.due_date)
        .join(Employee, Employee.id == CareCase.employee_id)
        .where(scope, CareCase.type == "pflicht", CareCase.status == "aktiv")
    ).all()
    latest = appointments.latest_for_cases(db, [r[1] for r in case_rows])
    for unit_id, cid, light, due in case_rows:
        c = counts[unit_id]
        c["faelle"] += 1
        if light == "grau":
            c["klaer"] += 1
        elif due is not None and due < today:
            c["ueber"] += 1
        elif due is not None and due <= soon:
            c["bald"] += 1
        entry = latest.get(cid)
        if entry and entry[0].status in ("geplant", "verschoben") and entry[1].day >= today:
            c["termin"] += 1
    units = {u.id: u for u in db.execute(select(OrgUnit).where(OrgUnit.id.in_(set(staff) | set(counts)))).scalars()}
    keys = sorted(set(staff) | set(counts), key=lambda k: units[k].path if k in units else "~")
    rows: list[list[Value]] = []
    for k in keys:
        c = counts[k]
        rows.append(
            [
                units[k].name if k in units else "ohne Einheit",
                int(staff.get(k, 0)),
                c["faelle"],
                c["ueber"],
                c["bald"],
                c["klaer"],
                c["termin"],
            ]
        )
    return [
        Table(
            "Pflichtvorsorge je Bereich",
            [
                "Bereich",
                "Beschäftigte",
                "Pflichtvorsorge-Anlässe",
                "überfällig",
                f"fällig in {params.days} Tagen",
                "Klärfall",
                "Termin geplant",
            ],
            rows,
            widths=[3, 1, 1.4, 1, 1.2, 1, 1.1],
        )
    ]


_BUILDERS: dict[str, Callable[[Session, Principal, Params, date], list[Table]]] = {
    "pflicht_offen": _pflicht_offen,
    "angebot_offen": _angebot_offen,
    "angebot_stand": _angebot_stand,
    "termine": _termine,
    "jahresvorschau": _jahresvorschau,
    "bereich": _bereich,
}


def build(db: Session, principal: Principal, report: ReportDef, params: Params) -> Document:
    today = berlin_today()
    params = _defaults(report, params, today)
    tables = _BUILDERS[report.key](db, principal, params, today)
    lines = _filter_lines(db, params, report, today)
    if report.key in ("angebot_stand", "bereich", "jahresvorschau") or (report.key == "termine" and not params.persons):
        lines.append("Ohne Personenbezug. Zählwerte ohne Unterdrückung kleiner Zahlen (siehe OE-23).")
    return Document(
        title=report.title,
        lines=lines,
        tables=tables,
        confidential=personal_variant(report, params, principal),
    )


def row_count(doc: Document) -> int:
    return sum(len(t.rows) for t in doc.tables)
