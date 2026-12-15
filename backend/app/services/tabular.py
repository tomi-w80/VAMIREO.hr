"""Tabellarische Exporte als CSV, XLSX und PDF (Pflichtenheft §10, §7.1).

- CSV: Semikolon, UTF-8 mit BOM (Excel öffnet Umlaute korrekt), Zeilenende CRLF.
- XLSX: schlankes Office Open XML ohne Zusatzbibliothek (wie VAMIREO.recruiting), ein Blatt je Tabelle.
- PDF: A4 quer mit Kopf (Titel, Stand, Filter), Hinweis zur Vertraulichkeit und Seitenzahlen.

Texte, die eine Tabellenkalkulation als Formel deuten würde, werden mit einem Apostroph entschärft.
Exporte werden nicht in der Anwendung abgelegt; protokolliert werden nur Art, Umfang und Bearbeiter.
"""

import csv
import io
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from app.core.time import to_berlin

Value = str | int | date | datetime | None

FORMATS = ("csv", "xlsx", "pdf")
MEDIA_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


@dataclass
class Table:
    title: str
    columns: list[str]
    rows: list[list[Value]] = field(default_factory=list)
    # relative Spaltenbreiten für PDF und XLSX (Standard: gleich breit)
    widths: list[float] | None = None
    empty_text: str = "Keine Einträge."


@dataclass
class Document:
    title: str
    lines: list[str] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    confidential: bool = True


def text_of(value: Value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return to_berlin(value).strftime("%d.%m.%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    return str(value)


def safe(text: str) -> str:
    """Schutz vor Formel-Injektion in Tabellenkalkulationen."""
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _cell(value: Value) -> str:
    return text_of(value) if isinstance(value, int) and not isinstance(value, bool) else safe(text_of(value))


# --------------------------------------------------------------------------- CSV


def to_csv(doc: Document) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow([safe(doc.title)])
    for line in doc.lines:
        w.writerow([safe(line)])
    for table in doc.tables:
        w.writerow([])
        if len(doc.tables) > 1:
            w.writerow([safe(table.title)])
        w.writerow([safe(c) for c in table.columns])
        for row in table.rows:
            w.writerow([_cell(v) for v in row])
    return ("﻿" + buf.getvalue()).encode("utf-8")


# --------------------------------------------------------------------------- XLSX


def _col(index: int) -> str:
    name = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        name = chr(65 + rest) + name
    return name


def _sheet_xml(rows: list[list[Value]], header_row: int | None, widths: list[float]) -> str:
    out = []
    for i, row in enumerate(rows, start=1):
        cells = []
        style = ' s="1"' if header_row == i else ""
        for j, value in enumerate(row):
            ref = f"{_col(j)}{i}"
            if isinstance(value, int) and not isinstance(value, bool):
                cells.append(f'<c r="{ref}"{style}><v>{value}</v></c>')
            else:
                text = escape(_cell(value))
                cells.append(f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{text}</t></is></c>')
        out.append(f'<row r="{i}">{"".join(cells)}</row>')
    cols = "".join(
        f'<col min="{j}" max="{j}" width="{max(8.0, min(60.0, w)):.1f}" customWidth="1"/>'
        for j, w in enumerate(widths, start=1)
    )
    pane = (
        f'<pane ySplit="{header_row}" topLeftCell="A{(header_row or 0) + 1}" activePane="bottomLeft" state="frozen"/>'
    )
    freeze = f'<sheetViews><sheetView workbookViewId="0">{pane}</sheetView></sheetViews>' if header_row else ""
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{freeze}{'<cols>' + cols + '</cols>' if cols else ''}"
        f"<sheetData>{''.join(out)}</sheetData></worksheet>"
    )


def _sheet_name(title: str, used: set[str]) -> str:
    base = "".join(ch for ch in title if ch not in "[]:*?/\\")[:31].strip() or "Tabelle"
    name, n = base, 2
    while name.lower() in used:
        suffix = f" ({n})"
        name = base[: 31 - len(suffix)] + suffix
        n += 1
    used.add(name.lower())
    return name


def to_xlsx(doc: Document) -> bytes:
    used: set[str] = set()
    sheets: list[tuple[str, str]] = []
    info: list[list[Value]] = [[doc.title]]
    info += [[line] for line in doc.lines]
    sheets.append((_sheet_name("Hinweise", used), _sheet_xml(info, 1, [90.0])))
    for table in doc.tables:
        widths = [
            max(len(c), *(len(text_of(r[j])) for r in table.rows[:500])) + 2 if table.rows else len(c) + 2
            for j, c in enumerate(table.columns)
        ]
        rows: list[list[Value]] = [list(table.columns), *table.rows]
        sheets.append((_sheet_name(table.title, used), _sheet_xml(rows, 1, [float(w) for w in widths])))
    buf = io.BytesIO()
    n = len(sheets)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                for i in range(1, n + 1)
            )
            + "</Types>",
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/></Relationships>',
        )
        z.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
            + "".join(
                f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>'
                for i, (name, _) in enumerate(sheets, start=1)
            )
            + "</sheets></workbook>",
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(
                f'<Relationship Id="rId{i}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{i}.xml"/>'
                for i in range(1, n + 1)
            )
            + f'<Relationship Id="rId{n + 1}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/></Relationships>',
        )
        z.writestr(
            "xl/styles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            "</styleSheet>",
        )
        for i, (_, xml) in enumerate(sheets, start=1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", xml)
    return buf.getvalue()


# --------------------------------------------------------------------------- PDF

_BASE = ParagraphStyle("t-base", fontName="Helvetica", fontSize=8, leading=10)
_HEAD = ParagraphStyle("t-head", parent=_BASE, fontName="Helvetica-Bold")
_TITLE = ParagraphStyle("t-title", parent=_BASE, fontName="Helvetica-Bold", fontSize=14, leading=18, spaceAfter=4)
_SUB = ParagraphStyle("t-sub", parent=_BASE, fontName="Helvetica-Bold", fontSize=10.5, leading=14, spaceBefore=8)
_LINE = ParagraphStyle("t-line", parent=_BASE, fontSize=8.5, leading=11)


def _para(value: Value, style: ParagraphStyle = _BASE) -> Paragraph:
    return Paragraph(escape(text_of(value)).replace("\n", "<br/>"), style)


def to_pdf(doc: Document, *, portrait: bool = False) -> bytes:
    buf = io.BytesIO()
    pagesize = A4 if portrait else landscape(A4)
    footer = "Vertraulich – enthält personenbezogene Daten" if doc.confidential else "Ohne Personenbezug"

    def decorate(canvas, document) -> None:  # noqa: ANN001
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.drawString(15 * mm, 8 * mm, f"VAMIREO.hr · {doc.title} · {footer}")
        canvas.drawRightString(pagesize[0] - 15 * mm, 8 * mm, f"Seite {document.page}")
        canvas.restoreState()

    frame = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=14 * mm,
        bottomMargin=15 * mm,
        title=doc.title,
        author="VAMIREO.hr",
    )
    width = pagesize[0] - 30 * mm
    story: list = [Paragraph(escape(doc.title), _TITLE)]
    story += [_para(line, _LINE) for line in doc.lines]
    for table in doc.tables:
        story.append(Paragraph(escape(table.title), _SUB))
        story.append(Spacer(1, 2 * mm))
        if not table.rows:
            story.append(_para(table.empty_text, _LINE))
            continue
        rel = table.widths or [1.0] * len(table.columns)
        total = sum(rel)
        col_widths = [width * w / total for w in rel]
        data = [[_para(c, _HEAD) for c in table.columns], *[[_para(v) for v in r] for r in table.rows]]
        t = LongTable(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ece7f1")),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#3b2455")),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#cccccc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t)
    frame.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buf.getvalue()


def render(doc: Document, fmt: str, *, portrait: bool = False) -> bytes:
    if fmt == "csv":
        return to_csv(doc)
    if fmt == "xlsx":
        return to_xlsx(doc)
    return to_pdf(doc, portrait=portrait)


_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue", "ß": "ss"})


def filename(stem: str, fmt: str, today: date) -> str:
    """Reiner ASCII-Dateiname (Umlaute umschrieben) – zuverlässig in allen Browsern ohne RFC-5987-Angabe."""
    ascii_stem = stem.translate(_UMLAUTS)
    clean = "".join(ch if (ch.isascii() and ch.isalnum()) or ch in "-_" else "-" for ch in ascii_stem)
    while "--" in clean:
        clean = clean.replace("--", "-")
    return f"{clean.strip('-')}-{today.isoformat()}.{fmt}"
