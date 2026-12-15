"""Schreiben: Vorschlagsliste, Entwürfe, Vorschau, Freigabe, Einzel- und Serienversand, Übergabe,
Rückläufer und Storno (Pflichtenheft §7, §8.3; A07–A09, A11).

Zugriff objektbezogen über die beschäftigte Person (Geltungsbereich, A10). Freigabe und Versand
erfordern zusätzlich `letter.send`.
"""

import io
import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pypdf import PdfReader, PdfWriter
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.authn.deps import require_object_permission
from app.authz.policy import case_condition, employee_condition, get_case
from app.authz.principal import Principal
from app.core.errors import AppError, bad_request, conflict, forbidden, not_found
from app.core.time import berlin_today
from app.db.session import get_db
from app.models import (
    Appointment,
    CareCase,
    EmailMessage,
    Employee,
    Letter,
    LetterCase,
    LetterTemplate,
    LetterTemplateVersion,
    Location,
    Measure,
    OrgUnit,
    Provider,
)
from app.schemas.common import Message
from app.schemas.letters import (
    BatchItemOut,
    BatchOut,
    CancelIn,
    DraftsIn,
    DraftsOut,
    HandoverIn,
    LetterCaseOut,
    LetterCheckOut,
    LetterIdsIn,
    LetterListItem,
    LetterOut,
    LetterUpdate,
    NoteIn,
    QrOut,
    SkippedOut,
    SuggestionOut,
)
from app.services import appointments as appt
from app.services import audit, qrcodes
from app.services import letters as svc
from app.workers.trigger import MAIL, trigger

router = APIRouter(prefix="/letters", tags=["Schreiben"])
_manage = require_object_permission("letter.manage")
_send = require_object_permission("letter.send")

WORKLISTS = ("offen", "entwurf", "freigegeben", "versandklaerung", "uebermittelt", "storniert", "alle")

_PDF_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def _pdf(data: bytes, name: str, inline: bool = True) -> Response:
    disposition = "inline" if inline else "attachment"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={**_PDF_HEADERS, "Content-Disposition": f'{disposition}; filename="{name}"'},
    )


def get_letter(db: Session, principal: Principal, permission: str, letter_id: uuid.UUID) -> Letter:
    letter = db.execute(
        select(Letter)
        .join(Employee, Employee.id == Letter.employee_id)
        .where(Letter.id == letter_id, employee_condition(principal, permission))
    ).scalar_one_or_none()
    if letter is None:
        raise not_found()
    return letter


def _measures_by_letter(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    out: dict[uuid.UUID, list[str]] = {}
    if not ids:
        return out
    for letter_id, title in db.execute(
        select(LetterCase.letter_id, Measure.title)
        .join(CareCase, CareCase.id == LetterCase.case_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(LetterCase.letter_id.in_(ids))
        .order_by(Measure.title)
    ).all():
        out.setdefault(letter_id, []).append(title)
    return out


def _item(letter: Letter, emp: Employee, a: Appointment | None, measures: list[str]) -> dict:
    return {
        "id": letter.id,
        "reference": letter.reference,
        "employee_id": emp.id,
        "employee_name": emp.display_name,
        "personnel_number": emp.personnel_number,
        "kind": letter.kind,
        "channel": letter.channel,
        "status": letter.status,
        "appointment_id": letter.appointment_id,
        "appointment_text": appt.describe(a) if a else None,
        "response_by": letter.response_by,
        "batch_id": letter.batch_id,
        "measures": measures,
        "created_at": letter.created_at,
        "released_at": letter.released_at,
        "sent_at": letter.sent_at,
        "handed_over_on": letter.handed_over_on,
        "failure_note": letter.failure_note,
    }


def _worklist(name: str):  # noqa: ANN202
    return {
        "offen": Letter.status.in_(svc.OPEN_STATUSES),
        "entwurf": Letter.status == "entwurf",
        "freigegeben": Letter.status == "freigegeben",
        "versandklaerung": Letter.status == "versandfehler",
        "uebermittelt": Letter.status.in_(svc.DELIVERED_STATUSES),
        "storniert": Letter.status == "storniert",
        "alle": Letter.id.is_not(None),
    }[name]


def letter_items(
    db: Session,
    principal: Principal,
    *,
    worklist: str = "alle",
    appointment_id: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    kind: str | None = None,
    q: str | None = None,
) -> list[LetterListItem]:
    stmt = (
        select(Letter, Employee, Appointment)
        .join(Employee, Employee.id == Letter.employee_id)
        .outerjoin(Appointment, Appointment.id == Letter.appointment_id)
        .where(employee_condition(principal, "letter.manage"), _worklist(worklist))
    )
    for col, val in (
        (Letter.appointment_id, appointment_id),
        (Letter.batch_id, batch_id),
        (Letter.employee_id, employee_id),
        (Letter.kind, kind),
    ):
        if val:
            stmt = stmt.where(col == val)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Employee.last_name.ilike(like),
                Employee.first_name.ilike(like),
                Employee.personnel_number.ilike(like),
                Letter.reference.ilike(like),
            )
        )
    rows = db.execute(stmt.order_by(Letter.created_at.desc()).limit(2000)).all()
    measures = _measures_by_letter(db, [r[0].id for r in rows])
    return [LetterListItem(**_item(letter, e, a, measures.get(letter.id, []))) for letter, e, a in rows]


def _detail(db: Session, letter: Letter) -> LetterOut:
    emp = db.get(Employee, letter.employee_id)
    assert emp is not None
    a = db.get(Appointment, letter.appointment_id) if letter.appointment_id else None
    case_rows = db.execute(
        select(LetterCase, CareCase, Measure)
        .join(CareCase, CareCase.id == LetterCase.case_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .where(LetterCase.letter_id == letter.id)
        .order_by(Measure.title)
    ).all()
    label = None
    if letter.template_version_id:
        row = db.execute(
            select(LetterTemplate.name, LetterTemplateVersion.number)
            .join(LetterTemplateVersion, LetterTemplateVersion.template_id == LetterTemplate.id)
            .where(LetterTemplateVersion.id == letter.template_version_id)
        ).first()
        label = f"{row[0]} (Fassung {row[1]})" if row else None
    mail_status = None
    if letter.email_message_id:
        mail_status = db.execute(
            select(EmailMessage.status).where(EmailMessage.id == letter.email_message_id)
        ).scalar_one_or_none()
    qr = qrcodes.latest_for_letter(db, letter.id)
    qr_out = None
    if qr is not None:
        st = qrcodes.state(db, qr, letter)
        qr_out = QrOut(
            status=st.status,
            valid_until=st.valid_until,
            issued_at=qr.issued_at,
            revoked_at=qr.revoked_at,
            revoke_reason=qr.revoke_reason,
        )
    return LetterOut(
        **_item(letter, emp, a, [m.title for _, _, m in case_rows]),
        version=letter.version,
        cases=[
            LetterCaseOut(case_id=c.id, measure_title=m.title, type=c.type, due_date=c.due_date, offer_id=lc.offer_id)
            for lc, c, m in case_rows
        ],
        to_address=letter.to_address if letter.status != "entwurf" else emp.email,
        email_subject=letter.email_subject,
        email_body=letter.email_body,
        letterhead_id=letter.letterhead_id,
        template_version_id=letter.template_version_id,
        template_label=label,
        supersedes_id=letter.supersedes_id,
        appointment_before=letter.appointment_before,
        send_attempt=letter.send_attempt,
        mail_status=mail_status,
        handover_note=letter.handover_note,
        cancel_reason=letter.cancel_reason,
        has_pdf=letter.pdf_sha256 is not None and letter.content_removed_at is None,
        content_removed_at=letter.content_removed_at,
        qr=qr_out,
    )


# --- Listen ------------------------------------------------------------------------------------------------


@router.get("", response_model=list[LetterListItem])
def list_letters(
    worklist: str = Query("offen"),
    appointment_id: uuid.UUID | None = None,
    batch_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
    kind: str | None = Query(None, max_length=20),
    q: str | None = Query(None, max_length=100),
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> list[LetterListItem]:
    if worklist not in WORKLISTS:
        raise bad_request("Unbekannte Arbeitsliste.")
    return letter_items(
        db,
        principal,
        worklist=worklist,
        appointment_id=appointment_id,
        batch_id=batch_id,
        employee_id=employee_id,
        kind=kind,
        q=q,
    )


@router.get("/suggestions", response_model=list[SuggestionOut])
def suggestions(
    days: int = Query(90, ge=1, le=730),
    org_unit_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    measure_id: uuid.UUID | None = None,
    provider_id: uuid.UUID | None = None,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> list[SuggestionOut]:
    """Automatische Vorschlagsliste (§7). Die Auswahl trifft die Personalabteilung; es wird nichts versendet."""
    horizon = berlin_today() + timedelta(days=days)
    stmt = (
        select(CareCase, Employee, Measure, OrgUnit.name, Location.name, Provider.name)
        .join(Employee, Employee.id == CareCase.employee_id)
        .join(Measure, Measure.id == CareCase.measure_id)
        .outerjoin(OrgUnit, OrgUnit.id == Employee.org_unit_id)
        .outerjoin(Location, Location.id == Employee.location_id)
        .outerjoin(Provider, Provider.id == CareCase.provider_id)
        .where(case_condition(principal, "letter.manage"), svc.suggestion_condition(horizon))
    )
    for col, val in (
        (Employee.org_unit_id, org_unit_id),
        (Employee.location_id, location_id),
        (CareCase.measure_id, measure_id),
        (CareCase.provider_id, provider_id),
    ):
        if val:
            stmt = stmt.where(col == val)
    rows = db.execute(stmt.order_by(CareCase.due_date, Employee.last_name).limit(3000)).all()
    latest = appt.latest_for_cases(db, [r[0].id for r in rows])
    out = []
    for c, e, m, unit, loc, prov in rows:
        current = latest.get(c.id)
        active = current if current and current[0].status in ("geplant", "verschoben") else None
        out.append(
            SuggestionOut(
                case_id=c.id,
                employee_id=e.id,
                employee_name=e.display_name,
                personnel_number=e.personnel_number,
                org_unit_name=unit,
                location_name=loc,
                measure_title=m.title,
                type=c.type,
                due_date=c.due_date,
                light=c.light,
                provider_id=c.provider_id,
                provider_name=prov,
                has_email=svc._valid_email(e.email),
                has_address=svc.has_postal_address(e),
                appointment_text=appt.describe(active[1]) if active else None,
            )
        )
    return out


# --- Entwürfe ----------------------------------------------------------------------------------------------


@router.post("/drafts", response_model=DraftsOut, status_code=201)
def create_drafts(body: DraftsIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)) -> DraftsOut:
    cases = [get_case(db, principal, "letter.manage", cid) for cid in dict.fromkeys(body.case_ids)]
    appointment = None
    if body.appointment_id:
        if not principal.has_system("appointment.manage"):
            raise forbidden("Für die Terminzuordnung fehlt Ihnen die Berechtigung.")
        appointment = appt.get(db, body.appointment_id)
    if body.kind in ("terminaenderung", "absage"):
        raise bad_request("Änderungsmitteilungen und Absagen entstehen beim Ändern bzw. Absagen des Termins.")
    result = svc.create_drafts(
        db,
        principal.actor,
        cases,
        appointment=appointment,
        channel=body.channel,
        response_by=body.response_by,
        kind=body.kind,
    )
    db.commit()
    return DraftsOut(
        letters=[x.id for x in result.letters],
        batch_id=result.letters[0].batch_id if result.letters else None,
        skipped=[SkippedOut(case_id=c, reason=r) for c, r in result.skipped],
        warnings=result.warnings,
    )


@router.get("/{letter_id}", response_model=LetterOut)
def get_letter_detail(
    letter_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> LetterOut:
    return _detail(db, get_letter(db, principal, "letter.manage", letter_id))


@router.put("/{letter_id}", response_model=LetterOut)
def update_letter(
    letter_id: uuid.UUID, body: LetterUpdate, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> LetterOut:
    letter = get_letter(db, principal, "letter.manage", letter_id)
    if letter.version != body.version:
        raise conflict()
    svc.update_draft(
        db,
        principal.actor,
        letter,
        channel=body.channel,
        response_by=body.response_by,
        letterhead_id=body.letterhead_id,
    )
    db.commit()
    return _detail(db, letter)


@router.get("/{letter_id}/check", response_model=LetterCheckOut)
def check_letter(
    letter_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> LetterCheckOut:
    """Prüfergebnis und E-Mail-Text für die Vorschau. Freigegebene Schreiben zeigen den eingefrorenen Stand."""
    letter = get_letter(db, principal, "letter.manage", letter_id)
    ctx = svc.load_context(db, letter)
    lh = ctx.letterhead or (svc.choose_letterhead(db, ctx.employee) if letter.status == "entwurf" else None)
    if letter.status != "entwurf":
        return LetterCheckOut(
            problems=[],
            warnings=[],
            subject=letter.email_subject or "",
            body=letter.email_body or "",
            template_label=_detail(db, letter).template_label,
            letterhead_name=lh.name if lh else None,
        )
    r = svc.render(db, letter, preview=True)
    label = None
    if ctx.version is not None:
        tpl = db.get(LetterTemplate, ctx.version.template_id)
        label = f"{tpl.name} (Fassung {ctx.version.number})" if tpl else None
    return LetterCheckOut(
        problems=r.problems,
        warnings=r.warnings,
        subject=r.subject,
        body=r.body,
        template_label=label,
        letterhead_name=lh.name if lh else None,
    )


@router.get("/{letter_id}/preview.pdf")
def preview_pdf(
    letter_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Response:
    """Vorschau mit Wasserzeichen; löst nichts aus (§8.1)."""
    letter = get_letter(db, principal, "letter.manage", letter_id)
    if letter.status not in ("entwurf",):
        raise conflict("Für freigegebene Schreiben bitte das eingefrorene PDF öffnen.", code="letter_not_draft")
    return _pdf(svc.render(db, letter, preview=True).pdf, f"Vorschau-{letter.reference}.pdf")


@router.get("/{letter_id}/pdf")
def letter_pdf(
    letter_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Response:
    """Eingefrorenes PDF eines freigegebenen Schreibens (A11). Der Abruf wird protokolliert."""
    letter = get_letter(db, principal, "letter.manage", letter_id)
    data = db.execute(select(Letter.pdf_data).where(Letter.id == letter.id)).scalar()
    if not data and letter.content_removed_at is not None:
        raise not_found("Der Inhalt dieses Schreibens wurde nach Ablauf der Aufbewahrungsfrist gelöscht.")
    if not data:
        raise not_found("Für dieses Schreiben gibt es noch kein freigegebenes PDF.")
    audit.record(db, "letter.pdf_opened", principal.actor, object_type="letter", object_id=letter.id)
    db.commit()
    return _pdf(data, svc.filename(letter))


@router.post("/print")
def print_letters(
    body: LetterIdsIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Response:
    """Sammel-PDF freigegebener Papier-Schreiben zum Drucken (jedes Schreiben bleibt einzeln adressiert)."""
    writer = PdfWriter()
    count = 0
    for lid in dict.fromkeys(body.letter_ids):
        letter = get_letter(db, principal, "letter.manage", lid)
        data = db.execute(select(Letter.pdf_data).where(Letter.id == letter.id)).scalar()
        if not data and letter.content_removed_at is not None:
            raise conflict(
                f"Der Inhalt des Schreibens {letter.reference} wurde nach Ablauf der Aufbewahrungsfrist gelöscht.",
                code="letter_content_removed",
            )
        if not data:
            raise conflict(f"Das Schreiben {letter.reference} ist noch nicht freigegeben.", code="letter_not_released")
        for page in PdfReader(io.BytesIO(data)).pages:
            writer.add_page(page)
        if len(writer.pages) % 2:
            writer.add_blank_page()  # Duplexdruck: jedes Schreiben beginnt auf einem neuen Blatt
        count += 1
        audit.record(db, "letter.printed", principal.actor, object_type="letter", object_id=letter.id)
    buf = io.BytesIO()
    writer.write(buf)
    db.commit()
    return _pdf(buf.getvalue(), f"Druck-{berlin_today().isoformat()}-{count}.pdf", inline=False)


# --- Freigabe und Versand ----------------------------------------------------------------------------------


@router.post("/{letter_id}/release", response_model=LetterOut)
def release_letter(
    letter_id: uuid.UUID, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> LetterOut:
    letter = get_letter(db, principal, "letter.send", letter_id)
    svc.release(db, principal.actor, letter)
    db.commit()
    return _detail(db, letter)


@router.post("/{letter_id}/send", response_model=LetterOut)
def send_letter(
    letter_id: uuid.UUID, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> LetterOut:
    letter = get_letter(db, principal, "letter.send", letter_id)
    svc.send(db, principal.actor, letter)
    db.commit()
    trigger(MAIL)
    return _detail(db, letter)


@router.post("/{letter_id}/resend", response_model=LetterOut)
def resend_letter(
    letter_id: uuid.UUID, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> LetterOut:
    """Kontrollierter erneuter Versand nach Versandfehler oder Rückläufer (A09)."""
    letter = get_letter(db, principal, "letter.send", letter_id)
    svc.send(db, principal.actor, letter, retry=True)
    db.commit()
    trigger(MAIL)
    return _detail(db, letter)


@router.post("/batch/release-send", response_model=BatchOut)
def release_and_send(
    body: LetterIdsIn, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> BatchOut:
    """Serienversand: jedes Schreiben wird einzeln geprüft, freigegeben und – bei E-Mail – beauftragt.

    Ein blockiertes Schreiben hält die übrigen nicht auf; es bleibt mit Fehlermeldung im Entwurf (A07, A08).
    """
    items: list[BatchItemOut] = []
    for lid in dict.fromkeys(body.letter_ids):
        letter = get_letter(db, principal, "letter.send", lid)
        emp = db.get(Employee, letter.employee_id)
        name = emp.display_name if emp else ""
        savepoint = db.begin_nested()
        try:
            if letter.status == "entwurf":
                svc.release(db, principal.actor, letter)
            if letter.channel == "email" and letter.status == "freigegeben":
                svc.send(db, principal.actor, letter)
                message = "Freigegeben, Versand beauftragt."
            elif letter.status == "freigegeben":
                message = "Freigegeben – bitte drucken und die Übergabe erfassen."
            else:
                message = "Keine Aktion nötig."
            savepoint.commit()
            items.append(
                BatchItemOut(
                    letter_id=lid,
                    reference=letter.reference,
                    employee_name=name,
                    ok=True,
                    status=letter.status,
                    message=message,
                )
            )
        except AppError as exc:
            savepoint.rollback()
            db.refresh(letter)
            items.append(
                BatchItemOut(
                    letter_id=lid,
                    reference=letter.reference,
                    employee_name=name,
                    ok=False,
                    status=letter.status,
                    message=exc.message,
                )
            )
    db.commit()
    trigger(MAIL)
    return BatchOut(items=items)


@router.post("/{letter_id}/handover", response_model=LetterOut)
def handover(
    letter_id: uuid.UUID, body: HandoverIn, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> LetterOut:
    letter = get_letter(db, principal, "letter.send", letter_id)
    svc.record_handover(db, principal.actor, letter, on=body.on, how=body.how, note=body.note)
    db.commit()
    return _detail(db, letter)


@router.post("/{letter_id}/bounce", response_model=LetterOut)
def bounce(
    letter_id: uuid.UUID, body: NoteIn, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> LetterOut:
    letter = get_letter(db, principal, "letter.send", letter_id)
    svc.record_bounce(db, principal.actor, letter, body.note)
    db.commit()
    return _detail(db, letter)


@router.post("/{letter_id}/cancel", response_model=Message)
def cancel_letter(
    letter_id: uuid.UUID, body: CancelIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Message:
    letter = get_letter(db, principal, "letter.manage", letter_id)
    svc.cancel(db, principal.actor, letter, body.reason)
    db.commit()
    return Message(message="Das Schreiben wurde storniert.")


@router.post("/{letter_id}/qr/revoke", response_model=LetterOut)
def revoke_qr(
    letter_id: uuid.UUID, body: CancelIn, principal: Principal = Depends(_send), db: Session = Depends(get_db)
) -> LetterOut:
    """QR-Code sperren (z. B. Schreiben verloren). Quittierung bleibt über Referenzsuche und Terminliste möglich."""
    letter = get_letter(db, principal, "letter.send", letter_id)
    if not qrcodes.revoke_for_letter(db, principal.actor, letter, body.reason):
        raise conflict("Zu diesem Schreiben gibt es keinen gültigen QR-Code.", code="no_active_qr")
    db.commit()
    return _detail(db, letter)
