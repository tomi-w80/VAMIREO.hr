"""E-Mail-Versand über die Outbox, Wiederholung, SMTP-Konfiguration (TA-M01–M06, TA-M09).

Der Mailserver ist ein lokaler Testserver (aiosmtpd) mit eigener Test-CA – eine **Simulation**, kein
realer Mailserver des Auftraggebers.
"""

import time

import pytest
from sqlalchemy import select

from tests.conftest import login, make_user
from tests.smtp_server import PASSWORD, USER, SmtpTestServer

SMTP = "/api/internal/v1/admin/smtp"
CONTEXT = {
    "vorname": "Erika",
    "nachname": "Musterfrau",
    "stichtag": "14.12.2026",
    "anzahl_ueberfaellig": "2",
    "anzahl_faellig": "3",
    "anzahl_klaerfaelle": "1",
    "link": "https://hr.example.invalid/",
}


@pytest.fixture
def it_admin(db, client_factory):  # noqa: ANN001, ANN201
    user = make_user(db, "it.admin", roles=[("administrator", "global", None)], mfa=True)
    return login(client_factory(), "it.admin", totp_secret=user.totp_secret_for_tests)


def configure(db, server: SmtpTestServer | None, *, port=None, password=PASSWORD, security="starttls"):  # noqa: ANN001, ANN201
    from app.core.crypto import encrypt_secret
    from app.services import smtp

    cfg = smtp.get_config(db)
    cfg.enabled = True
    cfg.host = "localhost"
    cfg.port = port or (server.port if server else 1)
    cfg.security = security
    cfg.username = USER
    cfg.password_enc = encrypt_secret(password, smtp.password_context())
    cfg.from_address = "personal@example.org"
    cfg.from_name = "Personalabteilung (Test)"
    cfg.ca_certificates_pem = server.ca_pem if server else ""
    cfg.timeout_seconds = 5
    db.commit()
    return cfg


def queue(db, key: str = "k1", to: str = "hanna.test@example.org"):  # noqa: ANN001, ANN201
    from app.services.outbox import queue_mail

    msg_id = queue_mail(db, "wiedervorlage_intern", to, CONTEXT, idempotency_key=key)
    db.commit()
    return msg_id


def test_queue_mail_is_idempotent_and_dispatched(db, tmp_path):  # noqa: ANN001
    """TA-M03/M04: Schnittstelle legt genau einen Auftrag an; der Worker übergibt ihn an SMTP."""
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        start = time.monotonic()
        assert queue(db) is not None
        assert queue(db) is None  # gleicher Schlüssel: kein zweiter Auftrag
        counts = dispatch_due(db)
        assert counts["sent"] == 1 and time.monotonic() - start < 60
        msg = db.execute(select(EmailMessage)).scalar_one()
        assert msg.status == "an_smtp_uebergeben" and msg.handed_over_at is not None
        raw = server.messages[0].content.decode()
        assert msg.message_id_header in raw and "Auto-Submitted: auto-generated" in raw


def test_attachment_is_sent(db, tmp_path):  # noqa: ANN001
    from app.services import templates
    from app.services.outbox import dispatch_due, enqueue

    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        enqueue(
            db,
            idempotency_key="pdf",
            to_address="erika@example.org",
            rendered=templates.render(db, "wiedervorlage_intern", CONTEXT),
            audience="extern",
            attachment=("schreiben.pdf", "application/pdf", b"%PDF-1.4 test"),
        )
        db.commit()
        assert dispatch_due(db)["sent"] == 1
        assert b'filename="schreiben.pdf"' in server.messages[0].content


def test_smtp_outage_retries_then_fails_and_notifies_admin(db, tmp_path):  # noqa: ANN001
    from app.models import EmailMessage, Notification
    from app.services.outbox import dispatch_due

    admin = make_user(db, "mail.admin", roles=[("administrator", "global", None)], mfa=True)
    configure(db, None, port=1)
    queue(db)
    msg = db.execute(select(EmailMessage)).scalar_one()
    msg.max_attempts = 2
    db.commit()
    assert dispatch_due(db)["retry"] == 1
    msg = db.execute(select(EmailMessage)).scalar_one()
    db.refresh(msg)
    msg.next_attempt_at = msg.created_at
    db.commit()
    assert dispatch_due(db)["failed"] == 1
    db.refresh(msg)
    assert msg.status == "fehlgeschlagen" and msg.last_error
    note = db.execute(select(Notification).where(Notification.user_id == admin.id)).scalar_one()
    assert note.type == "versand_fehlgeschlagen" and "@" not in note.text


def test_disabled_smtp_leaves_messages_pending(db):  # noqa: ANN001
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    queue(db)
    assert dispatch_due(db) == {"sent": 0, "retry": 0, "failed": 0}
    msg = db.execute(select(EmailMessage)).scalar_one()
    assert msg.status == "ausstehend" and msg.attempts == 0


def test_tls_certificate_is_verified(db, tmp_path):  # noqa: ANN001
    """Fremde CA: kein Versand, kein Rückfall auf unverschlüsselt."""
    from app.models import EmailMessage
    from app.services.outbox import dispatch_due

    with SmtpTestServer(tmp_path) as server:
        cfg = configure(db, server)
        cfg.ca_certificates_pem = ""
        db.commit()
        queue(db)
        assert dispatch_due(db)["retry"] == 1
        msg = db.execute(select(EmailMessage)).scalar_one()
        assert "Zertifikat" in msg.last_error
        assert server.messages == []


def test_unencrypted_relay_forbids_login(db, tmp_path):  # noqa: ANN001
    from app.services import smtp

    cfg = configure(db, None, security="none_internal_relay")
    with pytest.raises(smtp.SmtpError, match="ohne Verschlüsselung"):
        with SmtpTestServer(tmp_path, starttls=False) as server:
            cfg.port = server.port
            smtp.send(cfg, smtp.OutgoingMail("x@example.org", "Test", "Test", "<a@example.org>"))


def test_smtp_admin_never_returns_password(db, it_admin, tmp_path):  # noqa: ANN001
    """TA-M01/M02: Konfiguration ohne Klartextgeheimnis; Testmail mit verständlichem Ergebnis."""
    from app.models import AuditEntry

    cfg = it_admin.client.get(SMTP).json()
    assert "password" not in cfg and cfg["password_set"] is False
    with SmtpTestServer(tmp_path) as server:
        body = {
            "version": cfg["version"],
            "enabled": True,
            "host": "localhost",
            "port": server.port,
            "security": "starttls",
            "username": USER,
            "password": "Falsches-Passwort-1",
            "from_address": "personal@example.org",
            "from_name": "Personalabteilung (Test)",
            "reply_to": None,
            "ca_certificates_pem": server.ca_pem,
            "timeout_seconds": 5,
            "max_attempts": 6,
        }
        r = it_admin.client.put(SMTP, json=body)
        assert r.status_code == 200, r.text
        saved = r.json()
        assert saved["password_set"] is True and "Falsches-Passwort-1" not in r.text
        test = it_admin.client.post(f"{SMTP}/test", json={"to": "pruefung@example.org"}).json()
        assert test["ok"] is False and "Falsches-Passwort-1" not in test["message"] and "535" in test["message"]
        r = it_admin.client.put(SMTP, json={**body, "password": PASSWORD, "version": saved["version"]})
        test = it_admin.client.post(f"{SMTP}/test", json={"to": "pruefung@example.org"}).json()
        assert test["ok"] is True, test
    logs = " ".join(str(e.details) for e in db.execute(select(AuditEntry)).scalars())
    assert PASSWORD not in logs and "Falsches-Passwort-1" not in logs


def test_smtp_config_requires_system_right(db, hr):  # noqa: ANN001
    assert hr.client.get(SMTP).status_code == 403


def test_template_editing_rules(db, hr):  # noqa: ANN001
    """TA-M05: Platzhalter-Positivliste, Pflichtplatzhalter, Versionierung."""
    catalog = hr.client.get("/api/internal/v1/admin/email-templates").json()
    t = next(t for t in catalog["templates"] if t["key"] == "wiedervorlage_intern")
    url = f"/api/internal/v1/admin/email-templates/{t['id']}"
    r = hr.client.put(url, json={"version": t["version"], "subject": t["subject"], "body_text": "{{geburtsdatum}}"})
    assert r.status_code == 400 and "Unbekannte Platzhalter" in r.json()["message"]
    r = hr.client.put(url, json={"version": t["version"], "subject": t["subject"], "body_text": "Hallo {{vorname}}"})
    assert r.status_code == 400 and "Pflichtplatzhalter" in r.json()["message"]
    body = t["body_text"].replace("Guten Tag", "Hallo")
    r = hr.client.put(url, json={"version": t["version"], "subject": t["subject"], "body_text": body})
    assert r.status_code == 200 and r.json()["version"] == t["version"] + 1
