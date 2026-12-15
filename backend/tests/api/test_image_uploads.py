"""Logo und Profilbilder: Größe, Typprüfung nach Inhalt und Virenprüfung (TA-X02), fail closed.

Die Virenprüfung läuft gegen den lokalen ClamAV-Testcontainer; ohne ihn werden die Tests mit Scanner übersprungen,
außer HR_TEST_REQUIRE_CLAMAV=1 (CI). Die EICAR-Datei ist die Standard-Testsignatur, keine Schadsoftware.
"""

import pytest
from sqlalchemy import select

from app.models import AuditEntry, BrandingAsset, UserAvatar
from app.services import clamav
from tests.api.test_letterheads import EICAR, requires_clamav

ADMIN_API = "/api/internal/v1/admin"
AVATAR = "/api/internal/v1/auth/me/avatar"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _logo(c, data: bytes, name: str = "logo.png", ctype: str = "image/png"):  # noqa: ANN001, ANN202
    return c.put(f"{ADMIN_API}/settings/logo", files={"file": (name, data, ctype)})


def _avatar(c, data: bytes):  # noqa: ANN001, ANN202
    return c.put(AVATAR, files={"file": ("bild.png", data, "image/png")})


def _rejections(db, action: str) -> list[AuditEntry]:  # noqa: ANN001
    return list(db.execute(select(AuditEntry).where(AuditEntry.action == action)).scalars())


@requires_clamav
def test_logo_is_scanned_typed_and_resettable(db, admin, client):  # noqa: ANN001
    r = _logo(admin.client, PNG)
    assert r.status_code == 200, r.text
    brand = client.get("/api/public/v1/branding").json()
    assert brand["logo_custom"] is True
    assert client.get(brand["logo_url"]).content == PNG
    assert _logo(admin.client, b"<svg/>", "x.svg", "image/svg+xml").status_code == 400
    assert _logo(admin.client, b"\x89PNG\r\n\x1a\n" + b"\x00" * 1_000_000).status_code == 400
    assert admin.client.delete(f"{ADMIN_API}/settings/logo").status_code == 200
    assert client.get("/api/public/v1/branding").json()["logo_custom"] is False


@requires_clamav
def test_infected_logo_is_rejected_and_not_stored(db, admin):  # noqa: ANN001
    r = _logo(admin.client, EICAR)
    assert r.status_code == 400 and r.json()["code"] == "infected"
    assert db.get(BrandingAsset, "logo") is None
    entry = _rejections(db, "config.logo.rejected")
    assert len(entry) == 1 and "Eicar" in entry[0].details["signature"]


@requires_clamav
def test_avatar_is_scanned_and_infected_file_is_not_stored(db, hr):  # noqa: ANN001
    assert _avatar(hr.client, PNG).status_code == 200
    assert hr.client.get(AVATAR).content == PNG
    r = _avatar(hr.client, EICAR)
    assert r.status_code == 400 and r.json()["code"] == "infected"
    # Das bisherige Profilbild bleibt unverändert, die verdächtige Datei wird nicht gespeichert
    assert hr.client.get(AVATAR).content == PNG
    assert len(_rejections(db, "user.avatar.rejected")) == 1
    assert _avatar(hr.client, b"GIF89a" + b"\x00" * 32).status_code == 400


@pytest.mark.parametrize("target", ["logo", "avatar"])
def test_upload_fails_closed_without_scanner(db, admin, hr, monkeypatch, target):  # noqa: ANN001
    def unavailable(_data: bytes) -> clamav.ScanResult:
        raise clamav.ScannerUnavailable("ConnectionRefusedError")

    monkeypatch.setattr(clamav, "scan_bytes", unavailable)
    r = _logo(admin.client, PNG) if target == "logo" else _avatar(hr.client, PNG)
    assert r.status_code == 503 and r.json()["code"] == "scanner_unavailable"
    assert db.get(BrandingAsset, "logo") is None
    assert db.execute(select(UserAvatar)).first() is None
