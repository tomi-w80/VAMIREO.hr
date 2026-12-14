"""PDF-Schreiben auf Briefpapier (Pflichtenheft §8.1, §8.3).

Der Text kommt als bereinigtes HTML aus der Vorlage (Positivliste aus `richtext.py`). Das
hochgeladene Briefpapier wird als Hintergrund eingebunden: Seite 1 für die erste Seite, für
Folgeseiten je nach Einstellung Seite 2, Seite 1 oder kein Hintergrund. Es werden nur die
Standardschriften von PDF verwendet (keine externen Schriften, TA-G02).
"""

import hashlib
import io
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from xml.sax.saxutils import escape

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, ListFlowable, ListItem, PageTemplate, Paragraph, Spacer

A4_WIDTH_PT, A4_HEIGHT_PT = A4
MAX_LETTERHEAD_BYTES = 5 * 1024 * 1024
MAX_LETTERHEAD_PAGES = 2


class LetterheadError(ValueError):
    pass


@dataclass(frozen=True)
class Layout:
    """Maße in Millimetern (Vorgabe: DIN 5008 Form B)."""

    address_left: int = 20
    address_top: int = 45
    margin_left: int = 25
    margin_right: int = 20
    first_top: int = 100
    first_bottom: int = 25
    follow_top: int = 25
    follow_bottom: int = 25
    follow_page: str = "seite2"
    qr_left: int = 165
    qr_top: int = 50
    qr_size: int = 25


@dataclass(frozen=True)
class LetterContent:
    body_html: str
    address_lines: list[str]
    return_line: str
    date_line: str
    reference: str
    subject_line: str = ""
    watermark: str | None = None
    # Inhalt des QR-Codes (§7.2); None = kein QR-Code im Schreiben
    qr_value: str | None = None


@dataclass(frozen=True)
class LetterheadInfo:
    page_count: int
    sha256: str
    size: int


def inspect_letterhead(data: bytes) -> LetterheadInfo:
    """Prüft ein hochgeladenes Briefpapier: PDF am Inhalt, DIN A4, höchstens 2 Seiten, nicht verschlüsselt."""
    if len(data) > MAX_LETTERHEAD_BYTES:
        raise LetterheadError("Die Datei ist größer als 5 MB.")
    if not data.startswith(b"%PDF-"):
        raise LetterheadError("Die Datei ist kein PDF-Dokument.")
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise LetterheadError("Verschlüsselte PDF-Dateien werden nicht angenommen.")
        pages = len(reader.pages)
        if pages < 1:
            raise LetterheadError("Das PDF enthält keine Seite.")
        if pages > MAX_LETTERHEAD_PAGES:
            raise LetterheadError("Das Briefpapier darf höchstens zwei Seiten haben (erste Seite, Folgeseite).")
        for page in reader.pages:
            w, h = float(page.mediabox.width), float(page.mediabox.height)
            if abs(w - A4_WIDTH_PT) > 3 or abs(h - A4_HEIGHT_PT) > 3:
                raise LetterheadError("Das Briefpapier muss im Format DIN A4 hochkant vorliegen.")
    except LetterheadError:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as exc:
        raise LetterheadError("Das PDF konnte nicht gelesen werden.") from exc
    return LetterheadInfo(pages, hashlib.sha256(data).hexdigest(), len(data))


# --- HTML → Flowables -------------------------------------------------------------------------------------

_BASE = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=14, spaceAfter=7)
_HEAD = ParagraphStyle("head", parent=_BASE, fontName="Helvetica-Bold", fontSize=11.5, spaceBefore=4)
_QUOTE = ParagraphStyle("quote", parent=_BASE, leftIndent=8 * mm, textColor=Color(0.25, 0.25, 0.25))
_SMALL = ParagraphStyle("small", parent=_BASE, fontSize=7.5, leading=9, spaceAfter=0)
_ADDR = ParagraphStyle("addr", parent=_BASE, spaceAfter=0, leading=13.5)
_SUBJECT = ParagraphStyle("subject", parent=_BASE, fontName="Helvetica-Bold", spaceAfter=10)
_INLINE = {"strong": "b", "em": "i", "u": "u", "s": "strike"}


class _Builder(HTMLParser):
    """Wandelt das bereinigte Vorlagen-HTML in reportlab-Absätze um."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.flow: list[Flowable] = []
        self._buf: list[str] = []
        self._style = _BASE
        self._lists: list[tuple[str, list[list[Flowable]]]] = []
        self._in_li = False

    def _flush(self) -> None:
        text = "".join(self._buf).strip()
        self._buf = []
        if not text:
            return
        para = Paragraph(text, self._style)
        if self._lists and self._in_li:
            self._lists[-1][1][-1].append(para)
        else:
            self.flow.append(para)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("p", "h3", "h4", "blockquote"):
            self._flush()
            self._style = {"h3": _HEAD, "h4": _HEAD, "blockquote": _QUOTE}.get(tag, _BASE)
        elif tag in _INLINE:
            self._buf.append(f"<{_INLINE[tag]}>")
        elif tag == "br":
            self._buf.append("<br/>")
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            self._buf.append(f'<a href="{escape(href, {chr(34): "&quot;"})}" color="#1a4d8f">')
        elif tag in ("ul", "ol"):
            self._flush()
            self._lists.append((tag, []))
        elif tag == "li" and self._lists:
            self._flush()
            self._lists[-1][1].append([])
            self._in_li = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("p", "h3", "h4", "blockquote"):
            self._flush()
            self._style = _BASE
        elif tag in _INLINE:
            self._buf.append(f"</{_INLINE[tag]}>")
        elif tag == "a":
            self._buf.append("</a>")
        elif tag == "li":
            self._flush()
            self._in_li = False
        elif tag in ("ul", "ol") and self._lists:
            kind, items = self._lists.pop()
            lst = ListFlowable(
                [ListItem(i or [Paragraph("", _BASE)], leftIndent=12) for i in items],  # type: ignore[misc]
                bulletType="1" if kind == "ol" else "bullet",
                start=None if kind == "ol" else "•",
                leftIndent=12,
                bulletFontName="Helvetica",
                bulletFontSize=10,
            )
            self.flow.append(lst)
            self.flow.append(Spacer(1, 4))

    def handle_data(self, data: str) -> None:
        self._buf.append(escape(data))

    def close(self) -> None:
        super().close()
        self._flush()


def html_to_flowables(body_html: str) -> list[Flowable]:
    b = _Builder()
    b.feed(body_html)
    b.close()
    return b.flow


# --- Seitenaufbau ----------------------------------------------------------------------------------------


class _NumberedCanvas(Canvas):
    """Schreibt „Seite x von y“ auf mehrseitige Schreiben."""

    def __init__(self, *args, reference: str = "", watermark: str | None = None, **kwargs) -> None:  # noqa: ANN002, ANN003
        super().__init__(*args, **kwargs)
        self._saved: list[dict] = []
        self._reference = reference
        self._watermark = watermark

    def showPage(self) -> None:  # noqa: N802 – reportlab-API
        self._saved.append(dict(self.__dict__))
        self._startPage()  # type: ignore[attr-defined]

    def save(self) -> None:
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self.setFont("Helvetica", 7.5)
            self.setFillColor(Color(0.3, 0.3, 0.3))
            label = f"Referenz {self._reference}" if self._reference else ""
            if total > 1:
                page_no = self._pageNumber  # type: ignore[attr-defined]
                label = f"{label}   Seite {page_no} von {total}".strip()
            if label:
                self.drawRightString(A4_WIDTH_PT - 20 * mm, 12 * mm, label)
            if self._watermark:
                self.saveState()
                self.setFont("Helvetica-Bold", 54)
                self.setFillColor(Color(0.75, 0.75, 0.75, alpha=0.45))
                self.translate(A4_WIDTH_PT / 2, A4_HEIGHT_PT / 2)
                self.rotate(45)
                self.drawCentredString(0, 0, self._watermark)
                self.restoreState()
            super().showPage()
        super().save()


def _draw_qr(canvas: Canvas, value: str, content: LetterContent, layout: Layout) -> None:
    """QR-Code mit Ruhezone und lesbarer Referenz darunter (§8.1: in Vorschau und Druck lesbar)."""
    size = layout.qr_size * mm
    widget = QrCodeWidget(value, barLevel="M", barBorder=2)
    x1, y1, x2, y2 = widget.getBounds()
    drawing = Drawing(size, size, transform=[size / (x2 - x1), 0, 0, size / (y2 - y1), 0, 0])
    drawing.add(widget)
    left = layout.qr_left * mm
    bottom = A4_HEIGHT_PT - layout.qr_top * mm - size
    renderPDF.draw(drawing, canvas, left, bottom)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(Color(0.2, 0.2, 0.2))
    canvas.drawCentredString(left + size / 2, bottom - 2.5 * mm, content.reference)
    canvas.setFillColor(Color(0, 0, 0))


def _first_page(content: LetterContent, layout: Layout):  # noqa: ANN202
    def draw(canvas: Canvas, _doc: BaseDocTemplate) -> None:
        left = layout.address_left * mm
        top = A4_HEIGHT_PT - layout.address_top * mm
        # Rücksendeangabe (klein) und Anschrift im Fensterbereich (85 × 45 mm)
        small = Paragraph(escape(content.return_line), _SMALL)
        _, h = small.wrap(85 * mm, 10 * mm)
        small.drawOn(canvas, left, top - h)
        y = top - 5 * mm
        for line in content.address_lines:
            p = Paragraph(escape(line), _ADDR)
            _, lh = p.wrap(85 * mm, 20 * mm)
            y -= lh
            p.drawOn(canvas, left, y)
        if content.qr_value:
            _draw_qr(canvas, content.qr_value, content, layout)
        canvas.setFont("Helvetica", 10.5)
        canvas.drawRightString(
            A4_WIDTH_PT - layout.margin_right * mm, A4_HEIGHT_PT - (layout.first_top - 8) * mm, content.date_line
        )

    return draw


def _overlay(content: LetterContent, layout: Layout) -> bytes:
    buf = io.BytesIO()
    width = A4_WIDTH_PT - (layout.margin_left + layout.margin_right) * mm
    first = Frame(
        layout.margin_left * mm,
        layout.first_bottom * mm,
        width,
        A4_HEIGHT_PT - (layout.first_top + layout.first_bottom) * mm,
        id="first",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    later = Frame(
        layout.margin_left * mm,
        layout.follow_bottom * mm,
        width,
        A4_HEIGHT_PT - (layout.follow_top + layout.follow_bottom) * mm,
        id="later",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc = BaseDocTemplate(
        buf,
        pagesize=A4,
        title="Schreiben",
        author="",
        creator="VAMIREO.hr",
        pageTemplates=[
            PageTemplate(id="first", frames=[first], onPage=_first_page(content, layout), autoNextPageTemplate="later"),
            PageTemplate(id="later", frames=[later]),
        ],
    )
    story: list[Flowable] = []
    if content.subject_line:
        story.append(Paragraph(escape(content.subject_line), _SUBJECT))
    story.extend(html_to_flowables(content.body_html))
    doc.build(
        story,
        canvasmaker=lambda *a, **k: _NumberedCanvas(*a, reference=content.reference, watermark=content.watermark, **k),
    )
    return buf.getvalue()


def render(content: LetterContent, layout: Layout, letterhead: bytes | None) -> bytes:
    """Erzeugt das fertige PDF. Ohne Briefpapier entsteht ein schlichtes Schreiben."""
    overlay = PdfReader(io.BytesIO(_overlay(content, layout)))
    writer = PdfWriter()
    background = PdfReader(io.BytesIO(letterhead)) if letterhead else None
    for index, page in enumerate(overlay.pages):
        if background is not None:
            if index == 0:
                bg_index: int | None = 0
            elif layout.follow_page == "seite2" and len(background.pages) > 1:
                bg_index = 1
            elif layout.follow_page in ("seite1", "seite2"):
                bg_index = 0
            else:
                bg_index = None
            if bg_index is not None:
                base = writer.add_blank_page(A4_WIDTH_PT, A4_HEIGHT_PT)
                base.merge_page(background.pages[bg_index])
                base.merge_page(page)
                continue
        writer.add_page(page)
    writer.add_metadata({"/Title": "Schreiben", "/Producer": "VAMIREO.hr"})
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def text_of(pdf: bytes) -> str:
    """Text eines PDFs (für Tests und die Prüfung lesbarer Referenzen)."""
    reader = PdfReader(io.BytesIO(pdf))
    return "\n".join(re.sub(r"[ \t]+", " ", p.extract_text() or "") for p in reader.pages)


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)
