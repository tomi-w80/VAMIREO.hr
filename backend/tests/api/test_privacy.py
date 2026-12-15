"""Phase 5: Berichte und Exporte, Auszug der Vorsorgekartei, Behördenexport, Lösch- und Aufbewahrungskonzept,
anlassbezogenes Lesen für den Datenschutz (Pflichtenheft §7.1, §9, §10; Abnahmekriterien A10, A12, A28).

Alle Personen, Bereiche und Behörden sind fiktiv.
"""

import csv
import io
import zipfile
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.core.time import berlin_today, utcnow
from app.models import AuditEntry, DeletionLog, Employee, ImportRun, Letter, RecordExtract
from app.services import pdfletter, retention
from tests.api.test_planning import Y, _add, _approve_both, _day_item, _plan, plan_world  # noqa: F401
from tests.conftest import login, make_user
from tests.health_helpers import API, assign, cases_of, create_employee, create_measure, create_profile, ok

PRIV = f"{API}/privacy"
REPORTS = f"{API}/reports"
EMPS = f"{API}/employees"
CASES = f"{API}/cases"


# --------------------------------------------------------------------------- Hilfen


@pytest.fixture
def world(hr, org, db, client_factory):  # noqa: ANN001, ANN201
    c = hr.client
    duty = create_measure(c, "P-DS", "pflicht")
    offer = create_measure(c, "A-DS", "angebot", repeat_months=36)
    profile = create_profile(c, "Datenschutztätigkeit", [duty["id"], offer["id"]])
    start = berlin_today() - timedelta(days=900)
    emp = create_employee(c, "95001", org["kita"].id, start)
    other = create_employee(c, "95002", org["metall"].id, start)
    for e in (emp, other):
        assign(c, e["id"], profile["id"], start)
    make_user(db, "ds.test", roles=[("datenschutz", "global", None)])
    make_user(db, "bl.kita", roles=[("bereichsleitung", "org_unit", org["kita"].id)])
    return {
        "c": c,
        "org": org,
        "duty": duty,
        "offer": offer,
        "profile": profile,
        "emp": emp,
        "other": other,
        "ds": login(client_factory(), "ds.test").client,
        "bl": login(client_factory(), "bl.kita").client,
    }


def _case(c, emp_id: str, measure_id: str) -> dict:  # noqa: ANN001
    return next(x for x in cases_of(c, emp_id) if x["measure_id"] == measure_id)


def _decline_offer(w) -> None:  # noqa: ANN001
    c = w["c"]
    case = _case(c, w["emp"]["id"], w["offer"]["id"])
    detail = ok(
        c.post(f"{CASES}/{case['id']}/offers", json={"offered_on": berlin_today().isoformat(), "channel": "papier"}),
        201,
    )
    ok(c.post(f"{CASES}/{case['id']}/offers/{detail['offers'][0]['id']}/response", json={"response": "abgelehnt"}))


def _leave(c, emp_id: str, days_ago: int) -> dict:  # noqa: ANN001
    emp = ok(c.get(f"{EMPS}/{emp_id}"))
    body = {k: emp[k] for k in ("personnel_number", "first_name", "last_name", "email", "org_unit_id")}
    body |= {
        "version": emp["version"],
        "employment_start": emp["employment_start"],
        "employment_end": (berlin_today() - timedelta(days=days_ago)).isoformat(),
    }
    return ok(c.put(f"{EMPS}/{emp_id}", json=body))


def _set_rule(w, category: str, months: int) -> None:  # noqa: ANN001
    rules = {r["category"]: r for r in ok(w["c"].get(f"{PRIV}/retention"))["rules"]}
    out = ok(
        w["c"].put(
            f"{PRIV}/retention/{category}",
            json={"months": months, "basis": "Beispielregel (fiktiv)", "version": rules[category]["version"]},
        )
    )
    rule = next(r for r in out["rules"] if r["category"] == category)
    assert rule["status"] == "entwurf"
    ok(w["ds"].post(f"{PRIV}/retention/{category}/release", json={"version": rule["version"]}))


def _checks(review: dict) -> dict[str, bool]:
    return {c["key"]: c["ok"] for c in review["checks"]}


def _actions(db, action: str) -> list[AuditEntry]:  # noqa: ANN001
    db.expire_all()
    return list(db.execute(select(AuditEntry).where(AuditEntry.action == action)).scalars())


# --------------------------------------------------------------------------- A12 Auszug und Löschprozess


@pytest.mark.at("A12")
def test_a12_extract_review_and_deletion(world, db):  # noqa: ANN001
    c, emp = world["c"], world["emp"]
    _decline_offer(world)
    _leave(c, emp["id"], 400)

    # Ohne freigegebene Regel, ohne Auszug: keine Löschung
    review = ok(c.get(f"{PRIV}/deletions/{emp['id']}"))
    checks = _checks(review)
    assert checks["beendet"] and not checks["regel"] and not checks["auszug"] and not review["ready"]

    # Regel: Vier-Augen-Prinzip – wer ändert, gibt nicht frei
    rules = {r["category"]: r for r in ok(c.get(f"{PRIV}/retention"))["rules"]}
    out = ok(
        c.put(f"{PRIV}/retention/kartei", json={"months": 12, "basis": "fiktiv", "version": rules["kartei"]["version"]})
    )
    rule = next(r for r in out["rules"] if r["category"] == "kartei")
    r = c.post(f"{PRIV}/retention/kartei/release", json={"version": rule["version"]})
    assert r.status_code == 403  # Personalabteilung hat kein Freigaberecht
    ok(world["ds"].post(f"{PRIV}/retention/kartei/release", json={"version": rule["version"]}))

    # Auszug als PDF – mit Rückmeldungen, protokolliert, Prüfsumme gespeichert
    r = c.post(f"{PRIV}/employees/{emp['id']}/extracts", json={"kind": "auszug"})
    assert r.status_code == 201, r.text
    assert r.headers["content-type"] == "application/pdf" and "attachment" in r.headers["content-disposition"]
    text = pdfletter.text_of(r.content)
    assert "Vorsorgekartei" in text and emp["last_name"] in text and "abgelehnt" in text
    extracts = ok(c.get(f"{PRIV}/employees/{emp['id']}/extracts"))
    assert len(extracts) == 1 and extracts[0]["kind"] == "auszug" and len(extracts[0]["sha256"]) == 64
    assert _actions(db, "record.auszug")

    # Löschsperre blockiert
    review = ok(
        c.post(
            f"{PRIV}/deletions/{emp['id']}/holds",
            json={
                "reason": "Laufendes Verfahren (fiktiv)",
                "review_on": (berlin_today() + timedelta(days=30)).isoformat(),
            },
        ),
        201,
    )
    assert not _checks(review)["sperre"] and not review["ready"]
    r = c.post(f"{PRIV}/deletions/{emp['id']}/execute", json={"confirm": emp["personnel_number"]})
    assert r.status_code == 409 and r.json()["code"] == "review_failed"
    review = ok(c.post(f"{PRIV}/holds/{review['holds'][0]['id']}/release", json={"reason": "Verfahren beendet"}))
    assert review["ready"], review

    due = ok(c.get(f"{PRIV}/deletions", params={"due_only": True}))
    assert [x["employee_id"] for x in due] == [emp["id"]]

    # Falsche Bestätigung
    r = c.post(f"{PRIV}/deletions/{emp['id']}/execute", json={"confirm": "00000"})
    assert r.status_code in (400, 409)
    db.expire_all()
    assert db.get(Employee, emp["id"]) is not None

    entry = ok(c.post(f"{PRIV}/deletions/{emp['id']}/execute", json={"confirm": emp["personnel_number"]}))
    assert entry["kind"] == "kartei" and entry["items"]["anlaesse"] == 2 and entry["items"]["angebote"] == 1
    db.expire_all()
    assert db.get(Employee, emp["id"]) is None
    assert db.execute(select(RecordExtract)).first() is None
    # Löschprotokoll ohne Namen und ohne Personalnummer
    log = db.execute(select(DeletionLog)).scalar_one()
    dumped = str(log.items) + str(log.rule)
    assert emp["last_name"] not in dumped and emp["personnel_number"] not in dumped
    assert c.get(f"{EMPS}/{emp['id']}").status_code == 404
    assert _actions(db, "record.deleted")
    # Wiederherstellungsjournal außerhalb der Datenbanksicherung
    assert emp["id"] in {x["employee_id"] for x in retention.read_journal()}
    # Datenschutz sieht das Löschprotokoll, aber keine Namen
    logs = ok(world["ds"].get(f"{PRIV}/deletion-log"))
    assert logs and logs[0]["employee_id"] == emp["id"]


def test_deletion_blocked_by_subsequent_care_and_scope(world, db, client_factory):  # noqa: ANN001
    c = world["c"]
    sub = create_measure(c, "P-NG", "pflicht", subsequent=True)
    prof = create_profile(c, "Nachgehend", [sub["id"]])
    start = berlin_today() - timedelta(days=900)
    emp = create_employee(c, "95003", world["org"]["kita"].id, start)
    assign(c, emp["id"], prof["id"], start)
    _leave(c, emp["id"], 400)
    _set_rule(world, "kartei", 12)
    ok(
        c.post(
            f"{PRIV}/employees/{emp['id']}/extracts", json={"kind": "verzicht", "note": "Verzicht erklärt (fiktiv)"}
        ),
        201,
    )
    review = ok(c.get(f"{PRIV}/deletions/{emp['id']}"))
    checks = _checks(review)
    assert checks["auszug"] and not checks["nachgehend"] and not review["ready"]
    # Nach dem Beenden des Anlasses durch HR ist der Weg frei
    (case,) = cases_of(c, emp["id"])
    ok(c.post(f"{CASES}/{case['id']}/end", json={"reason": "Nachgehende Vorsorge abgeschlossen"}))
    assert ok(c.get(f"{PRIV}/deletions/{emp['id']}"))["ready"]

    # Verzicht ohne Vermerk wird abgewiesen
    r = c.post(f"{PRIV}/employees/{world['other']['id']}/extracts", json={"kind": "verzicht"})
    assert r.status_code == 400

    # Andere Rollen: kein Zugriff
    for client in (world["bl"], world["ds"]):
        assert client.get(f"{PRIV}/deletions/{emp['id']}").status_code == 403
        assert client.post(f"{PRIV}/employees/{emp['id']}/extracts", json={"kind": "auszug"}).status_code == 403
    # Personalabteilung mit Geltungsbereich Werkstatt sieht Kita-Person nicht
    make_user(db, "hr.metall", roles=[("personalabteilung", "org_unit", world["org"]["metall"].id)])
    scoped = login(client_factory(), "hr.metall").client
    assert scoped.get(f"{PRIV}/deletions/{emp['id']}").status_code == 404
    assert emp["id"] not in {x["employee_id"] for x in ok(scoped.get(f"{PRIV}/deletions"))}


def test_authority_export_without_responses(world, db, client_factory):  # noqa: ANN001
    c, emp = world["c"], world["emp"]
    _decline_offer(world)
    r = c.post(f"{PRIV}/employees/{emp['id']}/extracts", json={"kind": "behoerde"})
    assert r.status_code == 400
    body = {"kind": "behoerde", "authority": "Gewerbeaufsicht Beispiel", "reference": "AZ 1/2026 (fiktiv)"}
    r = c.post(f"{PRIV}/employees/{emp['id']}/extracts", json=body)
    assert r.status_code == 201, r.text
    text = pdfletter.text_of(r.content)
    assert "Gewerbeaufsicht Beispiel" in text and "AZ 1/2026" in text
    assert "abgelehnt" not in text and "Rückmeldung" not in text
    # Bereichs-Personalabteilung: Behördenexport nur im eigenen Geltungsbereich
    make_user(db, "hr.kita", roles=[("personalabteilung", "org_unit", world["org"]["kita"].id)])
    scoped = login(client_factory(), "hr.kita").client
    assert scoped.post(f"{PRIV}/employees/{world['other']['id']}/extracts", json=body).status_code == 404
    assert scoped.post(f"{PRIV}/employees/{emp['id']}/extracts", json=body).status_code == 201
    assert scoped.post(f"{PRIV}/employees/{emp['id']}/extracts", json={"kind": "auszug"}).status_code == 201


def test_rule_validation(world):  # noqa: ANN001
    c = world["c"]
    rules = {r["category"]: r for r in ok(c.get(f"{PRIV}/retention"))["rules"]}
    assert set(rules) == {"kartei", "schreiben", "versandnachweise", "bescheinigungen", "importprotokolle"}
    assert all(r["status"] == "entwurf" for r in rules.values())
    # Versandnachweise nicht kürzer als Schreiben
    r = c.put(
        f"{PRIV}/retention/versandnachweise",
        json={"months": 1, "basis": "x", "version": rules["versandnachweise"]["version"]},
    )
    assert r.status_code == 400
    # Veraltete Version
    r = c.put(f"{PRIV}/retention/kartei", json={"months": 5, "basis": "x", "version": rules["kartei"]["version"] + 7})
    assert r.status_code == 409


def test_daily_run_respects_released_rules(world, db):  # noqa: ANN001
    from tests.api.test_letters import setup_letters

    c = world["c"]
    provider = setup_letters(c)
    measure = create_measure(c, "P-BR", "pflicht", provider["id"])
    profile = create_profile(c, "Brieftätigkeit", [measure["id"]])
    start = berlin_today() + timedelta(days=30)
    emp = create_employee(
        c, "95010", world["org"]["kita"].id, start, street="Musterweg 1", postal_code="00000", city="Beispielstadt"
    )
    assign(c, emp["id"], profile["id"], start)
    case = _case(c, emp["id"], measure["id"])
    drafts = ok(c.post(f"{API}/letters/drafts", json={"case_ids": [case["id"]], "channel": "papier"}), 201)
    (lid,) = drafts["letters"]
    ok(c.post(f"{API}/letters/{lid}/release"))
    ok(c.post(f"{API}/letters/{lid}/handover", json={"on": berlin_today().isoformat(), "how": "persoenlich"}))
    old = utcnow() - timedelta(days=800)
    db.execute(update(Letter).values(created_at=old, released_at=old, sent_at=old))
    db.add(ImportRun(created_at=old))
    db.commit()

    # Entwürfe der Regeln: nichts passiert
    assert sum(retention.run_daily(db).values()) == 0
    db.expire_all()
    assert db.get(Letter, lid).pdf_data

    _set_rule(world, "schreiben", 12)
    _set_rule(world, "importprotokolle", 3)
    counts = retention.run_daily(db)
    assert counts["schreiben"] == 1 and counts["importprotokolle"] == 1
    db.expire_all()
    letter = db.get(Letter, lid)
    assert letter.pdf_data is None and letter.content_removed_at is not None
    assert c.get(f"{API}/letters/{lid}/pdf").status_code in (404, 409)
    assert db.execute(select(ImportRun)).first() is None

    _set_rule(world, "versandnachweise", 24)
    assert retention.run_daily(db)["versandnachweise"] == 1
    db.expire_all()
    assert db.get(Letter, lid) is None
    assert db.execute(select(DeletionLog).where(DeletionLog.kind == "versandnachweise")).first()


def test_reapply_journal_after_restore(world, db):  # noqa: ANN001
    c, emp = world["c"], world["emp"]
    _leave(c, emp["id"], 400)
    _set_rule(world, "kartei", 12)
    ok(c.post(f"{PRIV}/employees/{emp['id']}/extracts", json={"kind": "verzicht", "note": "fiktiv"}), 201)
    ok(c.post(f"{PRIV}/deletions/{emp['id']}/execute", json={"confirm": emp["personnel_number"]}))
    assert retention.reapply_journal(db) == 0  # nichts mehr vorhanden


# --------------------------------------------------------------------------- Berichte (A10 Export)


@pytest.mark.at("A10")
def test_reports_formats_and_audit(world, db):  # noqa: ANN001
    c = world["c"]
    # Formelzeichen am Namensanfang darf in Tabellen nicht als Formel wirken
    evil = create_employee(
        c, "95009", world["org"]["kita"].id, berlin_today() - timedelta(days=900), first_name="=SUMME(A1)"
    )
    assign(c, evil["id"], world["profile"]["id"], berlin_today() - timedelta(days=900))
    keys = {r["key"] for r in ok(c.get(REPORTS))}
    assert {"pflicht_offen", "angebot_offen", "angebot_stand", "termine", "bereich"} <= keys
    preview = ok(c.get(f"{REPORTS}/pflicht_offen", params={"days": 365}))
    assert preview["tables"] and preview["tables"][0]["rows"]

    r = c.get(f"{REPORTS}/pflicht_offen", params={"days": 365, "format": "csv"})
    assert r.status_code == 200 and r.content.startswith(b"\xef\xbb\xbf")
    assert "attachment" in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    assert r.headers["content-disposition"].isascii() and "ueberfaellige" in r.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig")), delimiter=";"))
    flat = [cell for row in rows for cell in row]
    assert any(x.startswith("'=SUMME") for x in flat) and not any(x.startswith("=") for x in flat)

    r = c.get(f"{REPORTS}/pflicht_offen", params={"days": 365, "format": "xlsx"})
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert "xl/workbook.xml" in z.namelist()
        sheets = [n for n in z.namelist() if n.startswith("xl/worksheets/")]
        assert len(sheets) >= 2
        assert "=SUMME" not in "".join(z.read(n).decode() for n in sheets).replace("'=SUMME", "")
    r = c.get(f"{REPORTS}/pflicht_offen", params={"days": 365, "format": "pdf"})
    assert r.content.startswith(b"%PDF") and "Vertraulich" in pdfletter.text_of(r.content)

    exported = _actions(db, "report.exported")
    assert {e.details["format"] for e in exported} == {"csv", "xlsx", "pdf"}
    assert all(e.details["personal"] for e in exported)
    assert not any(world["emp"]["last_name"] in str(e.details) for e in exported)
    # Die Vorschau ist kein Export
    assert len(exported) == 3


def test_offer_status_report_has_no_responses(world):  # noqa: ANN001
    _decline_offer(world)
    doc = ok(world["c"].get(f"{REPORTS}/angebot_stand"))
    dumped = str(doc)
    assert "abgelehnt" not in dumped and world["emp"]["last_name"] not in dumped
    assert any("Personenbezug" in line for line in doc["lines"])


def test_area_manager_only_area_report_in_own_unit(world, admin):  # noqa: ANN001
    bl = world["bl"]
    assert {r["key"] for r in ok(bl.get(REPORTS))} == {"bereich"}
    doc = ok(bl.get(f"{REPORTS}/bereich"))
    dumped = str(doc)
    assert "Kita Sonnenschein" in dumped and "Werkstatt Metall" not in dumped
    assert world["emp"]["last_name"] not in dumped
    for key in ("pflicht_offen", "angebot_offen", "angebot_stand"):
        assert bl.get(f"{REPORTS}/{key}").status_code == 403
    # Administratoren erhalten keine fachlichen Berichte
    assert ok(admin.client.get(REPORTS)) == []
    assert admin.client.get(f"{REPORTS}/bereich").status_code == 403
    assert admin.client.get(f"{PRIV}/deletion-log").status_code == 403
    assert admin.client.get(f"{PRIV}/inspections").status_code == 403
    assert world["c"].get(f"{REPORTS}/unbekannt").status_code == 400


# --------------------------------------------------------------------------- Prüfeinsicht Datenschutz


def test_privacy_inspection_is_logged(world, db):  # noqa: ANN001
    ds, emp = world["ds"], world["emp"]
    assert ds.get(f"{CASES}/{_case(world['c'], emp['id'], world['duty']['id'])['id']}").status_code == 403
    r = ds.post(f"{PRIV}/inspections", json={"personnel_number": "95001", "reason": "kurz"})
    assert r.status_code == 400 and "reason" in r.json()["field_errors"]
    r = ds.post(f"{PRIV}/inspections", json={"personnel_number": "00000", "reason": "Auskunftsersuchen (fiktiv)"})
    assert r.status_code == 400 and "personnel_number" in r.json()["field_errors"]
    res = ok(
        ds.post(
            f"{PRIV}/inspections",
            json={"personnel_number": "95001", "reason": "Auskunftsersuchen (fiktiv)", "reference": "DS-1"},
        ),
        201,
    )
    assert res["record"]["title"] == "Prüfeinsicht in die Vorsorgekartei"
    assert emp["last_name"] in str(res["record"])
    assert _actions(db, "privacy.inspected")
    log = ok(world["c"].get(f"{PRIV}/inspections"))
    assert len(log) == 1 and log[0]["reason"] == "Auskunftsersuchen (fiktiv)" and log[0]["employee_id"] == emp["id"]
    assert emp["last_name"] not in str(log)
    # Keine Prüfeinsicht für die Personalabteilung (eigener Zugang über die Kartei)
    assert (
        world["c"].post(f"{PRIV}/inspections", json={"personnel_number": "95001", "reason": "Test fiktiv"}).status_code
        == 403
    )


# --------------------------------------------------------------------------- A28 Export des Jahresplans


@pytest.mark.at("A28")
def test_a28_plan_export_released_stand(plan_world):  # noqa: ANN001, F811
    w = plan_world
    plan = _plan(w)
    _add(w, plan, _day_item(w, 3, 10))
    url = f"{API}/plans/{plan['id']}/export"
    # Noch nicht freigegeben: kein Export des freigegebenen Stands
    assert w["as"].get(url, params={"format": "pdf"}).status_code == 409
    ok(w["c"].post(f"{API}/plans/{plan['id']}/review/start"))
    _approve_both(w, plan)
    ok(w["c"].post(f"{API}/plans/{plan['id']}/release"))
    # Änderung nach Freigabe: erscheint nur im aktuellen Stand
    _add(w, plan, _day_item(w, 9, 15, place="Nachtrag Raum 9"))

    r = w["as"].get(url, params={"format": "pdf"})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    text = " ".join(pdfletter.text_of(r.content).split())  # Zeilenumbrüche in Tabellenzellen
    assert "Standort Nord, Raum 1" in text and "Nachtrag Raum 9" not in text and "Vertraulich" not in text
    assert w["as"].get(url, params={"format": "pdf", "stand": "aktuell"}).status_code == 403
    assert w["arzt"].get(url, params={"format": "xlsx"}).status_code == 200
    assert w["bl"].get(url, params={"format": "csv"}).status_code == 403

    r = w["c"].get(url, params={"format": "csv", "stand": "aktuell"})
    assert r.status_code == 200 and "Nachtrag Raum 9" in r.content.decode("utf-8-sig")
    assert f"{Y}" in r.headers["content-disposition"] or "Jahresplan" in r.headers["content-disposition"]
