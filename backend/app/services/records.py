"""Vorsorgekartei als Auszug, Behördenexport und Prüfeinsicht (Pflichtenheft §9, § 3 Abs. 4 ArbMedVV).

Inhalt der Kartei: ob, wann und aus welchem Anlass Vorsorge stattgefunden hat, ergänzt um organisatorisch
erforderliche Angaben (Folgedatum, Nachweisstatus). Keine Befunde, keine Bescheinigungsdateien.

- **Auszug** für die beschäftigte Person (beim Ausscheiden oder auf Anfrage, Art. 15 DSGVO): Kartei,
  Angebote mit Rückmeldung (eigene Daten der Person) und Stammdaten.
- **Behördenexport** auf Anordnung: Kartei und Angebotsnachweis **ohne** Rückmeldungen; Behörde und
  Aktenzeichen sind Pflicht.
- **Verzicht:** Die Person verzichtet auf den Auszug oder er ist nicht zustellbar – dokumentiert, damit die
  Löschprüfung den Punkt als erledigt sieht.

PDFs werden nicht gespeichert; `record_extracts` hält Art, Zweck, Bearbeiter und Prüfsumme fest.
"""

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import bad_request
from app.core.time import berlin_today, utcnow
from app.models import (
    CareCase,
    Certificate,
    Completion,
    Employee,
    Location,
    Measure,
    Offer,
    OrgUnit,
    RecordExtract,
)
from app.services import audit, tabular
from app.services.deadlines import TYPE_LABELS

SOURCE_LABELS = {
    "betriebsarzt_mobil": "Betriebsarzt (mobil)",
    "betriebsarzt_desktop": "Betriebsarzt",
    "hr_nachweis": "Personalabteilung (Nachweis)",
}
EVIDENCE_LABELS = {"vorsorgebescheinigung": "Vorsorgebescheinigung", "sonstiger_nachweis": "sonstiger Nachweis"}
CERT_LABELS = {"ausstehend": "ausstehend", "vorhanden": "liegt vor", "geprueft": "geprüft"}
CHANNEL_LABELS = {"email": "E-Mail", "papier": "Papier", "persoenlich": "persönlich", "sonstig": "sonstiger Weg"}
RESPONSE_LABELS = {"offen": "offen", "angenommen": "angenommen", "abgelehnt": "abgelehnt"}
STATUS_LABELS = {"aktiv": "aktiv", "nachgehend": "nachgehende Vorsorge", "beendet": "beendet"}
ORIGIN_LABELS = {"profil": "Tätigkeitsprofil", "individuell": "individueller Anlass"}


@dataclass
class CaseEntry:
    id: uuid.UUID
    measure: str
    type: str
    origin: str
    status: str
    due_date: date | None
    ended_at: datetime | None
    end_reason: str | None
    subsequent: bool


@dataclass
class CompletionEntry:
    case_id: uuid.UUID
    measure: str
    performed_on: date
    source: str
    evidence: str | None
    next_date: date | None
    certificate_status: str
    certificate_file: bool
    corrected: bool


@dataclass
class OfferEntry:
    case_id: uuid.UUID
    measure: str
    offered_on: date
    channel: str
    response: str
    response_on: date | None


@dataclass
class Kartei:
    employee_id: uuid.UUID
    name: str
    personnel_number: str
    org_unit: str | None
    location: str | None
    employment_start: date | None
    employment_end: date | None
    cases: list[CaseEntry] = field(default_factory=list)
    completions: list[CompletionEntry] = field(default_factory=list)
    offers: list[OfferEntry] = field(default_factory=list)


def load(db: Session, emp: Employee) -> Kartei:
    unit = db.get(OrgUnit, emp.org_unit_id) if emp.org_unit_id else None
    loc = db.get(Location, emp.location_id) if emp.location_id else None
    k = Kartei(
        employee_id=emp.id,
        name=emp.display_name,
        personnel_number=emp.personnel_number,
        org_unit=unit.name if unit else None,
        location=loc.name if loc else None,
        employment_start=emp.employment_start,
        employment_end=emp.employment_end,
    )
    rows = db.execute(
        select(CareCase, Measure)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(CareCase.employee_id == emp.id)
        .order_by(Measure.title, CareCase.created_at)
    ).all()
    titles: dict[uuid.UUID, str] = {}
    for case, measure in rows:
        titles[case.id] = f"{measure.code} – {measure.title}"
        k.cases.append(
            CaseEntry(
                id=case.id,
                measure=titles[case.id],
                type=case.type,
                origin=case.origin,
                status=case.status,
                due_date=case.due_date if case.status != "beendet" else None,
                ended_at=case.ended_at,
                end_reason=case.end_reason,
                subsequent=measure.subsequent,
            )
        )
    ids = list(titles)
    if not ids:
        return k
    comps = list(
        db.execute(
            select(Completion)
            .where(Completion.case_id.in_(ids), Completion.superseded_at.is_(None))
            .order_by(Completion.performed_on.desc())
        ).scalars()
    )
    with_file = set(
        db.execute(
            select(Certificate.completion_id).where(
                Certificate.completion_id.in_([c.id for c in comps]), Certificate.removed_at.is_(None)
            )
        ).scalars()
    )
    k.completions = [
        CompletionEntry(
            case_id=c.case_id,
            measure=titles[c.case_id],
            performed_on=c.performed_on,
            source=c.source,
            evidence=c.evidence_basis,
            next_date=c.next_date,
            certificate_status=c.certificate_status,
            certificate_file=c.id in with_file,
            corrected=c.corrects_id is not None,
        )
        for c in comps
    ]
    offers = db.execute(
        select(Offer).where(Offer.case_id.in_(ids), Offer.voided_at.is_(None)).order_by(Offer.offered_on.desc())
    ).scalars()
    k.offers = [
        OfferEntry(
            case_id=o.case_id,
            measure=titles[o.case_id],
            offered_on=o.offered_on,
            channel=o.channel,
            response=o.response,
            response_on=o.response_on,
        )
        for o in offers
    ]
    return k


def document(k: Kartei, kind: str, *, authority: str | None = None, reference: str | None = None) -> tabular.Document:
    """Aufbau des Auszugs. `kind`: auszug (für die Person) oder behoerde (ohne Rückmeldungen)."""
    today = berlin_today()
    period = " bis ".join(
        p for p in (tabular.text_of(k.employment_start) or "unbekannt", tabular.text_of(k.employment_end)) if p
    )
    title = "Auszug aus der Vorsorgekartei" if kind == "auszug" else "Vorsorgekartei – Export auf behördliche Anordnung"
    lines = [
        f"Beschäftigte Person: {k.name}, Personalnummer {k.personnel_number}",
        f"Bereich: {k.org_unit or '–'} · Standort: {k.location or '–'} · Beschäftigung: {period}",
        f"Stand: {tabular.text_of(today)}",
    ]
    if kind == "behoerde":
        lines.append(f"Anordnung: {authority} · Aktenzeichen {reference}")
    lines.append(
        "Inhalt nach § 3 Abs. 4 ArbMedVV: ob, wann und aus welchem Anlass Vorsorge stattgefunden hat. "
        "Die Vorsorgekartei enthält keine Diagnosen oder Befunde."
    )
    doc = tabular.Document(title=title, lines=lines)
    doc.tables.append(
        tabular.Table(
            "Vorsorgeanlässe",
            ["Maßnahme", "Art", "Herkunft", "Status", "Nächste Fälligkeit", "Beendet am", "Grund des Endes"],
            [
                [
                    c.measure,
                    TYPE_LABELS.get(c.type, c.type),
                    ORIGIN_LABELS.get(c.origin, c.origin),
                    STATUS_LABELS.get(c.status, c.status),
                    c.due_date,
                    c.ended_at.date() if c.ended_at else None,
                    c.end_reason,
                ]
                for c in k.cases
            ],
            widths=[3, 1.6, 1.4, 1.4, 1.2, 1.1, 2],
            empty_text="Keine Vorsorgeanlässe erfasst.",
        )
    )
    doc.tables.append(
        tabular.Table(
            "Durchgeführte Vorsorge",
            ["Datum", "Maßnahme", "Quittiert durch", "Nachweis", "Folgetermin laut Bescheinigung", "Bescheinigung"],
            [
                [
                    c.performed_on,
                    c.measure,
                    SOURCE_LABELS.get(c.source, c.source) + (" (berichtigt)" if c.corrected else ""),
                    EVIDENCE_LABELS.get(c.evidence or "", "ärztliche Bestätigung")
                    if c.source == "hr_nachweis"
                    else "ärztliche Bestätigung",
                    c.next_date,
                    CERT_LABELS.get(c.certificate_status, c.certificate_status),
                ]
                for c in k.completions
            ],
            widths=[1, 3, 1.8, 1.6, 1.4, 1.1],
            empty_text="Keine durchgeführte Vorsorge erfasst.",
        )
    )
    if kind == "auszug":
        offer_cols = ["Datum", "Maßnahme", "Weg", "Rückmeldung", "Rückmeldung am"]
        offer_rows: list[list[tabular.Value]] = [
            [
                o.offered_on,
                o.measure,
                CHANNEL_LABELS.get(o.channel, o.channel),
                RESPONSE_LABELS[o.response],
                o.response_on,
            ]
            for o in k.offers
        ]
        widths = [1, 3, 1.2, 1.2, 1.2]
    else:
        offer_cols = ["Datum", "Maßnahme", "Weg"]
        offer_rows = [[o.offered_on, o.measure, CHANNEL_LABELS.get(o.channel, o.channel)] for o in k.offers]
        widths = [1, 3, 1.2]
    doc.tables.append(
        tabular.Table(
            "Angebote und Einladungen",
            offer_cols,
            offer_rows,
            widths=widths,
            empty_text="Keine Angebote oder Einladungen erfasst.",
        )
    )
    return doc


def _clean(value: str | None, limit: int) -> str | None:
    v = (value or "").strip()
    return v[:limit] or None


def create(
    db: Session,
    actor: audit.Actor,
    emp: Employee,
    kind: str,
    *,
    authority: str | None = None,
    reference: str | None = None,
    note: str | None = None,
) -> tuple[RecordExtract, bytes | None]:
    """Erstellt Auszug oder Behördenexport (liefert das PDF) bzw. dokumentiert den Verzicht (kein PDF)."""
    authority, reference, note = _clean(authority, 200), _clean(reference, 100), _clean(note, 300)
    errors: dict[str, str] = {}
    if kind == "behoerde":
        if not authority:
            errors["authority"] = "Bitte die anordnende Behörde angeben."
        if not reference:
            errors["reference"] = "Bitte das Aktenzeichen der Anordnung angeben."
    if kind == "verzicht" and not note:
        errors["note"] = "Bitte kurz angeben, warum kein Auszug übergeben wird (z. B. verzichtet, nicht zustellbar)."
    if errors:
        raise bad_request("Bitte prüfen Sie die markierten Eingaben.", errors)
    pdf: bytes | None = None
    digest: str | None = None
    if kind != "verzicht":
        pdf = tabular.to_pdf(document(load(db, emp), kind, authority=authority, reference=reference), portrait=True)
        digest = hashlib.sha256(pdf).hexdigest()
    row = RecordExtract(
        id=uuid.uuid4(),
        employee_id=emp.id,
        kind=kind,
        authority=authority,
        reference=reference,
        note=note,
        sha256=digest,
        created_by=actor.user_id,
        created_at=utcnow(),
    )
    db.add(row)
    db.flush()
    audit.record(
        db,
        f"record.{kind}",
        actor,
        object_type="employee",
        object_id=emp.id,
        details={"extract_id": str(row.id), "sha256": digest},
    )
    return row, pdf


def extracts(db: Session, employee_id: uuid.UUID) -> list[RecordExtract]:
    return list(
        db.execute(
            select(RecordExtract)
            .where(RecordExtract.employee_id == employee_id)
            .order_by(RecordExtract.created_at.desc())
        ).scalars()
    )
