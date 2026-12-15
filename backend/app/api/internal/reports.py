"""Berichte und Exporte (Pflichtenheft §10). Jeder Bericht prüft sein Recht und den Geltungsbereich."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.authn.deps import authenticated
from app.authz.principal import Principal
from app.core.errors import bad_request, forbidden
from app.core.time import berlin_today
from app.db.session import get_db
from app.schemas.privacy import DocumentOut, ReportInfo, TableOut
from app.services import audit, reports, tabular

router = APIRouter(prefix="/reports", tags=["Berichte"])
# Angemeldet genügt für die Liste; jeder Bericht prüft sein Recht (reports.ReportDef.allowed) und filtert
# zusätzlich über app.authz.policy nach dem Geltungsbereich.
_user = authenticated()


def document_out(doc: tabular.Document) -> DocumentOut:
    def cell(v: tabular.Value) -> str | int | None:
        if v is None:
            return None
        if isinstance(v, int) and not isinstance(v, bool):
            return v
        return tabular.text_of(v)

    return DocumentOut(
        title=doc.title,
        lines=doc.lines,
        tables=[
            TableOut(
                title=t.title, columns=t.columns, rows=[[cell(v) for v in r] for r in t.rows], empty_text=t.empty_text
            )
            for t in doc.tables
        ],
    )


def download(content: bytes, fmt: str, stem: str) -> Response:
    name = tabular.filename(stem, fmt, berlin_today())  # reines ASCII
    return Response(
        content,
        media_type=tabular.MEDIA_TYPES[fmt],
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("", response_model=list[ReportInfo])
def list_reports(principal: Principal = Depends(_user)) -> list[ReportInfo]:
    return [
        ReportInfo(key=r.key, title=r.title, description=r.description, personal=r.personal, filters=list(r.filters))
        for r in reports.available(principal)
    ]


@router.get("/{key}", response_model=DocumentOut)
def run_report(
    key: str,
    format: str = Query("json", pattern="^(json|csv|xlsx|pdf)$"),  # noqa: A002
    days: int = Query(90, ge=1, le=730),
    org_unit_id: uuid.UUID | None = None,
    measure_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    year: int | None = Query(None, ge=2000, le=2100),
    persons: bool = False,
    principal: Principal = Depends(_user),
    db: Session = Depends(get_db),
) -> DocumentOut | Response:
    report = reports.BY_KEY.get(key)
    if report is None:
        raise bad_request("Unbekannter Bericht.")
    if not report.allowed(principal):
        raise forbidden()
    params = reports.Params(
        days=days,
        org_unit_id=org_unit_id,
        measure_id=measure_id,
        date_from=date_from,
        date_to=date_to,
        year=year,
        persons=persons,
    )
    doc = reports.build(db, principal, report, params)
    if format == "json":
        return document_out(doc)
    content = tabular.render(doc, format)
    audit.record(
        db,
        "report.exported",
        principal.actor,
        object_type="report",
        object_id=key,
        details={
            "format": format,
            "rows": reports.row_count(doc),
            "personal": doc.confidential,
            "filters": {
                k: str(v)
                for k, v in (
                    ("days", days if "days" in report.filters else None),
                    ("org_unit_id", org_unit_id),
                    ("measure_id", measure_id),
                    ("date_from", params.date_from),
                    ("date_to", params.date_to),
                    ("year", year),
                    ("persons", persons or None),
                )
                if v is not None
            },
        },
    )
    db.commit()
    return download(content, format, report.title)
