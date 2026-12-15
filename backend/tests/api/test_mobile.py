"""Phase 3: QR-Code, mobile Quittierung, Bescheinigungs-Upload (Pflichtenheft §7.2, §9).

Abnahmekriterien A18, A19, A20, A21, A29. Alle Personen, Praxen und Dateien sind fiktiv. Die Virenprüfung
läuft gegen den lokalen ClamAV-Testcontainer; die EICAR-Datei ist die Standard-Testsignatur, keine Schadsoftware.
"""

import io
from datetime import timedelta

import pytest
from PIL import Image
from sqlalchemy import select, update

from app.core.time import berlin_today, utcnow
from app.models import Appointment, AuditEntry, Certificate, Completion, LetterQrCode
from app.services import qrcodes
from tests.api.test_letters import setup_letters
from tests.conftest import login, make_user, set_settings
from tests.health_helpers import API, assign, cases_of, create_employee, create_measure, create_profile, ok

PHYS = f"{API}/physician"


def _pdf() -> bytes:
    from reportlab.pdfgen.canvas import Canvas

    buf = io.BytesIO()
    canvas = Canvas(buf)
    canvas.drawString(100, 750, "Vorsorgebescheinigung (fiktives Beispiel)")
    canvas.save()
    return buf.getvalue()


PDF_BYTES = _pdf()
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@pytest.fixture
def tokens(monkeypatch):  # noqa: ANN001, ANN201
    """Merkt sich die bei der Freigabe erzeugten Codes (im Betrieb stehen sie nur im PDF)."""
    issued: list[str] = []
    real = qrcodes.new_token

    def capture() -> str:
        t = real()
        issued.append(t)
        return t

    monkeypatch.setattr(qrcodes, "new_token", capture)
    return issued


@pytest.fixture
def mobile(hr, org, db, client_factory, tokens):  # noqa: ANN001, ANN201
    c = hr.client
    provider = setup_letters(c)
    other = ok(c.post(f"{API}/catalog/providers", json={"name": "Fremde Praxis Beispiel"}), 201)
    duties = [create_measure(c, f"P-0{i}", "pflicht", provider["id"]) for i in (1, 2, 3)]
    profile = create_profile(c, "Beispieltätigkeit", [m["id"] for m in duties])
    start = berlin_today() + timedelta(days=30)
    emp = create_employee(
        c,
        "80001",
        org["kita"].id,
        start,
        salutation="Frau",
        email="person.mobil@example.org",
        street="Musterweg 1",
        postal_code="00000",
        city="Beispielstadt",
    )
    assign(c, emp["id"], profile["id"], start)
    cases = cases_of(c, emp["id"])
    assert len(cases) == 3
    appt = ok(
        c.post(
            f"{API}/appointments",
            json={
                "provider_id": provider["id"],
                "day": (berlin_today() + timedelta(days=1)).isoformat(),
                "start_time": "09:00",
                "end_time": "10:00",
                "place": "Beispielpraxis, Raum 2",
                "capacity": 5,
            },
        ),
        201,
    )
    drafts = ok(
        c.post(f"{API}/letters/drafts", json={"case_ids": [x["id"] for x in cases], "appointment_id": appt["id"]}),
        201,
    )
    (letter_id,) = drafts["letters"]
    letter = ok(c.post(f"{API}/letters/{letter_id}/release"))
    assert letter["qr"]["status"] == "gueltig" and len(tokens) == 1
    # Termin auf heute legen (Durchführung darf nicht in der Zukunft liegen)
    db.execute(update(Appointment).where(Appointment.id == appt["id"]).values(day=berlin_today()))
    db.commit()

    doc = make_user(db, "arzt.mobil", roles=[("betriebsarzt", "global", None)])
    ok(c.post(f"{API}/catalog/providers/{provider['id']}/members", json={"user_id": str(doc.id)}))
    phys = login(client_factory(), "arzt.mobil")
    return {
        "c": c,
        "phys": phys.client,
        "provider": provider,
        "other": other,
        "emp": emp,
        "cases": cases,
        "letter": letter,
        "token": tokens[0],
        "appt": appt,
    }


def _item(case_id: str, key: str, **extra) -> dict:  # noqa: ANN003
    return {
        "case_id": case_id,
        "performed_on": berlin_today().isoformat(),
        "next_date_mode": "keine_angabe",
        "idempotency_key": key,
        **extra,
    }


def _comps(db, case_id: str) -> list[Completion]:  # noqa: ANN001
    return list(db.execute(select(Completion).where(Completion.case_id == case_id)).scalars())


@pytest.mark.at("A18")
def test_a18_scan_and_confirm_one_occasion(mobile, db):  # noqa: ANN001
    p = mobile["phys"]
    view = ok(p.get(f"{PHYS}/qr/{mobile['token']}"))
    assert view["reference"] == mobile["letter"]["reference"]
    assert view["employee_name"] and view["personnel_number"] == "80001"
    assert view["appointment"]["place"] == "Beispielpraxis, Raum 2" and view["qr_status"] == "gueltig"
    assert len(view["cases"]) == 3
    # Nur erforderliche Angaben: keine Anschrift, keine E-Mail, keine HR-Daten
    assert "email" not in str(view) and "Musterweg" not in str(view)

    target = mobile["cases"][0]["id"]
    nxt = (berlin_today() + timedelta(days=365)).isoformat()
    res = ok(
        p.post(
            f"{PHYS}/qr/{mobile['token']}/confirm",
            json={"items": [_item(target, "scan-0001", next_date_mode="datum", next_date=nxt)]},
        )
    )
    assert res["created"] == [target] and res["already"] == []
    (comp,) = _comps(db, target)
    assert comp.source == "betriebsarzt_mobil" and comp.performed_on == berlin_today()
    assert comp.next_date.isoformat() == nxt and comp.recorded_by is not None
    assert str(comp.letter_id) == mobile["letter"]["id"]
    # Nur der gewählte Fall ist quittiert
    for other in mobile["cases"][1:]:
        assert _comps(db, other["id"]) == []
    # Personalabteilung sieht Herkunft und Bezug zum Schreiben
    case = ok(mobile["c"].get(f"{API}/cases/{target}"))
    assert case["completions"][0]["source"] == "betriebsarzt_mobil"
    assert case["completions"][0]["letter_reference"] == mobile["letter"]["reference"]
    assert db.execute(select(AuditEntry).where(AuditEntry.action == "qr.resolved")).first() is not None


@pytest.mark.at("A18")
def test_mobile_confirmation_rejects_medical_fields(mobile, db):  # noqa: ANN001
    target = mobile["cases"][0]["id"]
    r = mobile["phys"].post(
        f"{PHYS}/qr/{mobile['token']}/confirm",
        json={"items": [_item(target, "scan-0002", befund="unauffällig")]},
    )
    assert r.status_code == 422
    r = mobile["phys"].post(
        f"{PHYS}/qr/{mobile['token']}/confirm",
        json={"items": [_item(target, "scan-0003")], "bemerkung": "Freitext"},
    )
    assert r.status_code == 422
    assert _comps(db, target) == []


@pytest.mark.at("A19")
def test_a19_no_disclosure_without_login_foreign_practice_or_role(mobile, db, client_factory):  # noqa: ANN001
    token = mobile["token"]
    anon = client_factory()
    assert anon.get(f"{PHYS}/qr/{token}").status_code == 401
    assert (
        anon.post(
            f"{PHYS}/qr/{token}/confirm", json={"items": [_item(mobile["cases"][0]["id"], "x-000001")]}
        ).status_code
        == 401
    )
    # Personalabteilung hat kein Betriebsarztrecht
    assert mobile["c"].get(f"{PHYS}/qr/{token}").status_code == 403
    # Betriebsarzt einer fremden Praxis: wie unbekannt
    doc = make_user(db, "arzt.fremd", roles=[("betriebsarzt", "global", None)])
    ok(mobile["c"].post(f"{API}/catalog/providers/{mobile['other']['id']}/members", json={"user_id": str(doc.id)}))
    foreign = login(client_factory(), "arzt.fremd").client
    r = foreign.get(f"{PHYS}/qr/{token}")
    assert r.status_code == 404 and "80001" not in r.text
    r = foreign.post(f"{PHYS}/qr/{token}/confirm", json={"items": [_item(mobile["cases"][0]["id"], "x-000002")]})
    assert r.status_code == 404
    assert foreign.get(f"{PHYS}/letters/{mobile['letter']['reference']}").status_code == 404
    # Unbekannte, manipulierte und Vorschau-Codes
    p = mobile["phys"]
    assert p.get(f"{PHYS}/qr/{qrcodes.new_token()}").status_code == 404
    assert p.get(f"{PHYS}/qr/{qrcodes.PREVIEW_PAYLOAD}").status_code == 404
    assert p.get(f"{PHYS}/qr/{token.lower()}x").status_code == 404
    assert all(_comps(db, x["id"]) == [] for x in mobile["cases"])


@pytest.mark.at("A20")
def test_a20_repeated_scan_and_retry_after_interruption(mobile, db):  # noqa: ANN001
    p, token = mobile["phys"], mobile["token"]
    target = mobile["cases"][1]["id"]
    body = {"items": [_item(target, "scan-retry-1")]}
    first = ok(p.post(f"{PHYS}/qr/{token}/confirm", json=body))
    # Gleiche Anfrage erneut (Antwort ging verloren): kein zweiter Eintrag
    again = ok(p.post(f"{PHYS}/qr/{token}/confirm", json=body))
    assert first["created"] == [target] and again["created"] == [] and again["already"] == [target]
    # Erneuter Scan, neue Anfrage-ID, gleiche Angaben: weiterhin kein Doppelabschluss
    third = ok(p.post(f"{PHYS}/qr/{token}/confirm", json={"items": [_item(target, "scan-retry-2")]}))
    assert third["already"] == [target]
    assert len(_comps(db, target)) == 1
    # Abweichende Angaben am selben Tag: Konflikt statt stillem Überschreiben
    nxt = (berlin_today() + timedelta(days=200)).isoformat()
    r = p.post(
        f"{PHYS}/qr/{token}/confirm",
        json={"items": [_item(target, "scan-retry-3", next_date_mode="datum", next_date=nxt)]},
    )
    assert r.status_code == 409 and r.json()["code"] == "already_confirmed"
    assert len(_comps(db, target)) == 1


@pytest.mark.at("A20")
def test_a20_batch_is_all_or_nothing(mobile, db):  # noqa: ANN001
    p, token = mobile["phys"], mobile["token"]
    a, b = mobile["cases"][0]["id"], mobile["cases"][1]["id"]
    future = (berlin_today() + timedelta(days=3)).isoformat()
    r = p.post(
        f"{PHYS}/qr/{token}/confirm",
        json={"items": [_item(a, "batch-0001"), _item(b, "batch-0002", performed_on=future)]},
    )
    assert r.status_code == 400
    assert _comps(db, a) == [] and _comps(db, b) == []


@pytest.mark.at("A21")
def test_a21_three_occasions_two_done(mobile, db):  # noqa: ANN001
    p, token = mobile["phys"], mobile["token"]
    done = [mobile["cases"][0]["id"], mobile["cases"][2]["id"]]
    open_ = mobile["cases"][1]["id"]
    res = ok(p.post(f"{PHYS}/qr/{token}/confirm", json={"items": [_item(x, f"a21-{x}") for x in done]}))
    assert sorted(res["created"]) == sorted(done)
    c = mobile["c"]
    for x in done:
        case = ok(c.get(f"{API}/cases/{x}"))
        assert [x["performed_on"] for x in case["completions"]] == [berlin_today().isoformat()]
    still = ok(c.get(f"{API}/cases/{open_}"))
    assert still["completions"] == []
    # Getrennte Fristen: der offene Fall behält seine Fälligkeit
    assert still["due_date"] == mobile["cases"][1]["due_date"]
    # Später einzeln quittierbar
    res = ok(p.post(f"{PHYS}/qr/{token}/confirm", json={"items": [_item(open_, "a21-late")]}))
    assert res["created"] == [open_]


@pytest.mark.at("A29")
def test_a29_revoked_code_not_usable_but_search_works(mobile, db):  # noqa: ANN001
    c, p, token = mobile["c"], mobile["phys"], mobile["token"]
    letter = ok(c.post(f"{API}/letters/{mobile['letter']['id']}/qr/revoke", json={"reason": "Schreiben verloren"}))
    assert letter["qr"]["status"] == "gesperrt" and letter["qr"]["revoke_reason"] == "Schreiben verloren"
    r = p.get(f"{PHYS}/qr/{token}")
    assert r.status_code == 410 and r.json()["code"] == "qr_revoked"
    target = mobile["cases"][0]["id"]
    r = p.post(f"{PHYS}/qr/{token}/confirm", json={"items": [_item(target, "a29-0001")]})
    assert r.status_code == 410 and _comps(db, target) == []
    # Autorisierte Suche über die Referenz bleibt möglich
    view = ok(p.get(f"{PHYS}/letters/{mobile['letter']['reference'].lower()}"))
    assert view["qr_status"] == "gesperrt" and len(view["cases"]) == 3
    res = ok(
        p.post(f"{PHYS}/letters/{mobile['letter']['reference']}/confirm", json={"items": [_item(target, "a29-0002")]})
    )
    assert res["created"] == [target]
    assert _comps(db, target)[0].source == "betriebsarzt_mobil"
    # Zweites Sperren: kein gültiger Code mehr
    r = c.post(f"{API}/letters/{mobile['letter']['id']}/qr/revoke", json={"reason": "nochmals"})
    assert r.status_code == 409


@pytest.mark.at("A29")
def test_a29_cancel_and_expiry_block_code(mobile, db):  # noqa: ANN001
    p, token = mobile["phys"], mobile["token"]
    # Abgelaufen: Termin und Ausgabe liegen länger als die Gültigkeit zurück
    set_settings(db, qr_validity_days=7)
    past = berlin_today() - timedelta(days=20)
    db.execute(update(Appointment).where(Appointment.id == mobile["appt"]["id"]).values(day=past))
    db.execute(update(LetterQrCode).values(issued_at=utcnow() - timedelta(days=20)))
    db.commit()
    r = p.get(f"{PHYS}/qr/{token}")
    assert r.status_code == 410 and r.json()["code"] == "qr_expired"
    # Storniert: gesperrt
    ok(mobile["c"].post(f"{API}/letters/{mobile['letter']['id']}/cancel", json={"reason": "Test Stornierung"}))
    qr = db.execute(select(LetterQrCode)).scalar_one()
    db.refresh(qr)
    assert qr.revoked_at is not None and qr.revoke_reason == "Schreiben storniert"
    # Stornierte Schreiben sind auch über die Referenz nicht mehr auffindbar
    assert p.get(f"{PHYS}/letters/{mobile['letter']['reference']}").status_code == 404


def test_code_stores_only_hash(mobile, db):  # noqa: ANN001
    qr = db.execute(select(LetterQrCode)).scalar_one()
    assert qr.token_hash == qrcodes.token_hash(mobile["token"]) and mobile["token"] not in qr.token_hash


def test_physician_appointment_list(mobile, db, client_factory):  # noqa: ANN001
    p = mobile["phys"]
    (a,) = ok(p.get(f"{PHYS}/appointments"))
    assert a["place"] == "Beispielpraxis, Raum 2" and a["provider_name"] == mobile["provider"]["name"]
    (person,) = a["people"]
    assert person["letter_reference"] == mobile["letter"]["reference"] and len(person["cases"]) == 3
    assert ok(p.get(f"{PHYS}/appointments", params={"day": (berlin_today() + timedelta(days=1)).isoformat()})) == []
    doc = make_user(db, "arzt.fremd2", roles=[("betriebsarzt", "global", None)])
    ok(mobile["c"].post(f"{API}/catalog/providers/{mobile['other']['id']}/members", json={"user_id": str(doc.id)}))
    assert ok(login(client_factory(), "arzt.fremd2").client.get(f"{PHYS}/appointments")) == []


# --- Bescheinigungen ----------------------------------------------------------------------------------------


def _confirmed(mobile) -> tuple[str, str]:  # noqa: ANN001
    target = mobile["cases"][0]["id"]
    ok(mobile["phys"].post(f"{PHYS}/qr/{mobile['token']}/confirm", json={"items": [_item(target, "cert-0001")]}))
    case = ok(mobile["c"].get(f"{API}/cases/{target}"))
    return target, case["completions"][0]["id"]


def _jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (120, 80), (200, 210, 220))
    exif = Image.Exif()
    exif[0x010F] = "Beispielhersteller"  # Make
    exif[0x9003] = "2026:01:01 08:00:00"  # DateTimeOriginal
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def test_physician_uploads_photo_exif_removed_hr_views(mobile, db):  # noqa: ANN001
    target, comp_id = _confirmed(mobile)
    raw = _jpeg_with_exif()
    assert b"Beispielhersteller" in raw
    r = mobile["phys"].post(
        f"{PHYS}/cases/{target}/completions/{comp_id}/certificate",
        files={"file": ("foto.jpg", raw, "image/jpeg")},
    )
    out = ok(r, 201)
    assert out["completions"][0]["has_certificate"] is True
    cert = db.execute(select(Certificate)).scalar_one()
    assert cert.uploaded_via == "betriebsarzt" and cert.mime == "image/jpeg"
    case = ok(mobile["c"].get(f"{API}/cases/{target}"))
    comp = case["completions"][0]
    assert comp["certificate_status"] == "vorhanden" and comp["certificate"]["uploaded_via"] == "betriebsarzt"
    # Abruf nur durch HR, ohne Metadaten der Kamera
    f = mobile["c"].get(f"{API}/cases/{target}/completions/{comp_id}/certificate/file")
    assert f.status_code == 200 and f.headers["cache-control"] == "no-store"
    assert b"Beispielhersteller" not in f.content and Image.open(io.BytesIO(f.content)).getexif().get(0x010F) is None
    # Betriebsarzt kann die Datei nicht wieder abrufen
    assert mobile["phys"].get(f"{API}/cases/{target}/completions/{comp_id}/certificate/file").status_code == 403
    # Zweiter Upload: Konflikt
    r = mobile["phys"].post(
        f"{PHYS}/cases/{target}/completions/{comp_id}/certificate",
        files={"file": ("b.pdf", PDF_BYTES, "application/pdf")},
    )
    assert r.status_code == 409
    assert db.execute(select(AuditEntry).where(AuditEntry.action == "certificate.viewed")).first() is not None


def test_infected_and_invalid_files_rejected(mobile, db):  # noqa: ANN001
    target, comp_id = _confirmed(mobile)
    url = f"{API}/cases/{target}/completions/{comp_id}/certificate/file"
    r = mobile["c"].post(url, files={"file": ("eicar.pdf", EICAR, "application/pdf")})
    assert r.status_code == 400 and r.json()["code"] == "infected"
    r = mobile["c"].post(url, files={"file": ("x.txt", b"nur Text", "text/plain")})
    assert r.status_code == 400
    assert db.execute(select(Certificate)).first() is None
    assert db.execute(select(AuditEntry).where(AuditEntry.action == "certificate.rejected")).first() is not None


def test_misfiled_certificate_removed_content_deleted(mobile, db):  # noqa: ANN001
    target, comp_id = _confirmed(mobile)
    c = mobile["c"]
    ok(
        c.post(
            f"{API}/cases/{target}/completions/{comp_id}/certificate/file",
            files={"file": ("b.pdf", PDF_BYTES, "application/pdf")},
        ),
        201,
    )
    # Status „ausstehend“ ist bei hinterlegter Datei nicht direkt setzbar
    r = c.post(f"{API}/cases/{target}/completions/{comp_id}/certificate", json={"status": "ausstehend"})
    assert r.status_code == 409
    assert (
        c.post(f"{API}/cases/{target}/completions/{comp_id}/certificate/remove", json={"reason": "x"}).status_code
        == 422
    )
    case = ok(
        c.post(
            f"{API}/cases/{target}/completions/{comp_id}/certificate/remove",
            json={"reason": "Fehlablage: ärztlicher Befund statt Bescheinigung"},
        )
    )
    comp = case["completions"][0]
    assert comp["certificate"] is None and comp["certificate_status"] == "ausstehend"
    cert = db.execute(select(Certificate)).scalar_one()
    db.refresh(cert)
    assert cert.removed_at is not None and cert.data is None
    assert c.get(f"{API}/cases/{target}/completions/{comp_id}/certificate/file").status_code == 404
    # Danach ist ein neuer Upload möglich
    ok(
        c.post(
            f"{API}/cases/{target}/completions/{comp_id}/certificate/file",
            files={"file": ("b.pdf", PDF_BYTES, "application/pdf")},
        ),
        201,
    )


def test_certificate_requires_permission(mobile, db, client_factory, org):  # noqa: ANN001
    target, comp_id = _confirmed(mobile)
    make_user(db, "leitung.test", roles=[("bereichsleitung", "org_unit", org["kita"].id)])
    lead = login(client_factory(), "leitung.test").client
    url = f"{API}/cases/{target}/completions/{comp_id}/certificate/file"
    assert lead.post(url, files={"file": ("b.pdf", PDF_BYTES, "application/pdf")}).status_code == 403
    assert lead.get(url).status_code == 403
    # Fremder Betriebsarzt: Fall unsichtbar
    doc = make_user(db, "arzt.fremd3", roles=[("betriebsarzt", "global", None)])
    ok(mobile["c"].post(f"{API}/catalog/providers/{mobile['other']['id']}/members", json={"user_id": str(doc.id)}))
    foreign = login(client_factory(), "arzt.fremd3").client
    r = foreign.post(
        f"{PHYS}/cases/{target}/completions/{comp_id}/certificate",
        files={"file": ("b.pdf", PDF_BYTES, "application/pdf")},
    )
    assert r.status_code == 404


def test_preview_pdf_contains_preview_code_only(mobile):  # noqa: ANN001
    """Vorschauen tragen den festen Vorschau-Code; der kann nie quittieren (§7.2 Nr. 8)."""
    r = mobile["c"].get(f"{API}/letters/{mobile['letter']['id']}/pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert (
        mobile["phys"]
        .post(
            f"{PHYS}/qr/{qrcodes.PREVIEW_PAYLOAD}/confirm",
            json={"items": [_item(mobile["cases"][0]["id"], "prev-0001")]},
        )
        .status_code
        == 404
    )
