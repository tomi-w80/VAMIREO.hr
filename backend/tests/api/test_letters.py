"""Phase 2: Termine, Textvorlagen, PDF-Schreiben, Serienversand, Rückläufer, Terminänderung.

Abnahmekriterien A07, A08, A09, A11, A13, A17, A25 (Pflichtenheft §11). Alle Personen und Adressen sind
fiktiv. Der Mailserver ist ein lokaler Testserver (aiosmtpd) – eine **Simulation**.
"""

from datetime import date, timedelta
from email import message_from_bytes

import pytest
from sqlalchemy import select

from app.core.time import berlin_today
from app.services import pdfletter
from tests.api.test_mail import configure
from tests.conftest import login, make_user
from tests.health_helpers import API, assign, cases_of, create_employee, create_measure, create_profile, ok
from tests.smtp_server import SmtpTestServer

AMR51 = {
    k: True
    for k in (
        "angebotsgrund",
        "gefaehrdung",
        "nachteilsfreiheit",
        "kostenfreiheit",
        "arbeitszeit",
        "bescheinigung",
        "terminweg",
    )
}


def release_templates(c) -> None:  # noqa: ANN001
    """Fachliche Freigabe aller Standardvorlagen (im Betrieb durch die Personalabteilung)."""
    for t in ok(c.get(f"{API}/lettertemplates")):
        detail = ok(c.get(f"{API}/lettertemplates/{t['id']}"))
        draft = next(v for v in detail["versions"] if v["status"] == "entwurf")
        ok(
            c.post(
                f"{API}/lettertemplates/{t['id']}/versions/{draft['id']}/release",
                json={"version": draft["version"], "checklist": AMR51},
            )
        )


def setup_letters(c) -> dict:  # noqa: ANN001
    ok(
        c.put(
            f"{API}/lettertemplates/settings",
            json={
                "sender_name": "Personalabteilung Beispiel",
                "sender_contact": "personal@example.invalid",
                "response_contact": "Personalabteilung, 00000 000001",
                "response_days": 14,
            },
        )
    )
    release_templates(c)
    return ok(
        c.post(
            f"{API}/catalog/providers",
            json={
                "name": "Arbeitsmedizin Beispiel",
                "phone": "00000 000000",
                "email": "praxis@example.invalid",
                "booking_instructions": "Bitte rufen Sie die Praxis an (Beispiel).",
            },
        ),
        201,
    )


@pytest.fixture
def world(hr, org):  # noqa: ANN001, ANN201
    c = hr.client
    provider = setup_letters(c)
    offer = create_measure(c, "A-01", "angebot", provider["id"])
    duty = create_measure(c, "P-01", "pflicht", provider["id"])
    profile = create_profile(c, "Beispieltätigkeit", [offer["id"], duty["id"]])
    start = berlin_today() + timedelta(days=30)
    people = []
    for i in range(5):
        emp = create_employee(
            c,
            f"7000{i}",
            org["kita"].id,
            start,
            salutation="Frau" if i % 2 else "Herr",
            email=f"person{i}@example.org",
            street=f"Musterweg {i + 1}",
            postal_code="00000",
            city="Beispielstadt",
        )
        assign(c, emp["id"], profile["id"], start)
        people.append(emp)
    return {"c": c, "provider": provider, "offer": offer, "duty": duty, "people": people, "start": start}


def offer_case(c, emp_id: str, measure_id: str) -> dict:  # noqa: ANN001
    return next(x for x in cases_of(c, emp_id) if x["measure_id"] == measure_id)


# --- Vorlagen ------------------------------------------------------------------------------------------------


def test_default_templates_are_drafts_and_amr51_is_confirmed(hr):  # noqa: ANN001
    """§8.4: Standardvorlagen sind Entwürfe; Angebotsvorlagen brauchen die AMR-5.1-Bestätigung (§8.2)."""
    c = hr.client
    items = ok(c.get(f"{API}/lettertemplates"))
    assert {t["kind"] for t in items} == {
        "angebot",
        "pflicht",
        "freiwillig",
        "wunsch",
        "erinnerung",
        "terminaenderung",
        "absage",
    }
    assert all(t["released_number"] is None and t["has_draft"] for t in items)
    angebot = next(t for t in items if t["kind"] == "angebot")
    draft = ok(c.get(f"{API}/lettertemplates/{angebot['id']}"))["versions"][0]
    r = c.post(
        f"{API}/lettertemplates/{angebot['id']}/versions/{draft['id']}/release",
        json={"version": draft["version"], "checklist": {"angebotsgrund": True}},
    )
    assert r.status_code == 400 and r.json()["code"] == "amr51_unconfirmed"
    t = ok(
        c.post(
            f"{API}/lettertemplates/{angebot['id']}/versions/{draft['id']}/release",
            json={"version": draft["version"], "checklist": AMR51},
        )
    )
    assert t["released_number"] == 1 and t["versions"][0]["release_checklist"] == AMR51
    # Freigegebene Fassung ist unveränderlich
    r = c.put(
        f"{API}/lettertemplates/{angebot['id']}/versions/{draft['id']}",
        json={"version": t["versions"][0]["version"], "pdf_body": "<p>x</p>", "email_subject": "x", "email_body": "x"},
    )
    assert r.status_code == 409


def test_template_rejects_unknown_variables_and_scripts(hr):  # noqa: ANN001
    c = hr.client
    t = ok(c.get(f"{API}/lettertemplates"))[0]
    v = ok(c.get(f"{API}/lettertemplates/{t['id']}"))["versions"][0]
    r = c.put(
        f"{API}/lettertemplates/{t['id']}/versions/{v['id']}",
        json={"version": v["version"], "pdf_body": "<p>{{diagnose}}</p>", "email_subject": "a", "email_body": "b"},
    )
    assert r.status_code == 400 and "diagnose" in r.json()["message"]
    saved = ok(
        c.put(
            f"{API}/lettertemplates/{t['id']}/versions/{v['id']}",
            json={
                "version": v["version"],
                "pdf_body": "<p>{{anrede}}</p><script>alert(1)</script>",
                "email_subject": "Betreff",
                "email_body": "{{anrede}}",
            },
        )
    )
    assert "<script" not in saved["versions"][0]["pdf_body"]
    preview = c.post(f"{API}/lettertemplates/preview.pdf", json={"pdf_body": "<p>{{anrede}}</p>"})
    assert preview.status_code == 200 and preview.content.startswith(b"%PDF")
    assert "Erika Beispiel" in pdfletter.text_of(preview.content) or "Beispiel" in pdfletter.text_of(preview.content)


# --- A07 Serienversand -------------------------------------------------------------------------------------


def test_a07_series_to_five_people_separate_pdfs(world, db, tmp_path):  # noqa: ANN001
    """A07: Fünf separat adressierte, personalisierte PDFs; Versandnachweis je Person."""
    from app.models import Letter, Offer
    from app.services.outbox import dispatch_due

    c = world["c"]
    suggestions = ok(c.get(f"{API}/letters/suggestions", params={"days": 365}))
    offer_ids = [s["case_id"] for s in suggestions if s["type"] == "angebot"]
    assert len(offer_ids) == 5
    drafts = ok(c.post(f"{API}/letters/drafts", json={"case_ids": offer_ids}), 201)
    assert len(drafts["letters"]) == 5 and drafts["batch_id"] and not drafts["skipped"]
    # Kein Versand ohne Freigabe: Entwürfe erzeugen keine Nachricht
    from app.models import EmailMessage

    assert db.execute(select(EmailMessage)).first() is None
    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        batch = ok(c.post(f"{API}/letters/batch/release-send", json={"letter_ids": drafts["letters"]}))
        assert all(i["ok"] for i in batch["items"]), batch
        assert dispatch_due(db)["sent"] == 5
        assert len(server.messages) == 5
        recipients = set()
        for m in server.messages:
            mail = message_from_bytes(m.content)
            recipients.add(mail["To"])
            pdfs = [p for p in mail.walk() if p.get_content_type() == "application/pdf"]
            assert len(pdfs) == 1
            text = pdfletter.text_of(pdfs[0].get_payload(decode=True))
            # genau eine Person je PDF
            named = [p for p in world["people"] if p["last_name"] in text]
            assert len(named) == 1 and named[0]["email"] == mail["To"]
            assert "Beispielgefährdung" in text and "§ 5 ArbMedVV" in text
        assert len(recipients) == 5
    db.expire_all()
    letters = list(db.execute(select(Letter)).scalars())
    assert {x.status for x in letters} == {"versandt"}
    offers = list(db.execute(select(Offer).where(Offer.voided_at.is_(None))).scalars())
    assert len(offers) == 5 and {o.channel for o in offers} == {"email"}
    # Teilnahme bleibt offen (A04): kein Fall wird durch Versand erledigt
    for p in world["people"]:
        case = offer_case(c, p["id"], world["offer"]["id"])
        assert case["last_participation_on"] is None and case["open_response"]


# --- A08 Blockade bei fehlenden Angaben --------------------------------------------------------------------


def test_a08_missing_address_blocks_but_handover_possible(world, db):  # noqa: ANN001
    c = world["c"]
    p = world["people"][0]
    emp = ok(c.get(f"{API}/employees/{p['id']}"))
    ok(
        c.put(
            f"{API}/employees/{p['id']}",
            json={
                **{
                    k: emp[k]
                    for k in (
                        "personnel_number",
                        "salutation",
                        "first_name",
                        "last_name",
                        "street",
                        "postal_code",
                        "city",
                        "org_unit_id",
                        "location_id",
                        "employment_start",
                        "employment_end",
                    )
                },
                "email": None,
                "version": emp["version"],
            },
        )
    )
    case = offer_case(c, p["id"], world["offer"]["id"])
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]], "channel": "email"}), 201)["letters"]
    check = ok(c.get(f"{API}/letters/{lid}/check"))
    assert any("E-Mail-Adresse" in x for x in check["problems"])
    r = c.post(f"{API}/letters/{lid}/release")
    assert r.status_code == 400 and r.json()["code"] == "letter_blocked"
    # Serienversand: blockiertes Schreiben bleibt Entwurf, Fehler wird angezeigt
    batch = ok(c.post(f"{API}/letters/batch/release-send", json={"letter_ids": [lid]}))
    assert not batch["items"][0]["ok"] and "E-Mail-Adresse" in batch["items"][0]["message"]
    # Alternative Übergabe: auf Papier umstellen, freigeben, Übergabe erfassen
    letter = ok(c.get(f"{API}/letters/{lid}"))
    ok(c.put(f"{API}/letters/{lid}", json={"version": letter["version"], "channel": "papier"}))
    ok(c.post(f"{API}/letters/{lid}/release"))
    done = ok(c.post(f"{API}/letters/{lid}/handover", json={"on": berlin_today().isoformat(), "how": "persoenlich"}))
    assert done["status"] == "anders_uebermittelt" and done["cases"][0]["offer_id"]


def test_a08_missing_variable_blocks(world):  # noqa: ANN001
    c = world["c"]
    ok(c.put(f"{API}/lettertemplates/settings", json={"sender_name": "Personalabteilung", "response_days": 14}))
    case = offer_case(c, world["people"][1]["id"], world["offer"]["id"])
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]]}), 201)["letters"]
    check = ok(c.get(f"{API}/letters/{lid}/check"))
    assert any("Rückmeldung" in x or "rueckmeldung" in x.lower() for x in check["problems"]), check
    assert c.post(f"{API}/letters/{lid}/release").status_code == 400


# --- A09 Versandfehler und Rückläufer ----------------------------------------------------------------------


def test_a09_failure_keeps_clarification_and_controlled_resend(world, db, tmp_path):  # noqa: ANN001
    from app.models import EmailMessage, Letter, Notification, Offer
    from app.services.outbox import dispatch_due

    c = world["c"]
    case = offer_case(c, world["people"][2]["id"], world["offer"]["id"])
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]]}), 201)["letters"]
    configure(db, None, port=1)  # Mailserver nicht erreichbar
    ok(c.post(f"{API}/letters/{lid}/release"))
    ok(c.post(f"{API}/letters/{lid}/send"))
    # erneutes Senden erzeugt keinen zweiten Auftrag
    ok(c.post(f"{API}/letters/{lid}/send"))
    assert len(db.execute(select(EmailMessage)).all()) == 1
    msg = db.execute(select(EmailMessage)).scalar_one()
    msg.max_attempts = 1
    db.commit()
    dispatch_due(db)
    letter = ok(c.get(f"{API}/letters/{lid}"))
    assert letter["status"] == "versandfehler" and letter["failure_note"]
    assert db.execute(select(Offer)).first() is None  # kein Angebotsnachweis ohne Zustellung
    assert ok(c.get(f"{API}/letters", params={"worklist": "versandklaerung"}))[0]["id"] == lid
    assert db.execute(select(Notification).where(Notification.type == "schreiben_versandfehler")).first()
    # Versand nicht ohne ausdrückliche Aktion: normales Senden ist verweigert
    assert c.post(f"{API}/letters/{lid}/send").status_code == 409
    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        ok(c.post(f"{API}/letters/{lid}/resend"))
        assert dispatch_due(db)["sent"] == 1 and len(server.messages) == 1
    db.expire_all()
    assert db.get(Letter, letter["id"]).status == "versandt"
    # Rückläufer: Klärfall, Angebotsnachweis wird annulliert
    bounced = ok(c.post(f"{API}/letters/{lid}/bounce", json={"note": "Unzustellbar (Beispiel)"}))
    assert bounced["status"] == "versandfehler" and bounced["cases"][0]["offer_id"] is None
    assert all(o.voided_at for o in db.execute(select(Offer)).scalars())


# --- A11 Historisches PDF unverändert ----------------------------------------------------------------------


def test_a11_released_pdf_unchanged_after_template_change(world, db):  # noqa: ANN001
    c = world["c"]
    case = offer_case(c, world["people"][3]["id"], world["offer"]["id"])
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]], "channel": "papier"}), 201)["letters"]
    ok(c.post(f"{API}/letters/{lid}/release"))
    before = c.get(f"{API}/letters/{lid}/pdf").content
    tpl = next(t for t in ok(c.get(f"{API}/lettertemplates")) if t["kind"] == "angebot")
    detail = ok(c.post(f"{API}/lettertemplates/{tpl['id']}/draft"), 201)
    draft = next(v for v in detail["versions"] if v["status"] == "entwurf")
    detail = ok(
        c.put(
            f"{API}/lettertemplates/{tpl['id']}/versions/{draft['id']}",
            json={
                "version": draft["version"],
                "pdf_body": draft["pdf_body"] + "<p>NEUER ABSATZ</p>",
                "email_subject": draft["email_subject"],
                "email_body": draft["email_body"],
            },
        )
    )
    draft = next(v for v in detail["versions"] if v["status"] == "entwurf")
    ok(
        c.post(
            f"{API}/lettertemplates/{tpl['id']}/versions/{draft['id']}/release",
            json={"version": draft["version"], "checklist": AMR51},
        )
    )
    after = c.get(f"{API}/letters/{lid}/pdf").content
    assert before == after and "NEUER ABSATZ" not in pdfletter.text_of(after)
    letter = ok(c.get(f"{API}/letters/{lid}"))
    assert "Fassung 1" in letter["template_label"]
    # Die Vorlage wurde verwendet und kann nicht gelöscht werden (nur die allgemeine – ohnehin geschützt)
    assert c.delete(f"{API}/lettertemplates/{tpl['id']}").status_code == 409


# --- A13 Zwei Anlässe, ein Termin --------------------------------------------------------------------------


def test_a13_two_occasions_one_appointment(world, db):  # noqa: ANN001
    c = world["c"]
    p = world["people"][4]
    case_offer = offer_case(c, p["id"], world["offer"]["id"])
    case_duty = offer_case(c, p["id"], world["duty"]["id"])
    day = berlin_today() + timedelta(days=20)
    a = ok(
        c.post(
            f"{API}/appointments",
            json={
                "provider_id": world["provider"]["id"],
                "day": day.isoformat(),
                "start_time": "09:00",
                "end_time": "09:30",
                "place": "Beispielpraxis, Raum 1",
                "capacity": 4,
            },
        ),
        201,
    )
    drafts = ok(
        c.post(
            f"{API}/letters/drafts",
            json={"case_ids": [case_offer["id"], case_duty["id"]], "appointment_id": a["id"]},
        ),
        201,
    )
    # Pflicht und Angebot werden getrennt angeschrieben (§7), beide mit demselben Termin
    assert len(drafts["letters"]) == 2
    detail = ok(c.get(f"{API}/appointments/{a['id']}"))
    assert detail["assigned"] == 2 and {x["case_id"] for x in detail["assignments"]} == {
        case_offer["id"],
        case_duty["id"],
    }
    # Getrennte Anlassverwaltung: Status je Fall
    ac_duty = next(x for x in detail["assignments"] if x["case_id"] == case_duty["id"])
    ok(c.put(f"{API}/appointments/{a['id']}/cases/{ac_duty['id']}", json={"status": "wahrgenommen"}))
    detail = ok(c.get(f"{API}/appointments/{a['id']}"))
    assert {x["status"] for x in detail["assignments"]} == {"geplant", "wahrgenommen"}
    # Terminstatus ersetzt keine Quittierung
    assert offer_case(c, p["id"], world["duty"]["id"])["last_participation_on"] is None


# --- A17 Absage, A25 Termin hinter Fälligkeit --------------------------------------------------------------


def test_a17_cancelled_appointment_keeps_action_needed(world, db, tmp_path):  # noqa: ANN001
    from app.services.outbox import dispatch_due

    c = world["c"]
    p = world["people"][0]
    case = offer_case(c, p["id"], world["duty"]["id"])
    due_before = case["due_date"]
    day = berlin_today() + timedelta(days=10)
    a = ok(
        c.post(
            f"{API}/appointments",
            json={
                "provider_id": world["provider"]["id"],
                "day": day.isoformat(),
                "start_time": "10:00",
                "place": "Beispielpraxis",
            },
        ),
        201,
    )
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]], "appointment_id": a["id"]}), 201)[
        "letters"
    ]
    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        ok(c.post(f"{API}/letters/batch/release-send", json={"letter_ids": [lid]}))
        dispatch_due(db)
        assert len(server.messages) == 1
    result = ok(c.post(f"{API}/appointments/{a['id']}/cancel", json={"reason": "Praxis geschlossen (Beispiel)"}))
    assert len(result["notices"]) == 1
    notice = ok(c.get(f"{API}/letters/{result['notices'][0]}"))
    assert notice["kind"] == "absage" and notice["supersedes_id"] == lid and notice["appointment_before"]
    check = ok(c.get(f"{API}/letters/{notice['id']}/check"))
    assert not check["problems"], check
    after = offer_case(c, p["id"], world["duty"]["id"])
    assert after["due_date"] == due_before and after["status"] != "beendet"
    listed = ok(c.get(f"{API}/cases", params={"worklist": "termin_erforderlich"}))
    assert case["id"] in {x["id"] for x in listed}


def test_a25_appointment_after_due_date_warns_and_alternative(world):  # noqa: ANN001
    c = world["c"]
    p = world["people"][1]
    case = offer_case(c, p["id"], world["duty"]["id"])
    due = date.fromisoformat(case["due_date"])
    late = ok(
        c.post(
            f"{API}/appointments",
            json={
                "provider_id": world["provider"]["id"],
                "day": (due + timedelta(days=30)).isoformat(),
                "start_time": "08:00",
                "place": "Beispielpraxis",
            },
        ),
        201,
    )
    res = ok(c.post(f"{API}/appointments/{late['id']}/cases", json={"case_ids": [case["id"]]}))
    assert any(w["code"] == "nach_faelligkeit" for w in res["warnings"])
    assert offer_case(c, p["id"], world["duty"]["id"])["due_date"] == case["due_date"]
    assert any(w["code"] == "nach_faelligkeit" for w in ok(c.get(f"{API}/appointments/{late['id']}"))["warnings"])
    # Rechtzeitige Alternative: doppelte aktive Zuordnung wird verhindert, nach Absage möglich
    early = ok(
        c.post(
            f"{API}/appointments",
            json={
                "provider_id": world["provider"]["id"],
                "day": (berlin_today() + timedelta(days=5)).isoformat(),
                "start_time": "08:00",
                "place": "Beispielpraxis",
            },
        ),
        201,
    )
    r = c.post(f"{API}/appointments/{early['id']}/cases", json={"case_ids": [case["id"]]})
    assert r.status_code == 409 and r.json()["code"] == "already_assigned"
    ac = ok(c.get(f"{API}/appointments/{late['id']}"))["assignments"][0]
    ok(c.put(f"{API}/appointments/{late['id']}/cases/{ac['id']}", json={"status": "abgesagt"}))
    res = ok(c.post(f"{API}/appointments/{early['id']}/cases", json={"case_ids": [case["id"]]}))
    assert not any(w["code"] == "nach_faelligkeit" for w in res["warnings"])


def test_appointment_change_creates_change_notice(world, db, tmp_path):  # noqa: ANN001
    from app.services.outbox import dispatch_due

    c = world["c"]
    case = offer_case(c, world["people"][2]["id"], world["duty"]["id"])
    day = berlin_today() + timedelta(days=12)
    body = {
        "provider_id": world["provider"]["id"],
        "day": day.isoformat(),
        "start_time": "11:00",
        "place": "Beispielpraxis",
        "capacity": 1,
    }
    a = ok(c.post(f"{API}/appointments", json=body), 201)
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]], "appointment_id": a["id"]}), 201)[
        "letters"
    ]
    with SmtpTestServer(tmp_path) as server:
        configure(db, server)
        ok(c.post(f"{API}/letters/batch/release-send", json={"letter_ids": [lid]}))
        dispatch_due(db)
    r = c.put(f"{API}/appointments/{a['id']}", json=body | {"start_time": "13:00", "version": a["version"]})
    assert r.status_code == 400  # Grund fehlt
    res = ok(
        c.put(
            f"{API}/appointments/{a['id']}",
            json=body | {"start_time": "13:00", "version": a["version"], "reason": "Praxis verlegt (Beispiel)"},
        )
    )
    notice = ok(c.get(f"{API}/letters/{res['notices'][0]}"))
    assert notice["kind"] == "terminaenderung" and "11:00" in notice["appointment_before"]
    ok(c.post(f"{API}/letters/{notice['id']}/release"))
    text = pdfletter.text_of(c.get(f"{API}/letters/{notice['id']}/pdf").content)
    assert "13:00" in text and "11:00" in text


# --- Berechtigungen ----------------------------------------------------------------------------------------


def test_area_manager_cannot_access_letters_or_templates(world, db, client_factory, org):  # noqa: ANN001
    c = world["c"]
    case = offer_case(c, world["people"][0]["id"], world["offer"]["id"])
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]]}), 201)["letters"]
    make_user(db, "bl.kita", roles=[("bereichsleitung", "org_unit", org["kita"].id)])
    bl = login(client_factory(), "bl.kita").client
    for url in (
        f"{API}/letters",
        f"{API}/letters/{lid}",
        f"{API}/letters/{lid}/pdf",
        f"{API}/lettertemplates",
        f"{API}/letterheads",
        f"{API}/appointments",
    ):
        assert bl.get(url).status_code in (403, 404), url
    make_user(db, "admin.only", roles=[("administrator", "global", None)])
    # Administratoren erhalten keine fachlichen Rechte (Regel 5) – Anmeldung erfordert MFA, daher nur Rollenprüfung
    from app.authz.permissions import BY_KEY  # noqa: F401
    from app.models import Role, RolePermission

    admin_role = db.execute(select(Role).where(Role.key == "administrator")).scalar_one()
    perms = set(
        db.execute(select(RolePermission.permission_key).where(RolePermission.role_id == admin_role.id)).scalars()
    )
    assert not perms & {"letter.manage", "letter.send", "appointment.manage", "lettertemplate.manage"}


def test_mail_log_masks_letters_for_admins(world, db, client_factory):  # noqa: ANN001
    c = world["c"]
    case = offer_case(c, world["people"][0]["id"], world["offer"]["id"])
    (lid,) = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]]}), 201)["letters"]
    ok(c.post(f"{API}/letters/batch/release-send", json={"letter_ids": [lid]}))
    user = make_user(db, "it.admin2", roles=[("administrator", "global", None)], mfa=True)
    admin = login(client_factory(), "it.admin2", totp_secret=user.totp_secret_for_tests).client
    log = ok(admin.get(f"{API}/admin/smtp/log"))
    assert len(log) == 1 and "@" not in log[0]["to_masked"] and not log[0]["can_retry"]
    assert "Vorsorge" not in log[0]["subject"]


def test_notification_mail_preference(hr, db):  # noqa: ANN001
    """TA-M08: Benachrichtigung zusätzlich per E-Mail, je Art an- und abschaltbar."""
    from app.models import EmailMessage, User
    from app.services import notifications

    c = hr.client
    prefs = ok(c.get(f"{API}/notification-mail"))
    assert prefs == [{"type": "schreiben_versandfehler", "label": prefs[0]["label"], "enabled": False}]
    assert c.put(f"{API}/notification-mail", json={"type": "wiedervorlage", "enabled": True}).status_code == 400
    user = db.execute(select(User).where(User.username == "hr.test")).scalar_one()
    user.email = "hanna.test@example.org"
    db.commit()
    notifications.notify(db, user.id, type="schreiben_versandfehler", text="Referenz T-1", link="/x", dedup_key="a")
    db.commit()
    assert db.execute(select(EmailMessage)).first() is None
    ok(c.put(f"{API}/notification-mail", json={"type": "schreiben_versandfehler", "enabled": True}))
    notifications.notify(db, user.id, type="schreiben_versandfehler", text="Referenz T-2", link="/x", dedup_key="b")
    notifications.notify(db, user.id, type="schreiben_versandfehler", text="Referenz T-2", link="/x", dedup_key="b")
    db.commit()
    msgs = list(db.execute(select(EmailMessage)).scalars())
    assert len(msgs) == 1 and msgs[0].audience == "intern" and "T-2" in msgs[0].body_text
