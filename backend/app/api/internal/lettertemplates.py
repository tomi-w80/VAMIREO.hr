"""Textvorlagen, Briefpapier und Einstellungen für Schreiben (Pflichtenheft §8.1, §8.2).

Pflege mit `lettertemplate.manage`, fachliche Freigabe zusätzlich mit `lettertemplate.release`.
Vorschauen verwenden ausschließlich fiktive Beispieldaten.
"""

import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, not_found
from app.db.session import get_db
from app.models import (
    Letter,
    Letterhead,
    LetterTemplate,
    LetterTemplateVersion,
    Location,
    Measure,
    User,
)
from app.schemas.common import Message
from app.schemas.letters import (
    ActiveIn,
    LetterheadOut,
    LetterheadUpdate,
    LetterSettingsIO,
    TemplateDraftIn,
    TemplateIn,
    TemplateListItem,
    TemplateMetaOut,
    TemplateOut,
    TemplatePreviewIn,
    TemplatePreviewTextOut,
    TemplateReleaseIn,
    TemplateVersionOut,
    VariableOut,
)
from app.services import audit, lettertext, pdfletter, richtext
from app.services import lettertemplates as svc
from app.services.settings import LetterSettings, get_letter_settings, save_letter_settings

router = APIRouter(prefix="/lettertemplates", tags=["Textvorlagen"])
heads = APIRouter(prefix="/letterheads", tags=["Briefpapier"])
_manage = require_system("lettertemplate.manage")
_release = require_system("lettertemplate.release")

_PDF_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def _pdf(data: bytes, name: str) -> Response:
    return Response(
        content=data,
        media_type="application/pdf",
        headers={**_PDF_HEADERS, "Content-Disposition": f'inline; filename="{name}"'},
    )


def _list(db: Session, template_id: uuid.UUID | None = None) -> list[TemplateListItem]:
    stmt = (
        select(LetterTemplate, Measure.title, Location.name)
        .outerjoin(Measure, Measure.id == LetterTemplate.measure_id)
        .outerjoin(Location, Location.id == LetterTemplate.location_id)
    )
    if template_id:
        stmt = stmt.where(LetterTemplate.id == template_id)
    rows = db.execute(stmt.order_by(LetterTemplate.kind, LetterTemplate.name)).all()
    released = {
        v.template_id: v
        for v in db.execute(
            select(LetterTemplateVersion).where(LetterTemplateVersion.status == "freigegeben")
        ).scalars()
    }
    drafts = set(
        db.execute(select(LetterTemplateVersion.template_id).where(LetterTemplateVersion.status == "entwurf")).scalars()
    )
    return [
        TemplateListItem(
            id=t.id,
            kind=t.kind,
            name=t.name,
            measure_id=t.measure_id,
            measure_title=mt,
            location_id=t.location_id,
            location_name=ln,
            active=t.active,
            released_number=released[t.id].number if t.id in released else None,
            released_at=released[t.id].released_at if t.id in released else None,
            has_draft=t.id in drafts,
        )
        for t, mt, ln in rows
    ]


def _user_name(db: Session, user_id: uuid.UUID | None) -> str | None:
    user = db.get(User, user_id) if user_id else None
    return user.display_name if user else None


def _detail(db: Session, tpl: LetterTemplate) -> TemplateOut:
    item = _list(db, tpl.id)[0]
    used = db.execute(
        select(func.count())
        .select_from(Letter)
        .join(LetterTemplateVersion, LetterTemplateVersion.id == Letter.template_version_id)
        .where(LetterTemplateVersion.template_id == tpl.id)
    ).scalar_one()
    versions = [
        TemplateVersionOut.model_validate(v).model_copy(update={"released_by_name": _user_name(db, v.released_by)})
        for v in svc.versions(db, tpl.id)
    ]
    return TemplateOut(**item.model_dump(), versions=versions, used=used)


def _version(db: Session, tpl: LetterTemplate, version_id: uuid.UUID) -> LetterTemplateVersion:
    v = db.get(LetterTemplateVersion, version_id)
    if v is None or v.template_id != tpl.id:
        raise not_found()
    return v


# --- Einstellungen und Metadaten (vor den Pfaden mit Kennung) ---------------------------------------------


@router.get("/meta", response_model=TemplateMetaOut)
def meta(_: Principal = Depends(_manage)) -> TemplateMetaOut:
    return TemplateMetaOut(
        variables=[VariableOut(name=k, label=v) for k, v in lettertext.VARIABLES.items()],
        amr51=[VariableOut(name=k, label=v) for k, v in svc.AMR51_ITEMS.items()],
    )


@router.get("/settings", response_model=LetterSettingsIO)
def read_settings(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> LetterSettingsIO:
    return LetterSettingsIO(**get_letter_settings(db).model_dump())


@router.put("/settings", response_model=LetterSettingsIO)
def write_settings(
    body: LetterSettingsIO, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> LetterSettingsIO:
    save_letter_settings(db, LetterSettings(**body.model_dump()), principal.user.id)
    audit.record(db, "letters.settings.updated", principal.actor, object_type="config", object_id="letters")
    db.commit()
    return body


@router.post("/preview.pdf")
def preview_pdf(body: TemplatePreviewIn, _: Principal = Depends(_manage), db: Session = Depends(get_db)) -> Response:
    """PDF-Vorschau eines (auch ungespeicherten) Vorlagentextes mit fiktiven Beispieldaten."""
    lh = db.get(Letterhead, body.letterhead_id) if body.letterhead_id else None
    html = richtext.sanitize(body.pdf_body)
    try:
        out = lettertext.render(html, svc.SAMPLE_VALUES, "html")
        subject = lettertext.render(body.email_subject, svc.SAMPLE_VALUES, "text").text.strip()
    except lettertext.TemplateSyntaxError as exc:
        raise bad_request("Die Vorlage enthält Fehler: " + "; ".join(exc.problems)) from None
    with_qr = lettertext.QR_VARIABLE in lettertext.used_variables(html)
    return _pdf(
        svc.sample_pdf(db, body_html=out.text, subject=subject, letterhead=lh, with_qr=with_qr),
        "Vorlagenvorschau.pdf",
    )


@router.post("/preview-text", response_model=TemplatePreviewTextOut)
def preview_text(body: TemplatePreviewIn, _: Principal = Depends(_manage)) -> TemplatePreviewTextOut:
    problems = (
        lettertext.check(body.pdf_body, "PDF-Inhalt")
        + lettertext.check(body.email_subject, "E-Mail-Betreff")
        + lettertext.check(body.email_body, "E-Mail-Text")
    )
    if problems:
        return TemplatePreviewTextOut(problems=problems, subject="", body="")
    subject = lettertext.render(body.email_subject, svc.SAMPLE_VALUES, "text").text.strip()
    text = lettertext.render(body.email_body, svc.SAMPLE_VALUES, "text").text
    return TemplatePreviewTextOut(problems=[], subject=subject, body=text)


# --- Vorlagen ----------------------------------------------------------------------------------------------


@router.get("", response_model=list[TemplateListItem])
def list_templates(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> list[TemplateListItem]:
    return _list(db)


@router.post("", response_model=TemplateOut, status_code=201)
def create_template(
    body: TemplateIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> TemplateOut:
    tpl = svc.create_template(
        db,
        principal.actor,
        kind=body.kind,
        name=body.name,
        measure_id=body.measure_id,
        location_id=body.location_id,
    )
    db.commit()
    return _detail(db, tpl)


@router.get("/{template_id}", response_model=TemplateOut)
def get_template(template_id: uuid.UUID, _: Principal = Depends(_manage), db: Session = Depends(get_db)) -> TemplateOut:
    return _detail(db, svc.get_template(db, template_id))


@router.post("/{template_id}/draft", response_model=TemplateOut, status_code=201)
def new_draft(
    template_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> TemplateOut:
    tpl = svc.get_template(db, template_id)
    svc.new_draft(db, principal.actor, tpl)
    db.commit()
    return _detail(db, tpl)


@router.put("/{template_id}/versions/{version_id}", response_model=TemplateOut)
def save_draft(
    template_id: uuid.UUID,
    version_id: uuid.UUID,
    body: TemplateDraftIn,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> TemplateOut:
    tpl = svc.get_template(db, template_id)
    v = _version(db, tpl, version_id)
    if v.version != body.version:
        raise conflict()
    svc.save_draft(db, principal.actor, v, pdf_body=body.pdf_body, subject=body.email_subject, body=body.email_body)
    db.commit()
    return _detail(db, tpl)


@router.post("/{template_id}/versions/{version_id}/release", response_model=TemplateOut)
def release(
    template_id: uuid.UUID,
    version_id: uuid.UUID,
    body: TemplateReleaseIn,
    principal: Principal = Depends(_release),
    db: Session = Depends(get_db),
) -> TemplateOut:
    tpl = svc.get_template(db, template_id)
    v = _version(db, tpl, version_id)
    if v.version != body.version:
        raise conflict()
    svc.release(db, principal.actor, v, body.checklist)
    db.commit()
    return _detail(db, tpl)


@router.put("/{template_id}/active", response_model=TemplateOut)
def set_active(
    template_id: uuid.UUID, body: ActiveIn, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> TemplateOut:
    tpl = svc.get_template(db, template_id)
    svc.set_active(db, principal.actor, tpl, body.active)
    db.commit()
    return _detail(db, tpl)


@router.delete("/{template_id}", response_model=Message)
def delete_template(
    template_id: uuid.UUID, principal: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Message:
    tpl = svc.get_template(db, template_id)
    if tpl.measure_id is None and tpl.location_id is None:
        raise conflict(
            "Die allgemeine Vorlage einer Art kann nicht gelöscht, nur angepasst werden.", code="template_default"
        )
    svc.delete_template(db, principal.actor, tpl)
    db.commit()
    return Message(message="Die Vorlage wurde gelöscht.")


# --- Briefpapier -------------------------------------------------------------------------------------------


def _letterhead(db: Session, letterhead_id: uuid.UUID) -> Letterhead:
    lh = db.get(Letterhead, letterhead_id)
    if lh is None:
        raise not_found()
    return lh


@heads.get("", response_model=list[LetterheadOut])
def list_letterheads(_: Principal = Depends(_manage), db: Session = Depends(get_db)) -> list[Letterhead]:
    return list(db.execute(select(Letterhead).order_by(Letterhead.name)).scalars())


@heads.post("", response_model=LetterheadOut, status_code=201)
async def upload_letterhead(
    name: str = Form("", max_length=200),
    file: UploadFile = File(...),
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> Letterhead:
    data = await file.read(pdfletter.MAX_LETTERHEAD_BYTES + 1)
    lh = svc.upload_letterhead(db, principal.actor, name=name or (file.filename or ""), data=data)
    db.commit()
    return lh


@heads.put("/{letterhead_id}", response_model=LetterheadOut)
def update_letterhead(
    letterhead_id: uuid.UUID,
    body: LetterheadUpdate,
    principal: Principal = Depends(_manage),
    db: Session = Depends(get_db),
) -> Letterhead:
    lh = _letterhead(db, letterhead_id)
    if lh.version != body.version:
        raise conflict()
    layout = body.model_dump(include=set(svc.LAYOUT_LIMITS))
    svc.update_letterhead(
        db,
        principal.actor,
        lh,
        name=body.name,
        valid_from=body.valid_from,
        valid_until=body.valid_until,
        org_unit_id=body.org_unit_id,
        location_id=body.location_id,
        layout=layout,
        follow_page=body.follow_page,
        active=body.active,
    )
    db.commit()
    return lh


@heads.get("/{letterhead_id}/preview.pdf")
def letterhead_preview(
    letterhead_id: uuid.UUID, _: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Response:
    """Beispielschreiben (zwei Seiten) auf dem Briefpapier, um Anschriftfeld und Ränder zu prüfen."""
    lh = _letterhead(db, letterhead_id)
    sample = "".join(
        f"<p>Absatz {i}: Beispieltext zur Prüfung von Rändern, Anschriftfeld und Folgeseiten. "
        "Dieser Text ist fiktiv und dient nur der Vorschau.</p>"
        for i in range(1, 26)
    )
    return _pdf(svc.sample_pdf(db, body_html=sample, subject="Beispielbetreff", letterhead=lh), "Briefpapier.pdf")


@heads.get("/{letterhead_id}/file")
def letterhead_file(
    letterhead_id: uuid.UUID, _: Principal = Depends(_manage), db: Session = Depends(get_db)
) -> Response:
    lh = _letterhead(db, letterhead_id)
    data = db.execute(select(Letterhead.data).where(Letterhead.id == lh.id)).scalar_one()
    return _pdf(data, "Briefpapier-Original.pdf")
