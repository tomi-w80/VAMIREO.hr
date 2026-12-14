"""Vorsorgefälle, Fristen, Angebote, Quittierung, Import und Übersicht (Abnahmekriterien Phase 1).

Ausschließlich fiktive Daten. Kennungen A.. beziehen sich auf §11 des Pflichtenhefts.
"""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.time import berlin_today
from tests.conftest import login, make_user
from tests.health_helpers import (
    API,
    assign,
    build_world,
    cases_of,
    create_employee,
    create_measure,
    create_profile,
    ok,
)

CASES = f"{API}/cases"
EMPS = f"{API}/employees"


@pytest.fixture
def world(hr, org):
    return build_world(hr, org)


def _physician(db, client, world, hr, username="arzt.test"):  # noqa: ANN001, ANN202
    doc = make_user(db, username, roles=[("betriebsarzt", "global", None)])
    ok(hr.client.post(f"{API}/catalog/providers/{world.provider['id']}/members", json={"user_id": str(doc.id)}))
    login(client, username)
    return client


def _detail(c, case_id):  # noqa: ANN001, ANN202
    return ok(c.get(f"{CASES}/{case_id}"))


@pytest.mark.at("A01")
def test_one_case_per_reason_and_profile_measures_create_cases(hr, org, world):
    c = hr.client
    detail = _detail(c, world.case_kita["id"])
    assert detail["origin"] == "profil" and detail["type"] == "pflicht"
    assert detail["phase"] == "erstvorsorge" and detail["light"] in ("gruen", "gelb")
    assert detail["source_profiles"] == ["Beispieltätigkeit"]
    # Zweites Profil mit derselben Maßnahme erzeugt keinen zweiten Fall
    second = create_profile(c, "Zweittätigkeit", [world.measure["id"]], second_months_override=6)
    ok(c.post(f"{EMPS}/{world.emp_kita['id']}/profiles", json={"profile_id": second["id"]}))
    cases = cases_of(c, world.emp_kita["id"])
    assert len(cases) == 1


@pytest.mark.at("A01")
def test_conflicting_rules_use_strictest_and_need_confirmation(hr, org, world):
    c = hr.client
    other = create_profile(c, "Strengeres Profil", [world.measure["id"]], second_months_override=6)
    ok(c.post(f"{EMPS}/{world.emp_kita['id']}/profiles", json={"profile_id": other["id"]}))
    detail = _detail(c, world.case_kita["id"])
    assert detail["second_months"] == 6
    assert detail["conflict"] and detail["conflict_confirmed_at"] is None
    assert detail["light"] == "grau"
    assert world.case_kita["id"] in {x["id"] for x in ok(c.get(CASES, params={"worklist": "konflikte"}))}
    detail = ok(c.post(f"{CASES}/{world.case_kita['id']}/confirm-conflict"))
    assert detail["conflict_confirmed_at"] and detail["light"] != "grau"


@pytest.mark.at("A15")
def test_individual_case_requires_reason(hr, org, world):
    c = hr.client
    wish = create_measure(c, "W-01", "wunsch", world.provider["id"])
    body = {"employee_id": world.emp_kita["id"], "measure_id": wish["id"]}
    r = c.post(CASES, json=body | {"reason": ""})
    assert r.status_code in (400, 422)
    case = ok(c.post(CASES, json=body | {"reason": "Wunsch der beschäftigten Person"}), 201)
    assert case["origin"] == "individuell" and case["reason"] == "Wunsch der beschäftigten Person"
    # Zweiter offener Fall zum selben Anlass ist ausgeschlossen
    assert c.post(CASES, json=body | {"reason": "Nochmals angelegt"}).status_code == 409


@pytest.mark.at("A04")
def test_offer_for_mandatory_care_is_not_participation(hr, world):
    c = hr.client
    today = berlin_today().isoformat()
    detail = ok(c.post(f"{CASES}/{world.case_kita['id']}/offers", json={"offered_on": today, "channel": "email"}), 201)
    assert detail["last_participation_on"] is None
    assert detail["phase"] == "erstvorsorge"
    assert any("Teilnahme noch nicht nachgewiesen" in h for h in detail["hints"])
    future = (berlin_today() + timedelta(days=1)).isoformat()
    r = c.post(f"{CASES}/{world.case_kita['id']}/offers", json={"offered_on": future, "channel": "email"})
    assert r.status_code == 400


@pytest.mark.at("A03")
def test_declined_offer_counts_for_offer_care(hr, org):
    c = hr.client
    m = create_measure(c, "A-02", "angebot", repeat_months=36)
    p = create_profile(c, "Bildschirm", [m["id"]])
    start = berlin_today() - timedelta(days=10)
    emp = create_employee(c, "90010", org["kita"].id, start)
    assign(c, emp["id"], p["id"], start)
    (case,) = cases_of(c, emp["id"])
    day = berlin_today().isoformat()
    detail = ok(c.post(f"{CASES}/{case['id']}/offers", json={"offered_on": day, "channel": "papier"}), 201)
    offer_id = detail["offers"][0]["id"]
    detail = ok(c.post(f"{CASES}/{case['id']}/offers/{offer_id}/response", json={"response": "abgelehnt"}))
    assert detail["phase"] == "zweite"
    assert detail["due_date"] == (start.replace(year=start.year + 1)).isoformat()
    # Kein Ablehnungsgrund speicherbar (§9)
    r = c.post(
        f"{CASES}/{case['id']}/offers/{offer_id}/response", json={"response": "abgelehnt", "grund": "persönlich"}
    )
    assert r.status_code in (400, 422)


def test_open_response_worklist(hr, world):
    c = hr.client
    day = berlin_today().isoformat()
    ok(c.post(f"{CASES}/{world.case_kita['id']}/offers", json={"offered_on": day, "channel": "email"}), 201)
    listed = ok(c.get(CASES, params={"worklist": "offene_rueckmeldung"}))
    assert [x["id"] for x in listed] == [world.case_kita["id"]] and listed[0]["open_response"] is True


@pytest.mark.at("A14")
def test_unknown_history_becomes_clarification(hr, org, world):
    c = hr.client
    start = berlin_today() - timedelta(days=800)
    emp = create_employee(c, "90011", org["metall"].id, start)
    assign(c, emp["id"], world.profile["id"], start)
    (case,) = cases_of(c, emp["id"])
    detail = _detail(c, case["id"])
    assert detail["history"] == "unbekannt" and detail["light"] == "grau" and detail["due_date"] is None
    assert detail["clarifications"]
    assert case["id"] in {x["id"] for x in ok(c.get(CASES, params={"worklist": "klaerfaelle"}))}
    detail = ok(c.post(f"{CASES}/{case['id']}/resolve-history"))
    assert detail["history"] == "geklaert" and detail["light"] == "rot"


@pytest.mark.at("A23")
def test_hr_confirmation_requires_evidence(hr, world):
    c = hr.client
    url = f"{CASES}/{world.case_kita['id']}/completions"
    body = {"performed_on": berlin_today().isoformat(), "next_date_mode": "keine_angabe"}
    r = c.post(url, json=body)
    assert r.status_code == 400 and "evidence_basis" in r.json()["field_errors"]
    detail = ok(c.post(url, json=body | {"evidence_basis": "vorsorgebescheinigung"}), 201)
    comp = detail["completions"][0]
    assert comp["source"] == "hr_nachweis" and comp["certificate_status"] == "vorhanden"
    assert detail["phase"] == "zweite"


@pytest.mark.at("A05")
@pytest.mark.at("A27")
def test_physician_next_date_earlier_wins(db, client, hr, world):
    phys = _physician(db, client, world, hr)
    today = berlin_today()
    nxt = today + timedelta(days=120)
    body = {"performed_on": today.isoformat(), "next_date_mode": "datum", "next_date": nxt.isoformat()}
    ok(phys.post(f"{API}/physician/cases/{world.case_kita['id']}/completions", json=body), 201)
    detail = _detail(hr.client, world.case_kita["id"])
    assert detail["due_date"] == nxt.isoformat()
    assert detail["completions"][0]["source"] == "betriebsarzt_desktop"
    assert detail["completions"][0]["certificate_status"] == "ausstehend"
    assert world.case_kita["id"] in {
        x["id"] for x in ok(hr.client.get(CASES, params={"worklist": "bescheinigung_fehlt"}))
    }


@pytest.mark.at("A20")
@pytest.mark.at("A23")
def test_physician_confirmation_is_idempotent_and_corrections_keep_history(db, client, hr, world):
    phys = _physician(db, client, world, hr)
    url = f"{API}/physician/cases/{world.case_kita['id']}/completions"
    body = {
        "performed_on": berlin_today().isoformat(),
        "next_date_mode": "keine_angabe",
        "idempotency_key": "offline-schluessel-0001",
    }
    first = ok(phys.post(url, json=body | {"idempotency_key": body["idempotency_key"]}, params={"mobile": True}), 201)
    again = phys.post(url, json=body, params={"mobile": True})
    assert again.status_code in (200, 201)
    assert len(again.json()["completions"]) == 1
    comp = first["completions"][0]
    assert comp["source"] == "betriebsarzt_mobil" and comp["own"] is True
    yesterday = (berlin_today() - timedelta(days=1)).isoformat()
    corr = {"reason": "Datum vertauscht", "data": {"performed_on": yesterday, "next_date_mode": "keine_angabe"}}
    detail = ok(phys.post(f"{url}/{comp['id']}/correct", json=corr))
    assert len(detail["completions"]) == 2
    old = next(c for c in detail["completions"] if c["id"] == comp["id"])
    assert old["superseded_at"] is not None
    hr_view = _detail(hr.client, world.case_kita["id"])
    newest = next(c for c in hr_view["completions"] if c["superseded_at"] is None)
    assert newest["performed_on"] == yesterday and newest["correction_reason"] == "Datum vertauscht"


@pytest.mark.at("A23")
def test_physician_cannot_correct_hr_entries_and_no_medical_fields(db, client, hr, world):
    detail = ok(
        hr.client.post(
            f"{CASES}/{world.case_kita['id']}/completions",
            json={
                "performed_on": berlin_today().isoformat(),
                "next_date_mode": "keine_angabe",
                "evidence_basis": "sonstiger_nachweis",
            },
        ),
        201,
    )
    comp_id = detail["completions"][0]["id"]
    phys = _physician(db, client, world, hr)
    r = phys.post(
        f"{API}/physician/cases/{world.case_kita['id']}/completions/{comp_id}/correct",
        json={"reason": "Versuch", "withdraw": True},
    )
    assert r.status_code == 403
    r = phys.post(
        f"{API}/physician/cases/{world.case_kita['id']}/completions",
        json={"performed_on": berlin_today().isoformat(), "next_date_mode": "keine_angabe", "befund": "x"},
    )
    assert r.status_code in (400, 422)


def test_physician_cannot_record_future_or_mobile_hr(db, client, hr, world):
    phys = _physician(db, client, world, hr)
    future = (berlin_today() + timedelta(days=3)).isoformat()
    r = phys.post(
        f"{API}/physician/cases/{world.case_kita['id']}/completions",
        json={"performed_on": future, "next_date_mode": "keine_angabe"},
    )
    assert r.status_code == 400


def test_case_output_contains_no_medical_content(hr, world):
    detail = _detail(hr.client, world.case_kita["id"])
    forbidden = {"diagnosis", "diagnose", "befund", "impfstatus", "decline_reason", "ablehnungsgrund", "notes"}
    assert not forbidden & set(detail)
    for comp in detail["completions"]:
        assert not forbidden & set(comp)


def test_leaving_employee_ends_cases(hr, world):
    c = hr.client
    emp = ok(c.get(f"{EMPS}/{world.emp_kita['id']}"))
    body = {k: emp[k] for k in ("personnel_number", "first_name", "last_name", "email", "org_unit_id")}
    yesterday = berlin_today() - timedelta(days=1)
    body |= {
        "version": emp["version"],
        "employment_start": (yesterday - timedelta(days=30)).isoformat(),
        "employment_end": yesterday.isoformat(),
    }
    updated = ok(c.put(f"{EMPS}/{emp['id']}", json=body))
    assert updated["status"] == "ausgeschieden"
    assert _detail(c, world.case_kita["id"])["status"] == "beendet"


def test_employee_optimistic_locking_and_duplicate_number(hr, org, world):
    c = hr.client
    r = c.post(EMPS, json={"personnel_number": "90001", "first_name": "Doppel", "last_name": "Nummer"})
    assert r.status_code == 400 and "personnel_number" in r.json()["field_errors"]
    emp = ok(c.get(f"{EMPS}/{world.emp_kita['id']}"))
    body = {k: emp[k] for k in ("personnel_number", "first_name", "last_name")} | {"version": emp["version"] - 1}
    assert c.put(f"{EMPS}/{emp['id']}", json=body).status_code == 409


def test_import_preview_and_apply(db, hr, org, world):
    from app.models import Employee

    c = hr.client
    csv_text = (
        "Personalnummer;Vorname;Nachname;Organisationseinheit;Beschäftigungsbeginn;Tätigkeitsprofile\n"
        "90001;Erika;Beispiel90001;Kita Sonnenschein;;\n"
        "90050;Neu;Import;Werkstatt Metall;01.02.2027;Beispieltätigkeit\n"
        "90051;Ohne;Bereich;Gibt es nicht;;\n"
        "90050;Doppelt;Zeile;Werkstatt Metall;;\n"
    )
    files = {"file": ("import.csv", csv_text.encode("utf-8"), "text/csv")}
    preview = ok(c.post(f"{EMPS}/import", files=files))
    assert preview["applied"] is False
    assert preview["mapping"]["personnel_number"] == "Personalnummer"
    actions = {r["line"]: r["action"] for r in preview["rows"]}
    assert actions[3] == "neu" and actions[4] == "fehler" and actions[5] == "fehler"
    assert db.execute(select(Employee).where(Employee.personnel_number == "90050")).scalar_one_or_none() is None
    files = {"file": ("import.csv", csv_text.encode("utf-8"), "text/csv")}
    result = ok(c.post(f"{EMPS}/import", files=files, data={"apply": "true"}))
    assert result["applied"] is True and result["summary"]["neu"] == 1
    new = ok(c.get(EMPS, params={"q": "90050"}))
    assert len(new) == 1 and new[0]["profile_names"] == ["Beispieltätigkeit"]
    assert len(cases_of(c, new[0]["id"])) == 1


def test_import_requires_global_scope(db, client, org):
    make_user(db, "hr.kita", roles=[("personalabteilung", "org_unit", org["kita"].id)])
    login(client, "hr.kita")
    files = {"file": ("import.csv", b"Personalnummer;Vorname;Nachname\n1;A;B\n", "text/csv")}
    assert client.post(f"{EMPS}/import", files=files).status_code == 403


def test_dashboard_and_planning(db, client, hr, world):
    dash = ok(hr.client.get(f"{API}/dashboard"))
    kpis = {k["key"]: k["count"] for k in dash["kpis"]}
    assert kpis["erstvorsorge"] == 2 and kpis["ueberfaellig"] == 0
    make_user(db, "as.plan", roles=[("arbeitsschutz", "global", None)])
    login(client, "as.plan")
    assert client.get(f"{API}/dashboard").status_code == 403
    plan = ok(client.get(f"{API}/planning/preview"))
    assert sum(c["count"] for c in plan["cells"]) == 2
    assert world.emp_kita["last_name"] not in str(plan)


def test_measure_rule_change_creates_revision(hr, world):
    c = hr.client
    m = next(x for x in ok(c.get(f"{API}/catalog/measures")) if x["id"] == world.measure["id"])
    body = {
        k: m[k]
        for k in (
            "code",
            "title",
            "hazard",
            "type",
            "lead_months",
            "second_months",
            "repeat_months",
            "reminder_days",
            "provider_id",
        )
    }
    impact = ok(c.get(f"{API}/catalog/measures/{m['id']}/impact"))
    assert impact == {"employees": 2, "open_cases": 2}
    updated = ok(
        c.put(f"{API}/catalog/measures/{m['id']}", params={"version": m["version"]}, json=body | {"repeat_months": 24})
    )
    assert updated["revision"] == m["revision"] + 1 and updated["status"] == "entwurf"


def test_demo_seed_is_fictitious_and_idempotent(db):
    from app.models import CareCase, Employee
    from app.services.demo import seed

    lines = seed(db)
    assert "Fiktive Demodaten angelegt:" in lines
    emails = [e.email for e in db.execute(select(Employee)).scalars()]
    assert emails and all(e.endswith("@example.invalid") for e in emails)
    assert db.execute(select(CareCase)).first() is not None
    assert seed(db) == ["Demodaten sind bereits vorhanden – nichts geändert."]


@pytest.mark.at("A06")
def test_profile_change_creates_new_cases_ends_old_and_keeps_evidence(hr, org, world):
    c = hr.client
    start = berlin_today() - timedelta(days=30)
    emp = create_employee(c, "90012", org["metall"].id, start)
    assign(c, emp["id"], world.profile["id"], start)
    (old_case,) = cases_of(c, emp["id"])
    # Nachweis für die bisherige Maßnahme erfassen, Historie damit geklärt
    ok(
        c.post(
            f"{CASES}/{old_case['id']}/completions",
            json={
                "performed_on": start.isoformat(),
                "next_date_mode": "keine_angabe",
                "evidence_basis": "vorsorgebescheinigung",
            },
        ),
        201,
    )
    ok(c.post(f"{CASES}/{old_case['id']}/resolve-history"))
    # Wechsel in eine Tätigkeit mit neuer Gefährdung: bisherige endete gestern, neue beginnt heute
    new_measure = create_measure(c, "P-02", "pflicht", world.provider["id"])
    new_profile = create_profile(c, "Neue Tätigkeit", [new_measure["id"]])
    (old_link,) = ok(c.get(f"{EMPS}/{emp['id']}"))["profiles"]
    last_day = berlin_today() - timedelta(days=1)
    ok(c.post(f"{EMPS}/{emp['id']}/profiles/{old_link['id']}/end", json={"valid_until": last_day.isoformat()}))
    assign(c, emp["id"], new_profile["id"], berlin_today())
    open_cases = ok(c.get(CASES, params={"employee_id": emp["id"], "worklist": "alle"}))
    assert [x["measure_id"] for x in open_cases] == [new_measure["id"]]
    old = _detail(c, old_case["id"])
    assert old["status"] == "beendet"
    assert len(old["completions"]) == 1 and old["completions"][0]["superseded_at"] is None
