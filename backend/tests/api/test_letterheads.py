"""Briefpapier: Upload mit Virenprüfung (TA-X02), Format- und Layoutprüfung, Auswahl (Pflichtenheft §8.1).

Die Virenprüfung läuft gegen einen lokalen ClamAV-Container; ohne ihn werden die Tests übersprungen,
außer HR_TEST_REQUIRE_CLAMAV=1 (CI). Die EICAR-Datei ist die Standard-Testsignatur, keine Schadsoftware.
"""

import io
import os

import pytest
from reportlab.pdfgen.canvas import Canvas

from app.services import clamav, pdfletter
from tests.health_helpers import API, ok

EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


def _clamav_available() -> bool:
    try:
        return clamav.ping()
    except Exception:  # noqa: BLE001
        return False


requires_clamav = pytest.mark.skipif(
    not os.environ.get("HR_TEST_REQUIRE_CLAMAV") and not _clamav_available(),
    reason="ClamAV nicht erreichbar (HR_TEST_CLAMAV_HOST/PORT)",
)


def letterhead_pdf(pages: int = 2) -> bytes:
    buf = io.BytesIO()
    c = Canvas(buf)
    for i in range(pages):
        c.setFont("Helvetica", 9)
        c.drawString(400, 800, f"Briefkopf Beispiel – Seite {i + 1}")
        c.drawString(60, 30, "Fußzeile Beispiel gGmbH · Musterstraße 1 · 00000 Beispielstadt")
        c.showPage()
    c.save()
    return buf.getvalue()


def upload(c, data: bytes, name: str = "Briefpapier Beispiel"):  # noqa: ANN001, ANN201
    return c.post(f"{API}/letterheads", data={"name": name}, files={"file": ("bp.pdf", data, "application/pdf")})


@requires_clamav
def test_upload_preview_and_layout(hr):  # noqa: ANN001
    c = hr.client
    lh = ok(upload(c, letterhead_pdf()), 201)
    assert lh["page_count"] == 2 and lh["follow_page"] == "seite2" and len(lh["sha256"]) == 64
    preview = c.get(f"{API}/letterheads/{lh['id']}/preview.pdf")
    assert preview.status_code == 200 and pdfletter.page_count(preview.content) >= 2
    text = pdfletter.text_of(preview.content)
    assert "Briefkopf Beispiel" in text and "VORSCHAU" in text and "Seite 1 von" in text
    body = {
        k: lh[k]
        for k in (
            "version",
            "name",
            "valid_from",
            "valid_until",
            "org_unit_id",
            "location_id",
            "address_left",
            "address_top",
            "margin_left",
            "margin_right",
            "first_top",
            "first_bottom",
            "follow_top",
            "follow_bottom",
            "follow_page",
            "active",
        )
    }
    r = c.put(f"{API}/letterheads/{lh['id']}", json=body | {"address_top": 5})
    assert r.status_code == 400
    ok(c.put(f"{API}/letterheads/{lh['id']}", json=body | {"address_top": 50}))


@requires_clamav
def test_eicar_is_rejected_and_not_stored(hr, db):  # noqa: ANN001
    from sqlalchemy import select

    from app.models import AuditEntry, Letterhead

    r = upload(hr.client, EICAR)
    assert r.status_code == 400 and r.json()["code"] == "infected"
    assert db.execute(select(Letterhead)).first() is None
    assert db.execute(select(AuditEntry).where(AuditEntry.action == "letterhead.rejected")).first()


@requires_clamav
def test_invalid_pdfs_are_rejected(hr):  # noqa: ANN001
    c = hr.client
    assert upload(c, b"kein PDF").json()["code"] == "invalid_file"
    assert upload(c, letterhead_pdf(3)).json()["code"] == "invalid_file"


def test_scanner_unavailable_blocks_upload(hr, monkeypatch):  # noqa: ANN001
    def down(_data: bytes):  # noqa: ANN202
        raise clamav.ScannerUnavailable("test")

    monkeypatch.setattr(clamav, "scan_bytes", down)
    r = upload(hr.client, letterhead_pdf())
    assert r.status_code == 503 and r.json()["code"] == "scanner_unavailable"
