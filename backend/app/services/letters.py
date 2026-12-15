"""Schreiben: Entwurf, Vorschau, Freigabe, Versand, Übergabe, Rückläufer (Pflichtenheft §7, §8.3).

Ablauf: Vorschlagsliste → Auswahl durch die Personalabteilung → Entwurf je Person und Art (mehrere
Anlässe gebündelt) → personalisierte Vorschau → Freigabe (PDF, Betreff und Text werden eingefroren)
→ E-Mail-Versand über die Outbox oder dokumentierte Übergabe → Angebotsnachweis je Anlass.

* Kein unbeaufsichtigter Versand: Jeder Versand braucht eine ausdrückliche Aktion (§8.3).
* Fehlende Pflichtvariablen oder eine ungeklärte Adresse blockieren die Freigabe (A08).
* Versandfehler und Rückläufer bleiben als Klärfall sichtbar; erneuter Versand nur ausdrücklich,
  mit neuem Versandauftrag, nie doppelt durch Wiederholung derselben Aktion (A09).
* Ein Schreiben ist nie eine Teilnahme (A04) und ändert keinen Durchführungsstatus.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.core.time import berlin_today, utcnow
from app.models import (
    Appointment,
    AppointmentCase,
    CareCase,
    Completion,
    EmailMessage,
    Employee,
    Letter,
    LetterCase,
    Letterhead,
    LetterTemplate,
    LetterTemplateVersion,
    Location,
    Measure,
    Offer,
    OrgUnit,
    Provider,
)
from app.models.letters import ACTIVE_ASSIGNMENT_STATUSES
from app.services import appointments as appt
from app.services import audit, lettertext, notifications, outbox, pdfletter, qrcodes
from app.services import cases as case_svc
from app.services.audit import Actor
from app.services.settings import get_letter_settings, get_system_settings
from app.services.templates import Rendered

TYPE_LABELS = {
    "pflicht": "Pflichtvorsorge",
    "angebot": "Angebotsvorsorge",
    "wunsch": "Wunschvorsorge",
    "freiwillig": "Freiwilliges Gesundheitsangebot",
}
KIND_LABELS = {
    "angebot": "Angebotsvorsorge",
    "pflicht": "Pflichtvorsorge",
    "freiwillig": "Freiwilliges Angebot",
    "wunsch": "Wunschvorsorge",
    "erinnerung": "Erinnerung",
    "terminaenderung": "Terminänderung",
    "absage": "Absage",
}
#: Arten, deren Übermittlung ein Angebot bzw. eine Veranlassung dokumentiert (§7)
OFFER_KINDS = frozenset({"angebot", "pflicht", "freiwillig", "wunsch"})
OPEN_STATUSES = ("entwurf", "freigegeben", "versandfehler")
DELIVERED_STATUSES = ("versandt", "anders_uebermittelt")
_REF_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # ohne leicht verwechselbare Zeichen


def new_reference(db: Session) -> str:
    """Nicht sprechende Referenz, z. B. „K7QF-2MXA“ – enthält keine personenbezogenen Daten (§7.2)."""
    while True:
        raw = "".join(secrets.choice(_REF_ALPHABET) for _ in range(8))
        ref = f"{raw[:4]}-{raw[4:]}"
        if db.execute(select(Letter.id).where(Letter.reference == ref)).first() is None:
            return ref


def fmt(d: date | None) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


# --- Auswahl von Vorlage und Briefpapier ---------------------------------------------------------------


def released_version(db: Session, template_id: uuid.UUID) -> LetterTemplateVersion | None:
    return db.execute(
        select(LetterTemplateVersion).where(
            LetterTemplateVersion.template_id == template_id, LetterTemplateVersion.status == "freigegeben"
        )
    ).scalar_one_or_none()


def choose_template(
    db: Session, kind: str, measure_ids: set[uuid.UUID], location_id: uuid.UUID | None
) -> LetterTemplateVersion | None:
    """Spezifischste freigegebene Vorlage: Maßnahme und Standort > Maßnahme > Standort > Standard (§8.2)."""
    single_measure = next(iter(measure_ids)) if len(measure_ids) == 1 else None
    best: tuple[int, LetterTemplateVersion] | None = None
    for tpl in db.execute(select(LetterTemplate).where(LetterTemplate.kind == kind, LetterTemplate.active)).scalars():
        if tpl.measure_id is not None and tpl.measure_id != single_measure:
            continue
        if tpl.location_id is not None and tpl.location_id != location_id:
            continue
        version = released_version(db, tpl.id)
        if version is None:
            continue
        score = (2 if tpl.measure_id else 0) + (1 if tpl.location_id else 0)
        if best is None or score > best[0]:
            best = (score, version)
    return best[1] if best else None


def choose_letterhead(db: Session, employee: Employee, today: date | None = None) -> Letterhead | None:
    """Gültiges Briefpapier: Standort > Organisationseinheit (auch übergeordnet) > allgemein (§8.1)."""
    today = today or berlin_today()
    unit = db.get(OrgUnit, employee.org_unit_id) if employee.org_unit_id else None
    best: tuple[int, Letterhead] | None = None
    for lh in db.execute(select(Letterhead).where(Letterhead.active)).scalars():
        if (lh.valid_from and lh.valid_from > today) or (lh.valid_until and lh.valid_until < today):
            continue
        score = 0
        if lh.location_id is not None:
            if lh.location_id != employee.location_id:
                continue
            score += 4
        if lh.org_unit_id is not None:
            lh_unit = db.get(OrgUnit, lh.org_unit_id)
            if not (unit and lh_unit and unit.path.startswith(lh_unit.path)):
                continue
            score += 2 + lh_unit.path.count("/")  # tiefere Einheit ist spezifischer
        if best is None or score > best[0] or (score == best[0] and lh.created_at > best[1].created_at):
            best = (score, lh)
    return best[1] if best else None


def layout_of(lh: Letterhead | None) -> pdfletter.Layout:
    if lh is None:
        return pdfletter.Layout()
    return pdfletter.Layout(
        address_left=lh.address_left,
        address_top=lh.address_top,
        margin_left=lh.margin_left,
        margin_right=lh.margin_right,
        first_top=lh.first_top,
        first_bottom=lh.first_bottom,
        follow_top=lh.follow_top,
        follow_bottom=lh.follow_bottom,
        follow_page=lh.follow_page,
        qr_left=lh.qr_left,
        qr_top=lh.qr_top,
        qr_size=lh.qr_size,
    )


# --- Variablen ------------------------------------------------------------------------------------------


def salutation(emp: Employee) -> str:
    s = (emp.salutation or "").strip().lower()
    if s == "frau":
        return f"Sehr geehrte Frau {emp.last_name}"
    if s == "herr":
        return f"Sehr geehrter Herr {emp.last_name}"
    return f"Guten Tag {emp.first_name} {emp.last_name}"


def address_lines(emp: Employee) -> list[str]:
    lines = []
    if (emp.salutation or "").strip().lower() in ("frau", "herr"):
        lines.append(emp.salutation.strip().capitalize())  # type: ignore[union-attr]
    lines.append(emp.display_name)
    if emp.street:
        lines.append(emp.street)
    if emp.postal_code or emp.city:
        lines.append(f"{emp.postal_code or ''} {emp.city or ''}".strip())
    return lines


def has_postal_address(emp: Employee) -> bool:
    return bool(emp.street and emp.postal_code and emp.city)


def _join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " und " + items[-1]


def _provider_contact(p: Provider | None) -> str:
    if p is None:
        return ""
    return " · ".join(x for x in (p.contact_person, p.phone, p.email) if x)


@dataclass
class Context:
    letter: Letter
    employee: Employee
    cases: list[CareCase]
    measures: list[Measure]
    appointment: Appointment | None
    provider: Provider | None
    version: LetterTemplateVersion | None
    letterhead: Letterhead | None
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_context(db: Session, letter: Letter) -> Context:
    emp = db.get(Employee, letter.employee_id)
    assert emp is not None
    case_ids = [lc.case_id for lc in letter.cases]
    cases = list(db.execute(select(CareCase).where(CareCase.id.in_(case_ids))).scalars()) if case_ids else []
    measures = [db.get(Measure, c.measure_id) for c in cases]
    appointment = db.get(Appointment, letter.appointment_id) if letter.appointment_id else None
    provider_id = (
        appointment.provider_id if appointment else next((c.provider_id for c in cases if c.provider_id), None)
    )
    if provider_id is None:
        provider_id = next((m.provider_id for m in measures if m and m.provider_id), None)
    provider = db.get(Provider, provider_id) if provider_id else None
    if letter.status == "entwurf":
        version = choose_template(db, letter.kind, {c.measure_id for c in cases}, emp.location_id)
    else:
        version = db.get(LetterTemplateVersion, letter.template_version_id) if letter.template_version_id else None
    letterhead = db.get(Letterhead, letter.letterhead_id) if letter.letterhead_id else None
    return Context(letter, emp, cases, [m for m in measures if m], appointment, provider, version, letterhead)


def values_for(db: Session, ctx: Context, today: date | None = None) -> dict[str, lettertext.Value]:
    today = today or berlin_today()
    emp, a = ctx.employee, ctx.appointment
    unit = db.get(OrgUnit, emp.org_unit_id) if emp.org_unit_id else None
    loc = db.get(Location, emp.location_id) if emp.location_id else None
    ls = get_letter_settings(db)
    titles = [m.title for m in ctx.measures]
    active_appointment = a if a and a.status != "abgesagt" and ctx.letter.kind != "absage" else None
    return {
        "anrede": salutation(emp),
        "mitarbeiter.vorname": emp.first_name,
        "mitarbeiter.nachname": emp.last_name,
        "mitarbeiter.personalnummer": emp.personnel_number,
        "mitarbeiter.anschrift": "\n".join(address_lines(emp)[1:]) if has_postal_address(emp) else None,
        "bereich.name": unit.name if unit else None,
        "standort.name": loc.name if loc else None,
        "massnahme.name": _join(titles),
        "massnahme.typ": _join(sorted({TYPE_LABELS.get(c.type, c.type) for c in ctx.cases})),
        "massnahme.gefaehrdung": _join([m.hazard for m in ctx.measures if m.hazard]),
        "massnahme.rechtsgrundlage": _join(sorted({m.legal_basis for m in ctx.measures if m.legal_basis})),
        "massnahmen.liste": titles,
        "termin": appt.describe(active_appointment) if active_appointment else None,
        "termin.datum": fmt(active_appointment.day) if active_appointment else None,
        "termin.uhrzeit": appt.fmt_time(active_appointment) if active_appointment else None,
        "termin.ort": active_appointment.place if active_appointment else None,
        "termin.vorher": ctx.letter.appointment_before,
        "termin.vereinbarungsweg": ctx.provider.booking_instructions if ctx.provider else None,
        "betriebsarzt.name": ctx.provider.name if ctx.provider else None,
        "betriebsarzt.kontakt": _provider_contact(ctx.provider) or None,
        "rueckmeldung.bis": fmt(ctx.letter.response_by) or None,
        "rueckmeldung.kontakt": ls.response_contact or None,
        "absender.name": ls.sender_name,
        "absender.kontakt": ls.sender_contact or None,
        "datum.heute": fmt(today),
        "einladung.referenz": ctx.letter.reference,
    }


def return_line(db: Session) -> str:
    s = get_system_settings(db)
    city = f"{s.organization_postal_code} {s.organization_city}".strip()
    return " · ".join(x for x in (s.organization_name, s.organization_street, city) if x)


# --- Prüfen und Erzeugen ----------------------------------------------------------------------------------


@dataclass
class Rendering:
    pdf: bytes
    subject: str
    body: str
    problems: list[str]
    warnings: list[str]
    with_qr: bool = False


def _valid_email(value: str | None) -> bool:
    if not value:
        return False
    try:
        validate_email(value, check_deliverability=False, globally_deliverable=False)
    except EmailNotValidError:
        return False
    return True


def render(db: Session, letter: Letter, *, preview: bool, qr_value: str | None = None) -> Rendering:
    """Erzeugt PDF, Betreff und Text. Prüft Pflichtvariablen, Adresse und Fallstatus (A08).

    Enthält die Vorlage `{{einladung.qr_code}}`, kommt in die Vorschau ein Vorschau-Code und bei der
    Freigabe der übergebene echte Code (§7.2, §8.1).
    """
    ctx = load_context(db, letter)
    problems: list[str] = []
    warnings: list[str] = []
    if not ctx.cases:
        problems.append("Das Schreiben enthält keinen Vorsorgeanlass.")
    if any(c.status == "beendet" for c in ctx.cases):
        problems.append("Mindestens ein Vorsorgefall ist inzwischen beendet.")
    if ctx.appointment and ctx.appointment.status == "abgesagt" and letter.kind != "absage":
        problems.append("Der gewählte Termin wurde abgesagt.")
    if letter.channel == "email" and not _valid_email(ctx.employee.email):
        problems.append(
            "Für die Person ist keine gültige E-Mail-Adresse hinterlegt. Bitte Adresse klären oder "
            "das Schreiben auf Papier übergeben."
        )
    if letter.channel == "papier" and not has_postal_address(ctx.employee):
        warnings.append("Keine vollständige Postanschrift – nur für die persönliche Übergabe geeignet.")
    version = ctx.version
    subject = body = html = ""
    with_qr = bool(
        version
        and letter.kind in qrcodes.QR_KINDS
        and lettertext.QR_VARIABLE in lettertext.used_variables(version.pdf_body)
    )
    if version is None:
        problems.append(f"Für „{KIND_LABELS[letter.kind]}“ gibt es keine freigegebene Textvorlage.")
    else:
        values = values_for(db, ctx)
        try:
            out_html = lettertext.render(version.pdf_body, values, "html")
            out_subject = lettertext.render(version.email_subject, values, "text")
            out_body = lettertext.render(version.email_body, values, "text")
        except lettertext.TemplateSyntaxError as exc:
            problems.extend(exc.problems)
        else:
            missing = list(dict.fromkeys(out_html.missing + out_subject.missing + out_body.missing))
            if missing:
                problems.append("Für folgende Variablen fehlen Werte: " + lettertext.labels(missing))
            html, subject, body = out_html.text, out_subject.text.strip(), out_body.text
    letterhead = (
        ctx.letterhead if letter.status != "entwurf" else (ctx.letterhead or choose_letterhead(db, ctx.employee))
    )
    content = pdfletter.LetterContent(
        body_html=html or "<p>(Kein Inhalt – siehe Hinweise)</p>",
        address_lines=address_lines(ctx.employee),
        return_line=return_line(db),
        date_line=fmt(berlin_today()),
        reference=letter.reference,
        subject_line=subject,
        watermark="VORSCHAU" if preview else None,
        qr_value=(qrcodes.PREVIEW_PAYLOAD if preview else qr_value) if with_qr else None,
    )
    data = db.execute(select(Letterhead.data).where(Letterhead.id == letterhead.id)).scalar() if letterhead else None
    pdf = pdfletter.render(content, layout_of(letterhead), data)
    return Rendering(pdf, subject, body, problems, warnings, with_qr)


def filename(letter: Letter) -> str:
    """Datensparsamer Dateiname ohne Namen oder Anlass (§8.3)."""
    return f"Schreiben-{letter.reference}.pdf"


# --- Entwürfe ------------------------------------------------------------------------------------------


def kind_for(case: CareCase) -> str:
    return case.type  # pflicht | angebot | wunsch | freiwillig = gleichnamige Vorlagenart


def open_letter_for_case(db: Session, case_id: uuid.UUID) -> Letter | None:
    return db.execute(
        select(Letter)
        .join(LetterCase, LetterCase.letter_id == Letter.id)
        .where(LetterCase.case_id == case_id, Letter.status.in_(OPEN_STATUSES), Letter.kind.in_(OFFER_KINDS))
    ).scalar_one_or_none()


@dataclass
class DraftResult:
    letters: list[Letter] = field(default_factory=list)
    skipped: list[tuple[uuid.UUID, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def create_drafts(
    db: Session,
    actor: Actor,
    cases: list[CareCase],
    *,
    appointment: Appointment | None,
    channel: str | None,
    response_by: date | None,
    kind: str | None = None,
) -> DraftResult:
    """Legt je Person und Art einen Entwurf an; mehrere Anlässe derselben Person werden gebündelt."""
    result = DraftResult()
    groups: dict[tuple[uuid.UUID, str], list[CareCase]] = {}
    ls = get_letter_settings(db)
    for case in cases:
        if case.status == "beendet":
            result.skipped.append((case.id, "Fall ist beendet"))
            continue
        k = kind or kind_for(case)
        if k in OFFER_KINDS and open_letter_for_case(db, case.id):
            result.skipped.append((case.id, "Für den Fall gibt es bereits ein offenes Schreiben"))
            continue
        if k == "erinnerung":
            current = db.execute(
                select(Offer)
                .where(Offer.case_id == case.id, Offer.voided_at.is_(None))
                .order_by(Offer.offered_on.desc(), Offer.created_at.desc())
                .limit(1)
            ).scalar_one_or_none()
            if current is None:
                result.skipped.append((case.id, "Es gibt noch kein Angebot, an das erinnert werden kann"))
                continue
            if current.response == "abgelehnt" and case.type != "pflicht":
                # §7: keine Erinnerung auf ein abgelehntes aktuelles freiwilliges Angebot
                result.skipped.append((case.id, "Das aktuelle Angebot wurde abgelehnt – keine Erinnerung"))
                continue
        groups.setdefault((case.employee_id, k), []).append(case)
    if appointment is not None:
        assign = appt.assign(db, actor, appointment, [c for group in groups.values() for c in group])
        result.warnings.extend(w.text for w in assign.warnings)
    batch = uuid.uuid4() if len(groups) > 1 else None
    for (employee_id, k), group in groups.items():
        emp = db.get(Employee, employee_id)
        assert emp is not None
        ch = channel or ("email" if _valid_email(emp.email) else "papier")
        letter = Letter(
            id=uuid.uuid4(),
            reference=new_reference(db),
            employee_id=employee_id,
            kind=k,
            channel=ch,
            status="entwurf",
            appointment_id=appointment.id if appointment else None,
            response_by=response_by or (berlin_today() + timedelta(days=ls.response_days)),
            batch_id=batch,
            created_by=actor.user_id,
        )
        letter.cases = [LetterCase(id=uuid.uuid4(), case_id=c.id) for c in group]
        db.add(letter)
        db.flush()
        audit.record(
            db,
            "letter.created",
            actor,
            object_type="letter",
            object_id=letter.id,
            details={"kind": k, "cases": [str(c.id) for c in group], "batch": str(batch or "")},
        )
        result.letters.append(letter)
    return result


def update_draft(
    db: Session,
    actor: Actor,
    letter: Letter,
    *,
    channel: str,
    response_by: date | None,
    letterhead_id: uuid.UUID | None,
) -> None:
    if letter.status != "entwurf":
        raise conflict("Nur Entwürfe können geändert werden.", code="letter_not_draft")
    if letterhead_id is not None:
        lh = db.get(Letterhead, letterhead_id)
        if lh is None or not lh.active:
            raise bad_request("Das Briefpapier ist nicht verfügbar.", {"letterhead_id": "ungültig"})
    letter.channel, letter.response_by, letter.letterhead_id = channel, response_by, letterhead_id
    db.flush()
    audit.record(db, "letter.updated", actor, object_type="letter", object_id=letter.id, details={"channel": channel})


def cancel(db: Session, actor: Actor, letter: Letter, reason: str) -> None:
    """Storniert ein noch nicht übermitteltes Schreiben (Entwurf, freigegeben, Versandfehler)."""
    if letter.status not in OPEN_STATUSES:
        raise conflict("Ein bereits übermitteltes Schreiben kann nicht storniert werden.", code="letter_delivered")
    if len(reason.strip()) < 5:
        raise bad_request("Bitte einen organisatorischen Grund angeben.", {"reason": "Grund fehlt"})
    if letter.email_message_id:
        msg = db.get(EmailMessage, letter.email_message_id)
        if msg and msg.status in ("ausstehend", "wird_gesendet"):
            if msg.status == "wird_gesendet":
                raise conflict("Das Schreiben wird gerade versendet.", code="letter_sending")
            msg.status = "abgebrochen"
    letter.status, letter.cancelled_at, letter.cancel_reason = "storniert", utcnow(), reason.strip()[:300]
    db.flush()
    qrcodes.revoke_for_letter(db, actor, letter, "Schreiben storniert")
    audit.record(db, "letter.cancelled", actor, object_type="letter", object_id=letter.id)


# --- Freigabe und Versand ---------------------------------------------------------------------------------


def release(db: Session, actor: Actor, letter: Letter) -> Rendering:
    """Freigabe durch die Personalabteilung: Inhalt wird eingefroren (A11). Blockiert bei Problemen (A08)."""
    if letter.status != "entwurf":
        raise conflict("Das Schreiben ist bereits freigegeben.", code="letter_not_draft")
    ctx = load_context(db, letter)
    if letter.letterhead_id is None:
        lh = choose_letterhead(db, ctx.employee)
        letter.letterhead_id = lh.id if lh else None
    token = qrcodes.new_token()
    rendering = render(db, letter, preview=False, qr_value=qrcodes.payload(db, token))
    if rendering.problems:
        raise bad_request(
            "Das Schreiben kann nicht freigegeben werden: " + " ".join(rendering.problems),
            {"problems": " | ".join(rendering.problems)},
            code="letter_blocked",
        )
    assert ctx.version is not None
    letter.template_version_id = ctx.version.id
    letter.to_address = ctx.employee.email if letter.channel == "email" else None
    letter.email_subject, letter.email_body = rendering.subject, rendering.body
    letter.pdf_data, letter.pdf_sha256 = rendering.pdf, hashlib.sha256(rendering.pdf).hexdigest()
    letter.status, letter.released_at, letter.released_by = "freigegeben", utcnow(), actor.user_id
    db.flush()
    if rendering.with_qr:
        qrcodes.issue(db, actor, letter, token)
    if letter.supersedes_id:
        # Änderungsmitteilung/Absage ersetzt die frühere Einladung: deren Code ist nicht mehr quittierbar (A29)
        previous = db.get(Letter, letter.supersedes_id)
        if previous is not None:
            qrcodes.revoke_for_letter(db, actor, previous, f"ersetzt durch Schreiben {letter.reference}")
    audit.record(
        db,
        "letter.released",
        actor,
        object_type="letter",
        object_id=letter.id,
        details={"template_version": str(letter.template_version_id), "sha256": letter.pdf_sha256},
    )
    return rendering


def send(db: Session, actor: Actor, letter: Letter, *, retry: bool = False) -> uuid.UUID:
    """Legt den Versandauftrag an. Eine Wiederholung braucht `retry` nach einem Versandfehler (A09)."""
    if letter.channel != "email":
        raise conflict("Das Schreiben ist für die Übergabe auf Papier vorgesehen.", code="letter_paper")
    if retry:
        if letter.status != "versandfehler":
            raise conflict("Erneuter Versand ist nur nach einem Versandfehler möglich.", code="letter_no_failure")
    elif letter.status != "freigegeben":
        raise conflict("Nur freigegebene Schreiben können versendet werden.", code="letter_not_released")
    if letter.email_message_id and not retry:
        msg = db.get(EmailMessage, letter.email_message_id)
        if msg and msg.status in ("ausstehend", "wird_gesendet", "an_smtp_uebergeben"):
            return msg.id  # bereits beauftragt – keine zweite Nachricht
    emp = db.get(Employee, letter.employee_id)
    assert emp is not None
    if retry:
        # Adresse kann inzwischen korrigiert worden sein; Inhalt bleibt eingefroren
        if not _valid_email(emp.email):
            raise bad_request(
                "Für die Person ist keine gültige E-Mail-Adresse hinterlegt.", {"email": "fehlt"}, code="letter_blocked"
            )
        letter.to_address = emp.email
        letter.send_attempt += 1
    assert letter.to_address and letter.pdf_data and letter.email_subject is not None
    version = db.get(LetterTemplateVersion, letter.template_version_id) if letter.template_version_id else None
    msg_id = outbox.enqueue(
        db,
        idempotency_key=f"letter:{letter.id}:{letter.send_attempt}",
        to_address=letter.to_address,
        rendered=Rendered(
            letter.email_subject, letter.email_body or "", f"schreiben_{letter.kind}", version.number if version else 0
        ),
        audience="extern",
        related=("letter", letter.id),
        created_by_user_id=actor.user_id,
        attachment=(filename(letter), "application/pdf", letter.pdf_data),
    )
    if msg_id is None:
        existing = db.execute(
            select(EmailMessage.id).where(EmailMessage.idempotency_key == f"letter:{letter.id}:{letter.send_attempt}")
        ).scalar_one()
        msg_id = existing
    letter.email_message_id = msg_id
    if retry:
        letter.status, letter.failure_note, letter.failed_at = "freigegeben", None, None
    db.flush()
    audit.record(
        db,
        "letter.queued",
        actor,
        object_type="letter",
        object_id=letter.id,
        details={"attempt": letter.send_attempt, "message": str(msg_id)},
    )
    return msg_id


def _record_offers(db: Session, letter: Letter, channel: str, on: date) -> None:
    if letter.kind not in OFFER_KINDS:
        return
    actor = Actor(letter.released_by)
    for lc in letter.cases:
        case = db.get(CareCase, lc.case_id)
        if case is None or case.status == "beendet" or lc.offer_id:
            continue
        offer = case_svc.record_offer(db, actor, case, offered_on=on, channel=channel, invitation_id=letter.id)
        lc.offer_id = offer.id


def on_mail_result(db: Session, msg: EmailMessage) -> None:
    """Rückmeldung der Outbox: übergeben → versandt (mit Angebotsnachweis), endgültig fehlgeschlagen → Klärfall."""
    if msg.related_type != "letter" or msg.related_id is None:
        return
    letter = db.get(Letter, msg.related_id)
    if letter is None or letter.email_message_id != msg.id:
        return
    if msg.status == "an_smtp_uebergeben" and letter.status in ("freigegeben", "versandfehler"):
        letter.status, letter.sent_at, letter.failure_note, letter.failed_at = "versandt", utcnow(), None, None
        _record_offers(db, letter, "email", berlin_today())
        audit.record(db, "letter.sent", audit.SYSTEM, object_type="letter", object_id=letter.id, system=True)
    elif msg.status == "fehlgeschlagen" and letter.status == "freigegeben":
        letter.status, letter.failed_at = "versandfehler", utcnow()
        letter.failure_note = "Versand fehlgeschlagen: " + (msg.last_error or "unbekannter Fehler")[:400]
        audit.record(db, "letter.failed", audit.SYSTEM, object_type="letter", object_id=letter.id, system=True)
        if letter.released_by:
            notifications.notify(
                db,
                letter.released_by,
                type="schreiben_versandfehler",
                text=f"Ein Schreiben (Referenz {letter.reference}) konnte nicht versendet werden.",
                link=f"/schreiben/{letter.id}",
                dedup_key=f"letter-failed:{letter.id}:{letter.send_attempt}",
            )


def record_handover(db: Session, actor: Actor, letter: Letter, *, on: date, how: str, note: str | None) -> None:
    """Dokumentierte Übergabe ohne E-Mail (Papier, persönlich) – auch als Alternative nach Versandfehler."""
    if letter.status not in ("freigegeben", "versandfehler"):
        raise conflict("Nur freigegebene Schreiben können übergeben werden.", code="letter_not_released")
    if how not in ("papier", "persoenlich"):
        raise bad_request("Unzulässige Übergabeart.", {"how": "ungültig"})
    if on > berlin_today():
        raise bad_request("Das Datum darf nicht in der Zukunft liegen.", {"on": "Zukunft"})
    if letter.email_message_id:
        msg = db.get(EmailMessage, letter.email_message_id)
        if msg and msg.status == "ausstehend":
            msg.status = "abgebrochen"
        elif msg and msg.status == "wird_gesendet":
            raise conflict("Das Schreiben wird gerade per E-Mail versendet.", code="letter_sending")
    letter.status, letter.handed_over_on = "anders_uebermittelt", on
    letter.handover_note = (note or "").strip()[:300] or None
    letter.failure_note = None
    _record_offers(db, letter, how, on)
    db.flush()
    audit.record(db, "letter.handed_over", actor, object_type="letter", object_id=letter.id, details={"how": how})


def record_bounce(db: Session, actor: Actor, letter: Letter, note: str) -> None:
    """Rückläufer bzw. nachträglich bekannter Zustellfehler: Klärfall, Angebotsnachweis wird annulliert (A09)."""
    if letter.status != "versandt":
        raise conflict("Ein Rückläufer kann nur zu einem versandten Schreiben erfasst werden.", code="letter_not_sent")
    if len(note.strip()) < 5:
        raise bad_request("Bitte kurz beschreiben, was zurückkam.", {"note": "fehlt"})
    letter.status, letter.failed_at = "versandfehler", utcnow()
    letter.failure_note = "Rückläufer: " + note.strip()[:400]
    for lc in letter.cases:
        if lc.offer_id:
            offer = db.get(Offer, lc.offer_id)
            case = db.get(CareCase, lc.case_id)
            if offer and case and offer.voided_at is None:
                case_svc.void_offer(db, actor, case, offer, f"Rückläufer zu Schreiben {letter.reference}")
            lc.offer_id = None
    db.flush()
    audit.record(db, "letter.bounced", actor, object_type="letter", object_id=letter.id)


# --- Terminänderung und Absage -----------------------------------------------------------------------------


def after_appointment_change(
    db: Session, actor: Actor, appointment: Appointment, kind: str, before: dict
) -> list[uuid.UUID]:
    """Nach Änderung oder Absage eines Termins (§7, §7.1):

    * Entwürfe bleiben Entwürfe und zeigen den neuen Stand.
    * Freigegebene, noch nicht übermittelte Schreiben gehen zurück in den Entwurf (erneute Freigabe).
    * Zu übermittelten Schreiben entsteht je Person eine Änderungsmitteilung bzw. Absage als Entwurf.
    """
    before_text = ", ".join(
        x
        for x in (
            fmt(date.fromisoformat(before["day"])),
            f"{before['start_time']} Uhr" if before.get("start_time") else "",
            before.get("place") or "",
        )
        if x
    )
    created: list[uuid.UUID] = []
    letters = list(
        db.execute(
            select(Letter).where(Letter.appointment_id == appointment.id, Letter.status != "storniert")
        ).scalars()
    )
    latest_delivered: dict[uuid.UUID, Letter] = {}
    for letter in letters:
        if letter.status == "freigegeben" and letter.kind not in ("terminaenderung", "absage"):
            if letter.email_message_id:
                msg = db.get(EmailMessage, letter.email_message_id)
                if msg and msg.status in ("wird_gesendet", "an_smtp_uebergeben"):
                    continue
                if msg and msg.status == "ausstehend":
                    msg.status = "abgebrochen"
            letter.status, letter.released_at, letter.released_by = "entwurf", None, None
            letter.pdf_data = letter.pdf_sha256 = letter.email_subject = letter.email_body = None
            letter.email_message_id = None
            qrcodes.revoke_for_letter(db, actor, letter, "Termin geändert, Schreiben neu freizugeben")
            audit.record(
                db, "letter.reopened", actor, object_type="letter", object_id=letter.id, details={"reason": kind}
            )
        elif letter.status in DELIVERED_STATUSES:
            prev = latest_delivered.get(letter.employee_id)
            if prev is None or letter.created_at > prev.created_at:
                latest_delivered[letter.employee_id] = letter
    for employee_id, original in latest_delivered.items():
        if original.kind == "absage":
            continue
        case_ids = [lc.case_id for lc in original.cases]
        if kind == "terminaenderung":
            # nur Anlässe, die diesem Termin noch zugeordnet sind
            assigned = set(
                db.execute(
                    select(AppointmentCase.case_id).where(
                        AppointmentCase.appointment_id == appointment.id,
                        AppointmentCase.status.in_(ACTIVE_ASSIGNMENT_STATUSES),
                    )
                ).scalars()
            )
            case_ids = [c for c in case_ids if c in assigned]
        if not case_ids:
            continue
        notice = Letter(
            id=uuid.uuid4(),
            reference=new_reference(db),
            employee_id=employee_id,
            kind=kind,
            channel=original.channel,
            status="entwurf",
            appointment_id=appointment.id,
            supersedes_id=original.id,
            appointment_before=before_text[:300],
            response_by=original.response_by,
            created_by=actor.user_id,
        )
        notice.cases = [LetterCase(id=uuid.uuid4(), case_id=c) for c in case_ids]
        db.add(notice)
        db.flush()
        audit.record(
            db,
            "letter.created",
            actor,
            object_type="letter",
            object_id=notice.id,
            details={"kind": kind, "supersedes": str(original.id)},
        )
        created.append(notice.id)
    return created


# --- Vorschlagsliste ---------------------------------------------------------------------------------------


def suggestion_condition(horizon: date):  # noqa: ANN201
    """Aktive Fälle mit Fälligkeit bis `horizon`, ohne offenes Schreiben und ohne Angebot seit der letzten
    Durchführung (§7: automatische Vorschlagsliste, Auswahl durch die Personalabteilung)."""
    open_letter = exists(
        select(LetterCase.id)
        .join(Letter, Letter.id == LetterCase.letter_id)
        .where(LetterCase.case_id == CareCase.id, Letter.status.in_(OPEN_STATUSES), Letter.kind.in_(OFFER_KINDS))
    )
    last_completion = (
        select(Completion.performed_on)
        .where(Completion.case_id == CareCase.id, Completion.superseded_at.is_(None))
        .order_by(Completion.performed_on.desc())
        .limit(1)
        .scalar_subquery()
    )
    current_offer = exists(
        select(Offer.id).where(
            Offer.case_id == CareCase.id,
            Offer.voided_at.is_(None),
            (last_completion.is_(None)) | (Offer.offered_on > last_completion),
        )
    )
    return (
        (CareCase.status == "aktiv")
        & CareCase.due_date.is_not(None)
        & (CareCase.due_date <= horizon)
        & ~open_letter
        & ~current_offer
    )
