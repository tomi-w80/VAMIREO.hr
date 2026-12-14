"""Phase 4: anpassbare Jahresplanung (Pflichtenheft §7.1, Abnahmekriterien A24, A25, A26).

Alle Personen, Dienste und Bereiche sind fiktiv. Geplant wird immer das kommende Kalenderjahr, damit die
Tests unabhängig vom Ausführungsdatum bleiben.
"""

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.core.time import berlin_today
from app.models import Appointment, AuditEntry, CareCase
from tests.conftest import login, make_user
from tests.health_helpers import API, assign, cases_of, create_employee, create_measure, create_profile, ok

PLANS = f"{API}/plans"
Y = berlin_today().year + 1


def d(month: int, day: int) -> str:
    return date(Y, month, day).isoformat()


@pytest.fixture
def plan_world(hr, org, db, client_factory):  # noqa: ANN001, ANN201
    c = hr.client
    provider = ok(c.post(f"{API}/catalog/providers", json={"name": "Betriebsarztdienst Plan"}), 201)
    loc = ok(c.post(f"{API}/catalog/locations", json={"name": "Standort Nord"}), 201)
    measure = create_measure(c, "P-PL", "pflicht", provider["id"])
    profile = create_profile(c, "Plantätigkeit", [measure["id"]])
    make_user(db, "arzt.plan", roles=[("betriebsarzt", "global", None)])
    make_user(db, "as.plan", roles=[("arbeitsschutz", "global", None)])
    make_user(db, "bl.kita", roles=[("bereichsleitung", "org_unit", org["kita"].id)])
    make_user(db, "ds.plan", roles=[("datenschutz", "global", None)])
    return {
        "c": c,
        "provider": provider,
        "location": loc,
        "measure": measure,
        "profile": profile,
        "org": org,
        "arzt": login(client_factory(), "arzt.plan").client,
        "as": login(client_factory(), "as.plan").client,
        "bl": login(client_factory(), "bl.kita").client,
        "ds": login(client_factory(), "ds.plan").client,
    }


def _plan(w) -> dict:  # noqa: ANN001
    return ok(w["c"].post(PLANS, json={"year": Y}), 201)


def _day_item(w, month: int, day: int, **extra) -> dict:  # noqa: ANN001, ANN003
    body = {
        "kind": "praxistag",
        "provider_id": w["provider"]["id"],
        "location_id": w["location"]["id"],
        "day_from": d(month, day),
        "start_time": "08:00",
        "end_time": "12:00",
        "place": "Standort Nord, Raum 1",
        "capacity": 10,
    } | extra
    return body


def _add(w, plan: dict, body: dict, status: int = 201) -> dict:  # noqa: ANN001
    return ok(w["c"].post(f"{PLANS}/{plan['id']}/items", json=body), status)


def _get(client, plan: dict) -> dict:  # noqa: ANN001
    return ok(client.get(f"{PLANS}/{plan['id']}"))


def _approve_both(w, plan: dict) -> dict:  # noqa: ANN001
    today = berlin_today().isoformat()
    ok(
        w["arzt"].post(
            f"{PLANS}/{plan['id']}/reviews",
            json={"party": "betriebsarzt", "result": "zugestimmt", "channel": "konto", "reviewed_on": today},
        ),
        201,
    )
    return ok(
        w["c"].post(
            f"{PLANS}/{plan['id']}/reviews",
            json={
                "party": "arbeitsschutz",
                "result": "zugestimmt",
                "channel": "extern",
                "participant": "Fachkraft für Arbeitssicherheit (fiktiv)",
                "method": "Besprechung",
                "reviewed_on": today,
            },
        ),
        201,
    )


def _released_plan(w, *items: dict) -> dict:  # noqa: ANN001
    plan = _plan(w)
    for body in items:
        _add(w, plan, body)
    ok(w["c"].post(f"{PLANS}/{plan['id']}/review/start"))
    _approve_both(w, plan)
    return ok(w["c"].post(f"{PLANS}/{plan['id']}/release"))


def _hire(w, number: str, start: date) -> dict:  # noqa: ANN001
    c = w["c"]
    emp = create_employee(c, number, w["org"]["kita"].id, start, location_id=w["location"]["id"])
    assign(c, emp["id"], w["profile"]["id"], start)
    (case,) = cases_of(c, emp["id"])
    assert case["due_date"], case
    return case


# --------------------------------------------------------------------------- A24


def test_a24_status_participants_release_and_history(plan_world, db):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _plan(w)
    assert plan["status"] == "entwurf" and plan["revision"] == 1
    res = _add(w, plan, _day_item(w, 3, 2) | {"series": {"interval": "monatlich", "count": 3}})
    assert len(res["items"]) == 3
    detail = _get(c, plan)
    assert [i["day_from"] for i in detail["items"]] == [d(3, 2), d(4, 2), d(5, 2)]
    assert len({i["series_id"] for i in detail["items"]}) == 1

    # Freigabe erst nach begonnener und dokumentierter Abstimmung beider Beteiligten
    assert c.post(f"{PLANS}/{plan['id']}/release").json()["code"] == "review_not_started"
    plan = ok(c.post(f"{PLANS}/{plan['id']}/review/start"))
    assert plan["status"] == "in_abstimmung"
    r = c.post(f"{PLANS}/{plan['id']}/release")
    assert r.status_code == 409 and r.json()["code"] == "approval_missing"
    assert "Betriebsarzt" in r.json()["message"] and "Arbeitsschutz" in r.json()["message"]

    plan = _approve_both(w, plan)
    assert plan["status"] == "abgestimmt"
    plan = ok(c.post(f"{PLANS}/{plan['id']}/release"))
    assert plan["status"] == "freigegeben" and plan["released_revision"] == plan["revision"] == 1
    assert plan["released_by"] and plan["released_at"]

    # Beteiligte, Datum, Weg, Stand und Historie sind sichtbar (A24)
    approvals = {a["party"]: a["review"] for a in plan["approvals"]}
    assert approvals["betriebsarzt"]["channel"] == "konto" and approvals["betriebsarzt"]["recorded_by"]
    ext = approvals["arbeitsschutz"]
    assert ext["channel"] == "extern" and ext["method"] == "Besprechung"
    assert ext["participant"].startswith("Fachkraft") and ext["reviewed_on"] == berlin_today().isoformat()
    actions = [ch["action"] for ch in plan["changes"]]
    for a in ("angelegt", "eintrag_angelegt", "abstimmung_begonnen", "abstimmung", "freigegeben"):
        assert a in actions
    assert plan["release_blockers"] == ["Der aktuelle Stand ist freigegeben."]
    # Alle lesenden Rollen sehen denselben Stand
    for who in ("arzt", "as", "bl", "ds"):
        assert _get(w[who], plan)["status"] == "freigegeben"
    logged = db.execute(select(AuditEntry.action).where(AuditEntry.object_type == "annual_plan")).scalars().all()
    assert "plan.freigegeben" in logged and "plan.abstimmung" in logged


def test_substantial_change_needs_new_agreement(plan_world):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _released_plan(w, _day_item(w, 3, 2), _day_item(w, 6, 1))
    first, second = plan["items"]

    # Unwesentliche Änderung (organisatorischer Hinweis): neuer Stand, Freigabe ohne neue Abstimmung möglich
    body = {k: first[k] for k in ("kind", "provider_id", "location_id", "day_from", "place", "capacity")}
    body |= {"start_time": "08:00", "end_time": "12:00", "note": "Raum geändert", "version": first["version"]}
    ok(c.put(f"{PLANS}/{plan['id']}/items/{first['id']}", json=body))
    plan = _get(c, plan)
    assert plan["status"] == "geaendert" and plan["revision"] == 2
    change = plan["changes"][0]
    assert change["action"] == "eintrag_geaendert" and change["substantial"] is False
    plan = ok(c.post(f"{PLANS}/{plan['id']}/release"))
    assert plan["status"] == "freigegeben" and plan["released_revision"] == 2

    # Verschieben eines Praxistags ist standardmäßig wesentlich: erneute Abstimmung erforderlich
    body = {k: second[k] for k in ("kind", "provider_id", "location_id", "place", "capacity")}
    body |= {"day_from": d(6, 15), "start_time": "08:00", "end_time": "12:00", "version": second["version"]}
    ok(c.put(f"{PLANS}/{plan['id']}/items/{second['id']}", json=body | {"reason": "Praxis im Urlaub"}))
    plan = _get(c, plan)
    assert plan["status"] == "geaendert" and plan["revision"] == 3 and plan["substantial_revision"] == 3
    assert plan["changes"][0]["substantial"] is True and plan["changes"][0]["reason"] == "Praxis im Urlaub"
    assert plan["changes"][0]["before"] == {"day_from": d(6, 1), "day_to": d(6, 1)}
    r = c.post(f"{PLANS}/{plan['id']}/release")
    assert r.status_code == 409 and r.json()["code"] == "approval_missing"
    assert all(a["review"] is None for a in plan["approvals"])
    # Die alten Zustimmungen bleiben in der Historie sichtbar
    assert len(plan["reviews"]) == 2 and not any(rv["current"] for rv in plan["reviews"])
    _approve_both(w, plan)
    plan = ok(c.post(f"{PLANS}/{plan['id']}/release"))
    assert plan["status"] == "freigegeben" and plan["released_revision"] == 3

    # Personalabteilung kann eine Änderung ausdrücklich als unwesentlich einstufen
    second = next(i for i in plan["items"] if i["id"] == second["id"])
    body["version"], body["day_from"] = second["version"], d(6, 16)
    ok(c.put(f"{PLANS}/{plan['id']}/items/{second['id']}", json=body | {"substantial": False}))
    assert ok(c.post(f"{PLANS}/{plan['id']}/release"))["released_revision"] == 4


def test_feedback_blocks_release_and_four_eyes(plan_world, db, client_factory):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _plan(w)
    _add(w, plan, _day_item(w, 3, 2))
    ok(c.post(f"{PLANS}/{plan['id']}/review/start"))
    today = berlin_today().isoformat()
    review = {"party": "arbeitsschutz", "result": "rueckmeldung", "channel": "konto", "reviewed_on": today}
    r = w["as"].post(f"{PLANS}/{plan['id']}/reviews", json=review)
    assert r.status_code == 400  # Rückmeldung braucht einen organisatorischen Hinweis
    review["comment"] = "Bitte zweiten Praxistag im Herbst vorsehen."
    plan = ok(w["as"].post(f"{PLANS}/{plan['id']}/reviews", json=review), 201)
    assert any("Rückmeldung" in b for b in plan["release_blockers"])
    # Zukünftiges Abstimmungsdatum ist unzulässig
    future = (berlin_today() + timedelta(days=1)).isoformat()
    r = w["arzt"].post(
        f"{PLANS}/{plan['id']}/reviews",
        json={"party": "betriebsarzt", "result": "zugestimmt", "channel": "konto", "reviewed_on": future},
    )
    assert r.status_code == 400

    # Vier-Augen-Prinzip: Wer selbst als Beteiligte zugestimmt hat, gibt nicht frei
    make_user(db, "hr.arzt", roles=[("personalabteilung", "global", None), ("betriebsarzt", "global", None)])
    both = login(client_factory(), "hr.arzt").client
    _add(w, plan, _day_item(w, 10, 1))  # neuer Stand nach der Rückmeldung
    ok(
        both.post(
            f"{PLANS}/{plan['id']}/reviews",
            json={"party": "betriebsarzt", "result": "zugestimmt", "channel": "konto", "reviewed_on": today},
        ),
        201,
    )
    ok(
        w["as"].post(
            f"{PLANS}/{plan['id']}/reviews",
            json={"party": "arbeitsschutz", "result": "zugestimmt", "channel": "konto", "reviewed_on": today},
        ),
        201,
    )
    r = both.post(f"{PLANS}/{plan['id']}/release")
    assert r.status_code == 409 and r.json()["code"] == "four_eyes"
    assert ok(c.post(f"{PLANS}/{plan['id']}/release"))["status"] == "freigegeben"


def test_roles_and_scopes(plan_world):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _plan(w)
    item = _add(w, plan, _day_item(w, 3, 2))["items"][0]
    ok(c.post(f"{PLANS}/{plan['id']}/review/start"))
    today = berlin_today().isoformat()

    # Nur die Personalabteilung bearbeitet und gibt frei
    for who in ("arzt", "as", "bl", "ds"):
        assert w[who].post(f"{PLANS}/{plan['id']}/items", json=_day_item(w, 4, 1)).status_code == 403
        assert w[who].post(f"{PLANS}/{plan['id']}/release").status_code == 403
    assert w["as"].post(PLANS, json={"year": Y + 1}).status_code == 403
    # Beteiligte erklären nur für die eigene Rolle; externe Abstimmung erfasst nur HR
    as_as_arzt = {"party": "betriebsarzt", "result": "zugestimmt", "channel": "konto", "reviewed_on": today}
    assert w["as"].post(f"{PLANS}/{plan['id']}/reviews", json=as_as_arzt).status_code == 403
    ext = as_as_arzt | {"party": "arbeitsschutz", "channel": "extern", "participant": "X Y", "method": "Telefon"}
    assert w["as"].post(f"{PLANS}/{plan['id']}/reviews", json=ext).status_code == 403
    assert w["bl"].post(f"{PLANS}/{plan['id']}/reviews", json=as_as_arzt).status_code == 403
    # Auswertung nur aggregiert und nur mit Planungsübersicht
    assert w["bl"].get(f"{PLANS}/{plan['id']}/analysis").status_code == 403
    assert w["ds"].get(f"{PLANS}/{plan['id']}/analysis").status_code == 403
    ok(w["arzt"].get(f"{PLANS}/{plan['id']}/analysis"))
    ok(w["as"].get(f"{PLANS}/{plan['id']}/analysis"))

    # Vorschläge: Bereichsleitung nur für den eigenen Bereich, Datenschutz gar nicht
    org = w["org"]
    prop = {"party": "bereichsleitung", "kind": "aenderung", "item_id": item, "comment": "Später im Monat bitte"}
    assert w["bl"].post(f"{PLANS}/{plan['id']}/proposals", json=prop).status_code == 400
    r = w["bl"].post(f"{PLANS}/{plan['id']}/proposals", json=prop | {"org_unit_id": str(org["metall"].id)})
    assert r.status_code == 404
    mine = ok(w["bl"].post(f"{PLANS}/{plan['id']}/proposals", json=prop | {"org_unit_id": str(org["kita"].id)}), 201)
    assert len(mine["proposals"]) == 1 and mine["proposals"][0]["own"]
    assert w["bl"].post(f"{PLANS}/{plan['id']}/proposals", json=prop | {"party": "betriebsarzt"}).status_code == 403
    assert w["ds"].post(f"{PLANS}/{plan['id']}/proposals", json=prop).status_code == 403
    ok(
        w["as"].post(
            f"{PLANS}/{plan['id']}/proposals",
            json={"party": "arbeitsschutz", "kind": "neu", "comment": "Zusätzlicher Praxistag im Herbst"},
        ),
        201,
    )
    # Bereichsleitung sieht nur eigene Vorschläge, Beteiligte und HR alle
    assert len(_get(w["bl"], plan)["proposals"]) == 1
    assert len(_get(w["arzt"], plan)["proposals"]) == 2
    assert len(_get(c, plan)["proposals"]) == 2
    assert _get(w["ds"], plan)["proposals"] == []


def test_proposals_taken_over_or_declined(plan_world):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _plan(w)
    item = _add(w, plan, _day_item(w, 3, 2))["items"][0]
    proposed = {"provider_id": w["provider"]["id"], "day_from": d(9, 7), "capacity": 8, "place": "Standort Nord"}
    detail = ok(
        w["arzt"].post(
            f"{PLANS}/{plan['id']}/proposals",
            json={"party": "betriebsarzt", "kind": "neu", "proposed": proposed, "comment": "Herbsttermin ergänzen"},
        ),
        201,
    )
    new_prop = detail["proposals"][0]
    drop = ok(
        w["as"].post(
            f"{PLANS}/{plan['id']}/proposals",
            json={
                "party": "arbeitsschutz",
                "kind": "entfall",
                "item_id": item,
                "comment": "Kollidiert mit Inventur",
            },
        ),
        201,
    )["proposals"][0]
    res = ok(c.post(f"{PLANS}/{plan['id']}/proposals/{new_prop['id']}/decide", json={"accept": True}))
    assert len(res["items"]) == 1
    r = c.post(f"{PLANS}/{plan['id']}/proposals/{drop['id']}/decide", json={"accept": False})
    assert r.status_code == 400  # Ablehnung braucht eine Begründung
    ok(
        c.post(
            f"{PLANS}/{plan['id']}/proposals/{drop['id']}/decide", json={"accept": False, "note": "Inventur verlegt"}
        )
    )
    detail = _get(c, plan)
    assert {p["id"]: p["status"] for p in detail["proposals"]} == {
        new_prop["id"]: "uebernommen",
        drop["id"]: "abgelehnt",
    }
    new_item = next(i for i in detail["items"] if i["day_from"] == d(9, 7))
    assert new_item["capacity"] == 8 and new_item["kind"] == "praxistag"
    assert any(ch["action"] == "vorschlag_entschieden" for ch in detail["changes"])
    r = c.post(f"{PLANS}/{plan['id']}/proposals/{drop['id']}/decide", json={"accept": True})
    assert r.status_code == 409


# --------------------------------------------------------------------------- A25, A26


def test_a25_moved_practice_day_conflict_and_timely_alternative(plan_world, db):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    case = _hire(w, "70001", date(Y, 3, 15))
    due = date.fromisoformat(case["due_date"])
    day = due - timedelta(days=10)
    plan = _released_plan(w, _day_item(w, day.month, day.day))
    (item,) = plan["items"]
    ok(c.post(f"{PLANS}/{plan['id']}/items/{item['id']}/appointment"), 201)
    item = _get(c, plan)["items"][0]
    assert item["appointment_id"] and item["appointment_status"] == "geplant"
    ok(c.post(f"{API}/appointments/{item['appointment_id']}/cases", json={"case_ids": [case["id"]]}))
    analysis = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    month = next(m for m in analysis["months"] if m["month"] == due.strftime("%Y-%m"))
    assert month["due"] == 1 and month["scheduled"] == 1 and analysis["gaps"] == []

    # Praxistag wird hinter die Fälligkeit verschoben: nur mit Grund, Termin folgt, Fälligkeit bleibt
    later = due + timedelta(days=14)
    body = {k: item[k] for k in ("kind", "provider_id", "location_id", "place", "capacity")}
    body |= {"day_from": later.isoformat(), "start_time": "08:00", "end_time": "12:00", "version": item["version"]}
    r = c.put(f"{PLANS}/{plan['id']}/items/{item['id']}", json=body)
    assert r.status_code == 400 and "Grund" in r.json()["message"]
    ok(c.put(f"{PLANS}/{plan['id']}/items/{item['id']}", json=body | {"reason": "Praxis nicht verfügbar"}))
    appt = db.get(Appointment, item["appointment_id"])
    db.refresh(appt)
    assert appt.day == later and appt.status == "verschoben"
    db.expire_all()
    assert db.get(CareCase, case["id"]).due_date == due  # Fälligkeit unverändert (A25)
    analysis = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    (gap,) = analysis["gaps"]
    assert gap["reason"] == "termin_nach_faelligkeit" and gap["count"] == 1
    assert gap["measure_label"].startswith("P-PL")
    assert "employee" not in str(gap) and "Beispiel70001" not in str(analysis)  # nur Anzahlen

    # Rechtzeitige Alternative: Ersatztermin vor der Fälligkeit, sofort als Termin nutzbar
    earlier = due - timedelta(days=3)
    alt = _add(
        w,
        plan,
        _day_item(w, earlier.month, earlier.day) | {"kind": "ersatztermin", "replaces_item_id": item["id"]},
    )["items"][0]
    ok(c.post(f"{PLANS}/{plan['id']}/items/{alt}/appointment"), 201)
    alt_item = next(i for i in _get(c, plan)["items"] if i["id"] == alt)
    # Umbuchung ist ausdrücklich: alte Zuordnung absagen, neue anlegen (keine stillschweigende Umbuchung)
    old = ok(c.get(f"{API}/appointments/{item['appointment_id']}"))
    (assignment,) = old["assignments"]
    ok(c.put(f"{API}/appointments/{old['id']}/cases/{assignment['id']}", json={"status": "abgesagt"}))
    ok(c.post(f"{API}/appointments/{alt_item['appointment_id']}/cases", json={"case_ids": [case["id"]]}))
    analysis = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    assert analysis["gaps"] == []
    db.expire_all()
    assert db.get(CareCase, case["id"]).due_date == due


def test_a26_new_hire_planned_without_waiting(plan_world, db):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _released_plan(w, _day_item(w, 10, 5))
    # Unterjährige Neueinstellung mit Tätigkeitsbeginn im Frühjahr
    case = _hire(w, "70002", date(Y, 4, 20))
    due = date.fromisoformat(case["due_date"])
    analysis = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    (gap,) = analysis["gaps"]
    assert gap["reason"] == "nicht_geplant" and gap["count"] == 1 and gap["earliest_due"] == due.isoformat()
    assert date.fromisoformat(gap["suggested_from"]) <= due and gap["suggested_to"] == due.isoformat()
    # Vorschlag übernehmen: zusätzlicher Praxistag im Fenster; unwesentlich eingestuft, damit sofort nutzbar
    day = date.fromisoformat(gap["suggested_to"]) - timedelta(days=2)
    new = _add(w, plan, _day_item(w, day.month, day.day) | {"capacity": 2, "substantial": False})["items"][0]
    detail = _get(c, plan)
    assert detail["status"] == "geaendert"
    ok(c.post(f"{PLANS}/{plan['id']}/items/{new}/appointment"), 201)  # kein Warten auf neue Freigabe
    analysis = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    assert analysis["gaps"] == []
    assert analysis["load"] == {new: 1}
    db.expire_all()
    assert db.get(CareCase, case["id"]).due_date == due


def test_capacity_gap_and_overlap(plan_world):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    cases = [_hire(w, f"7010{i}", date(Y, 5, 10)) for i in range(3)]
    due = min(date.fromisoformat(x["due_date"]) for x in cases)
    day = due - timedelta(days=5)
    plan = _plan(w)
    _add(w, plan, _day_item(w, day.month, day.day) | {"capacity": 2})
    _add(w, plan, _day_item(w, day.month, day.day) | {"capacity": 1, "start_time": "11:00", "end_time": "13:00"})
    a = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    assert a["gaps"] == [] and len(a["overlaps"]) == 1
    month = next(m for m in a["months"] if m["month"] == due.strftime("%Y-%m"))
    assert month["due"] == 3 and month["covered"] == 3 and month["capacity"] == 3
    second = _get(c, plan)["items"][1]
    ok(c.post(f"{PLANS}/{plan['id']}/items/{second['id']}/drop", json={"reason": "Raum nicht verfügbar"}))
    a = ok(c.get(f"{PLANS}/{plan['id']}/analysis"))
    (gap,) = a["gaps"]
    assert gap["reason"] == "kapazitaet" and gap["count"] == 1 and a["overlaps"] == []


def test_series_split_merge_and_validation(plan_world):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _plan(w)
    r = c.post(
        f"{PLANS}/{plan['id']}/items", json=_day_item(w, 11, 2) | {"series": {"interval": "monatlich", "count": 3}}
    )
    assert r.status_code == 400  # Serie über das Planjahr hinaus
    r = c.post(f"{PLANS}/{plan['id']}/items", json=_day_item(w, 1, 1) | {"day_from": f"{Y + 1}-01-05"})
    assert r.status_code == 400
    r = c.post(f"{PLANS}/{plan['id']}/items", json=_day_item(w, 3, 1) | {"kind": "ersatztermin"})
    assert r.status_code == 400  # Ersatztermin ohne ersetzten Eintrag
    ids = _add(w, plan, _day_item(w, 2, 3) | {"series": {"interval": "woechentlich", "count": 4}})["items"]
    assert len(ids) == 4
    window = _add(
        w, plan, {"kind": "zeitfenster", "provider_id": w["provider"]["id"], "day_from": d(7, 1), "day_to": d(7, 31)}
    )["items"][0]
    # Aufteilen: Zeitfenster am 16.07., Praxistag mit Teilkapazität
    ok(c.post(f"{PLANS}/{plan['id']}/items/{window}/split", json={"day": d(7, 16)}))
    ok(c.post(f"{PLANS}/{plan['id']}/items/{ids[0]}/split", json={"day": d(2, 4), "capacity": 4}))
    items = {i["id"]: i for i in _get(c, plan)["items"]}
    assert items[window]["day_to"] == d(7, 15)
    assert items[ids[0]]["capacity"] == 6
    assert any(i["day_from"] == d(7, 16) and i["day_to"] == d(7, 31) for i in items.values())
    # Zusammenfassen: zwei Praxistage gehen im ersten auf, Kapazitäten werden addiert
    ok(c.post(f"{PLANS}/{plan['id']}/items/{ids[1]}/merge", json={"item_ids": [ids[2], ids[3]]}))
    items = {i["id"]: i for i in _get(c, plan)["items"]}
    assert items[ids[1]]["capacity"] == 30
    assert items[ids[2]]["status"] == items[ids[3]]["status"] == "entfallen"
    r = c.post(f"{PLANS}/{plan['id']}/items/{ids[1]}/merge", json={"item_ids": [window]})
    assert r.status_code == 400  # nur gleiche Art


def test_appointments_only_after_first_release_and_drop_cancels(plan_world, db):  # noqa: ANN001
    w, c = plan_world, plan_world["c"]
    plan = _plan(w)
    item = _add(w, plan, _day_item(w, 3, 2))["items"][0]
    r = c.post(f"{PLANS}/{plan['id']}/items/{item}/appointment")
    assert r.status_code == 409 and r.json()["code"] == "plan_not_released"
    ok(c.post(f"{PLANS}/{plan['id']}/review/start"))
    _approve_both(w, plan)
    ok(c.post(f"{PLANS}/{plan['id']}/release"))
    ok(c.post(f"{PLANS}/{plan['id']}/items/{item}/appointment"), 201)
    assert c.post(f"{PLANS}/{plan['id']}/items/{item}/appointment").status_code == 409
    appt_id = _get(c, plan)["items"][0]["appointment_id"]
    # Termin anlegen braucht zusätzlich das Terminrecht – der Betriebsarzt hat es nicht
    assert w["arzt"].post(f"{PLANS}/{plan['id']}/items/{item}/appointment").status_code == 403
    ok(c.post(f"{PLANS}/{plan['id']}/items/{item}/drop", json={"reason": "Praxis geschlossen"}))
    assert db.get(Appointment, appt_id).status == "abgesagt"
    assert _get(c, plan)["status"] == "geaendert"
    assert c.post(PLANS, json={"year": Y}).status_code == 409
