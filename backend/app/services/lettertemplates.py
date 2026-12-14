"""Textvorlagen mit Versionen und Freigabe sowie PDF-Briefpapier (Pflichtenheft §8.1, §8.2).

* Freigegebene Fassungen sind unveränderlich; Änderungen entstehen als neue Entwurfsfassung.
* Bei Angebotsvorsorge bestätigt die freigebende Person ausdrücklich die Inhalte nach AMR 5.1. Eine
  bloße Textprüfung ersetzt die fachliche Freigabe nicht (§8.2).
* Briefpapier wird am Inhalt geprüft und vor dem Speichern auf Viren geprüft (TA-X02).
"""

import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, bad_request, conflict, not_found
from app.core.time import utcnow
from app.models import Letter, Letterhead, LetterTemplate, LetterTemplateVersion, Location, Measure
from app.models.letters import LETTER_KINDS
from app.services import audit, clamav, lettertext, pdfletter, qrcodes, richtext
from app.services.audit import Actor

#: Pflichtinhalte einer Angebotsvorsorge nach AMR 5.1 (§8.2) – werden bei der Freigabe bestätigt
AMR51_ITEMS: dict[str, str] = {
    "angebotsgrund": "Gesetzlicher Angebotsgrund (§ 5 ArbMedVV)",
    "gefaehrdung": "Gefährdung bzw. Anlass",
    "nachteilsfreiheit": "Hinweis, dass aus der Entscheidung keine Nachteile entstehen",
    "kostenfreiheit": "Kostenfreiheit für die beschäftigte Person",
    "arbeitszeit": "Durchführung in der Regel während der Arbeitszeit",
    "bescheinigung": "Hinweis auf die Vorsorgebescheinigung ohne Befunde",
    "terminweg": "Weg zur Terminvereinbarung bzw. fester Termin",
}


def get_template(db: Session, template_id: uuid.UUID) -> LetterTemplate:
    tpl = db.get(LetterTemplate, template_id)
    if tpl is None:
        raise not_found()
    return tpl


def versions(db: Session, template_id: uuid.UUID) -> list[LetterTemplateVersion]:
    return list(
        db.execute(
            select(LetterTemplateVersion)
            .where(LetterTemplateVersion.template_id == template_id)
            .order_by(LetterTemplateVersion.number.desc())
        ).scalars()
    )


def draft_of(db: Session, template_id: uuid.UUID) -> LetterTemplateVersion | None:
    return db.execute(
        select(LetterTemplateVersion).where(
            LetterTemplateVersion.template_id == template_id, LetterTemplateVersion.status == "entwurf"
        )
    ).scalar_one_or_none()


def _check_content(pdf_body: str, subject: str, body: str) -> None:
    problems = (
        lettertext.check(pdf_body, "PDF-Inhalt")
        + lettertext.check(subject, "E-Mail-Betreff")
        + lettertext.check(body, "E-Mail-Text")
    )
    if "massnahmen.liste" in lettertext.used_variables(subject):
        problems.append("E-Mail-Betreff: {{massnahmen.liste}} ist im Betreff nicht möglich")
    for label, text_ in (("E-Mail-Betreff", subject), ("E-Mail-Text", body)):
        if lettertext.QR_VARIABLE in lettertext.used_variables(text_):
            problems.append(f"{label}: {{{{einladung.qr_code}}}} ist nur im PDF-Inhalt möglich")
    if problems:
        raise bad_request("Die Vorlage enthält Fehler: " + "; ".join(problems), {"content": " | ".join(problems)})


def create_template(
    db: Session,
    actor: Actor,
    *,
    kind: str,
    name: str,
    measure_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
) -> LetterTemplate:
    if kind not in LETTER_KINDS:
        raise bad_request("Unbekannte Vorlagenart.", {"kind": "ungültig"})
    if measure_id and db.get(Measure, measure_id) is None:
        raise bad_request("Die Maßnahme gibt es nicht.", {"measure_id": "ungültig"})
    if location_id and db.get(Location, location_id) is None:
        raise bad_request("Den Standort gibt es nicht.", {"location_id": "ungültig"})
    clash = db.execute(
        select(LetterTemplate.id).where(
            LetterTemplate.kind == kind,
            LetterTemplate.measure_id.is_(None) if measure_id is None else LetterTemplate.measure_id == measure_id,
            LetterTemplate.location_id.is_(None) if location_id is None else LetterTemplate.location_id == location_id,
        )
    ).first()
    if clash:
        raise conflict("Für diese Art und Zuordnung gibt es bereits eine Vorlage.", code="template_exists")
    tpl = LetterTemplate(
        id=uuid.uuid4(), kind=kind, name=name.strip()[:200], measure_id=measure_id, location_id=location_id
    )
    db.add(tpl)
    db.flush()
    # Inhalt der Standardvorlage derselben Art als Ausgangspunkt
    base = db.execute(
        select(LetterTemplate).where(
            LetterTemplate.kind == kind,
            LetterTemplate.measure_id.is_(None),
            LetterTemplate.location_id.is_(None),
            LetterTemplate.id != tpl.id,
        )
    ).scalar_one_or_none()
    base_versions = versions(db, base.id) if base else []
    source = base_versions[0] if base_versions else None
    db.add(
        LetterTemplateVersion(
            id=uuid.uuid4(),
            template_id=tpl.id,
            number=1,
            status="entwurf",
            pdf_body=source.pdf_body if source else "",
            email_subject=source.email_subject if source else "",
            email_body=source.email_body if source else "",
            created_by=actor.user_id,
        )
    )
    db.flush()
    audit.record(db, "lettertemplate.created", actor, object_type="letter_template", object_id=tpl.id)
    return tpl


def new_draft(db: Session, actor: Actor, tpl: LetterTemplate) -> LetterTemplateVersion:
    """Neue Entwurfsfassung als Kopie der neuesten Fassung."""
    if draft_of(db, tpl.id):
        raise conflict("Es gibt bereits eine Entwurfsfassung.", code="draft_exists")
    latest = versions(db, tpl.id)[0]
    v = LetterTemplateVersion(
        id=uuid.uuid4(),
        template_id=tpl.id,
        number=latest.number + 1,
        status="entwurf",
        pdf_body=latest.pdf_body,
        email_subject=latest.email_subject,
        email_body=latest.email_body,
        created_by=actor.user_id,
    )
    db.add(v)
    db.flush()
    audit.record(
        db, "lettertemplate.draft", actor, object_type="letter_template", object_id=tpl.id, details={"number": v.number}
    )
    return v


def save_draft(db: Session, actor: Actor, v: LetterTemplateVersion, *, pdf_body: str, subject: str, body: str) -> None:
    if v.status != "entwurf":
        raise conflict("Freigegebene Fassungen sind unveränderlich. Bitte eine neue Fassung anlegen.", code="released")
    clean = richtext.sanitize(pdf_body)
    _check_content(clean, subject, body)
    v.pdf_body, v.email_subject, v.email_body = clean, subject.strip()[:300], body
    db.flush()
    audit.record(
        db,
        "lettertemplate.saved",
        actor,
        object_type="letter_template",
        object_id=v.template_id,
        details={"number": v.number},
    )


def release(db: Session, actor: Actor, v: LetterTemplateVersion, checklist: dict[str, bool]) -> None:
    """Fachliche Freigabe. Die bisher freigegebene Fassung wird ersetzt, bleibt aber für alte Schreiben erhalten."""
    if v.status != "entwurf":
        raise conflict("Diese Fassung ist bereits freigegeben.", code="released")
    tpl = db.get(LetterTemplate, v.template_id)
    assert tpl is not None
    _check_content(v.pdf_body, v.email_subject, v.email_body)
    if not richtext.text_content(v.pdf_body) or not v.email_subject.strip() or not v.email_body.strip():
        raise bad_request("PDF-Inhalt, E-Mail-Betreff und E-Mail-Text müssen ausgefüllt sein.", {"content": "leer"})
    confirmed: dict[str, bool] = {}
    if tpl.kind == "angebot":
        missing = [label for key, label in AMR51_ITEMS.items() if not checklist.get(key)]
        if missing:
            raise bad_request(
                "Bitte bestätigen Sie, dass die Vorlage die Inhalte nach AMR 5.1 enthält: " + "; ".join(missing),
                {"checklist": "unvollständig"},
                code="amr51_unconfirmed",
            )
        confirmed = {k: True for k in AMR51_ITEMS}
    old = db.execute(
        select(LetterTemplateVersion).where(
            LetterTemplateVersion.template_id == v.template_id, LetterTemplateVersion.status == "freigegeben"
        )
    ).scalar_one_or_none()
    if old is not None:
        old.status = "ersetzt"
        db.flush()
    v.status, v.released_at, v.released_by, v.release_checklist = "freigegeben", utcnow(), actor.user_id, confirmed
    db.flush()
    audit.record(
        db,
        "lettertemplate.released",
        actor,
        object_type="letter_template",
        object_id=tpl.id,
        details={"number": v.number, "amr51": bool(confirmed)},
    )


def set_active(db: Session, actor: Actor, tpl: LetterTemplate, active: bool) -> None:
    tpl.active = active
    db.flush()
    audit.record(
        db, "lettertemplate.active", actor, object_type="letter_template", object_id=tpl.id, details={"active": active}
    )


def delete_template(db: Session, actor: Actor, tpl: LetterTemplate) -> None:
    used = db.execute(
        select(func.count())
        .select_from(Letter)
        .join(LetterTemplateVersion, LetterTemplateVersion.id == Letter.template_version_id)
        .where(LetterTemplateVersion.template_id == tpl.id)
    ).scalar_one()
    if used:
        raise conflict(
            "Die Vorlage wurde bereits für Schreiben verwendet und bleibt erhalten. Sie können sie deaktivieren.",
            code="template_used",
        )
    audit.record(db, "lettertemplate.deleted", actor, object_type="letter_template", object_id=tpl.id)
    db.delete(tpl)
    db.flush()


# --- Briefpapier -------------------------------------------------------------------------------------------


def upload_letterhead(db: Session, actor: Actor, *, name: str, data: bytes) -> Letterhead:
    if len(data) > pdfletter.MAX_LETTERHEAD_BYTES:
        raise bad_request("Das Briefpapier darf höchstens 5 MB groß sein.", {"file": "zu groß"}, code="invalid_file")
    # Erst Virenprüfung, dann Formatprüfung: verdächtige Dateien werden gar nicht erst geparst
    try:
        scan = clamav.scan_bytes(data)
    except clamav.ScannerUnavailable:
        raise AppError(
            503,
            "scanner_unavailable",
            "Die Virenprüfung ist gerade nicht erreichbar. Bitte versuchen Sie es später erneut.",
        ) from None
    if not scan.clean:
        audit.record(db, "letterhead.rejected", actor, object_type="letterhead", details={"signature": scan.signature})
        db.commit()
        raise bad_request(
            "In der Datei wurde Schadsoftware gefunden. Sie wurde nicht gespeichert.",
            {"file": "Befund"},
            code="infected",
        )
    try:
        info = pdfletter.inspect_letterhead(data)
    except pdfletter.LetterheadError as exc:
        raise bad_request(str(exc), {"file": str(exc)}, code="invalid_file") from None
    lh = Letterhead(
        id=uuid.uuid4(),
        name=name.strip()[:200] or "Briefpapier",
        data=data,
        sha256=info.sha256,
        size=info.size,
        page_count=info.page_count,
        follow_page="seite2" if info.page_count > 1 else "seite1",
        created_by=actor.user_id,
    )
    db.add(lh)
    db.flush()
    audit.record(
        db, "letterhead.uploaded", actor, object_type="letterhead", object_id=lh.id, details={"sha256": info.sha256}
    )
    return lh


LAYOUT_LIMITS = {
    "address_left": (5, 60),
    "address_top": (20, 80),
    "margin_left": (10, 50),
    "margin_right": (10, 50),
    "first_top": (40, 200),
    "first_bottom": (10, 80),
    "follow_top": (10, 120),
    "follow_bottom": (10, 80),
    "qr_left": (100, 185),
    "qr_top": (10, 250),
    "qr_size": (18, 40),
}


def update_letterhead(
    db: Session,
    actor: Actor,
    lh: Letterhead,
    *,
    name: str,
    valid_from: date | None,
    valid_until: date | None,
    org_unit_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    layout: dict[str, int],
    follow_page: str,
    active: bool,
) -> None:
    """Name, Gültigkeit, Zuordnung und Layout. Die Datei selbst ist unveränderlich; freigegebene Schreiben
    sind eingefroren und ändern sich dadurch nicht (A11)."""
    if valid_from and valid_until and valid_until < valid_from:
        raise bad_request("Das Ende der Gültigkeit liegt vor dem Beginn.", {"valid_until": "vor Beginn"})
    for key, (lo, hi) in LAYOUT_LIMITS.items():
        value = layout.get(key, getattr(lh, key))
        if not lo <= value <= hi:
            raise bad_request(f"Wert außerhalb von {lo}–{hi} mm.", {key: f"{lo}–{hi} mm"})
        setattr(lh, key, value)
    if follow_page not in ("seite2", "seite1", "keine"):
        raise bad_request("Unzulässige Einstellung für Folgeseiten.", {"follow_page": "ungültig"})
    if follow_page == "seite2" and lh.page_count < 2:
        raise bad_request("Das Briefpapier hat keine zweite Seite.", {"follow_page": "keine Seite 2"})
    lh.name, lh.valid_from, lh.valid_until = name.strip()[:200] or lh.name, valid_from, valid_until
    lh.org_unit_id, lh.location_id, lh.follow_page, lh.active = org_unit_id, location_id, follow_page, active
    db.flush()
    audit.record(db, "letterhead.updated", actor, object_type="letterhead", object_id=lh.id)


def sample_pdf(
    db: Session, *, body_html: str, subject: str, letterhead: Letterhead | None, with_qr: bool = True
) -> bytes:
    """Vorschau mit fiktiven Beispieldaten und Wasserzeichen (löst nie etwas aus, §8.1)."""
    from app.services.letters import layout_of, return_line

    data = db.execute(select(Letterhead.data).where(Letterhead.id == letterhead.id)).scalar() if letterhead else None
    content = pdfletter.LetterContent(
        body_html=body_html or "<p>(leer)</p>",
        address_lines=["Frau", "Erika Beispiel", "Musterweg 1", "00000 Beispielstadt"],
        return_line=return_line(db),
        date_line=date.today().strftime("%d.%m.%Y"),
        reference="MUST-ER00",
        subject_line=subject,
        watermark="VORSCHAU",
        # Vorschau-Code: zeigt Lage und Größe, führt nie zu einer Quittierung (§8.1)
        qr_value=qrcodes.PREVIEW_PAYLOAD if with_qr else None,
    )
    return pdfletter.render(content, layout_of(letterhead), data)


#: Fiktive Werte für die Vorlagenvorschau (keine realen Daten, CLAUDE.md Regel 1)
SAMPLE_VALUES: dict[str, lettertext.Value] = {
    "anrede": "Sehr geehrte Frau Beispiel",
    "mitarbeiter.vorname": "Erika",
    "mitarbeiter.nachname": "Beispiel",
    "mitarbeiter.personalnummer": "00000",
    "mitarbeiter.anschrift": "Musterweg 1\n00000 Beispielstadt",
    "bereich.name": "Beispielbereich",
    "standort.name": "Beispielstandort",
    "massnahme.name": "Beispielvorsorge Lärm",
    "massnahme.typ": "Angebotsvorsorge",
    "massnahme.gefaehrdung": "Lärmexposition (Beispiel)",
    "massnahme.rechtsgrundlage": "ArbMedVV Anhang Teil 3 (Beispiel)",
    "massnahmen.liste": ["Beispielvorsorge Lärm", "Beispielvorsorge Bildschirmarbeit"],
    "termin": "15.01.2027, 09:00 Uhr, Beispielpraxis",
    "termin.datum": "15.01.2027",
    "termin.uhrzeit": "09:00 Uhr",
    "termin.ort": "Beispielpraxis, Musterstraße 2",
    "termin.vorher": "08.01.2027, 10:00 Uhr, Beispielpraxis",
    "termin.vereinbarungsweg": "Bitte vereinbaren Sie einen Termin unter 00000 000000 (Beispiel).",
    "betriebsarzt.name": "Beispiel-Arbeitsmedizin",
    "betriebsarzt.kontakt": "00000 000000 · praxis@example.org",
    "rueckmeldung.bis": "08.01.2027",
    "rueckmeldung.kontakt": "Personalabteilung, 00000 000001",
    "absender.name": "Personalabteilung",
    "absender.kontakt": "personal@example.org",
    "datum.heute": date.today().strftime("%d.%m.%Y"),
    "einladung.referenz": "MUST-ER00",
}
