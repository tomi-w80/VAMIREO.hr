"""Objektbezogene Berechtigungen (A10, A16, A18, A19, A22; Grundausstattung AT-50/59/60/61)."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.time import berlin_today
from tests.conftest import login, make_user
from tests.health_helpers import API, build_world, ok

EMPS = f"{API}/employees"
CASES = f"{API}/cases"


@pytest.fixture
def world(hr, org):
    return build_world(hr, org)


def _completion(day=None):  # noqa: ANN001, ANN202
    day = day or berlin_today()
    return {"performed_on": day.isoformat(), "next_date_mode": "keine_angabe"}


@pytest.mark.at("A16")
def test_admin_without_business_role_has_no_access_to_records(admin, world):
    c = admin.client
    assert c.get(EMPS).status_code == 403
    assert c.get(CASES).status_code == 403
    r = c.get(f"{EMPS}/{world.emp_kita['id']}")
    assert r.status_code == 403 and world.emp_kita["last_name"] not in r.text
    assert c.get(f"{CASES}/{world.case_kita['id']}").status_code == 403


@pytest.mark.at("AT-60")
def test_user_without_role_has_no_access_even_via_api(db, client, world):
    make_user(db, "ohne.rolle")
    s = login(client, "ohne.rolle")
    assert s.me["permissions"] == [] and s.me["has_business_role"] is False
    assert client.get(EMPS).status_code == 403
    r = client.get(f"{EMPS}/{world.emp_kita['id']}")
    assert r.status_code == 403 and world.emp_kita["email"] not in r.text
    for admin_url in (f"{API}/admin/users", f"{API}/admin/audit", f"{API}/admin/ldap"):
        assert client.get(admin_url).status_code == 403


@pytest.mark.at("A10")
def test_area_lead_sees_only_own_unit_and_only_status(db, client, org, world):
    make_user(db, "leitung.kita", roles=[("bereichsleitung", "org_unit", org["kita"].id)])
    login(client, "leitung.kita")
    listed = {x["id"] for x in ok(client.get(EMPS))}
    assert listed == {world.emp_kita["id"]}
    r = client.get(f"{EMPS}/{world.emp_metall['id']}")
    assert r.status_code == 404 and world.emp_metall["last_name"] not in r.text
    unknown = client.get(f"{EMPS}/{uuid.uuid4()}")
    assert unknown.status_code == 404 and unknown.json()["message"] == r.json()["message"]
    # Kein Zugriff auf die Vorsorgekartei, nur notwendiger Handlungsstatus
    assert client.get(CASES).status_code == 403
    assert client.get(f"{CASES}/{world.case_kita['id']}").status_code == 403
    status = ok(client.get(f"{CASES}/status"))
    assert [s["id"] for s in status] == [world.case_kita["id"]]
    assert set(status[0]) == {
        "id",
        "employee_name",
        "org_unit_name",
        "measure_title",
        "due_date",
        "light",
        "action_required",
        "appointment_day",  # geplanter Termin (Freistellung), keine Ablehnungen oder Nachweise
    }


def test_area_lead_status_excludes_offer_measures(db, client, hr, org, world):
    from tests.health_helpers import create_measure, create_profile

    m = create_measure(hr.client, "A-01", "angebot")
    p = create_profile(hr.client, "Angebotsprofil", [m["id"]])
    ok(hr.client.post(f"{EMPS}/{world.emp_kita['id']}/profiles", json={"profile_id": p["id"]}))
    make_user(db, "leitung.kita2", roles=[("bereichsleitung", "org_unit", org["kita"].id)])
    login(client, "leitung.kita2")
    status = ok(client.get(f"{CASES}/status"))
    assert {s["measure_title"] for s in status} == {"Vorsorge P-01"}


@pytest.mark.at("A18")
@pytest.mark.at("A19")
def test_physician_sees_only_cases_of_own_provider(db, client, hr, world):
    doc = make_user(db, "arzt.beispiel", roles=[("betriebsarzt", "global", None)])
    login(client, "arzt.beispiel")
    # Noch keinem Dienst zugeordnet: nichts sichtbar
    assert ok(client.get(f"{API}/physician/cases")) == []
    assert client.get(f"{API}/physician/cases/{world.case_kita['id']}").status_code == 404
    ok(hr.client.post(f"{API}/catalog/providers/{world.provider['id']}/members", json={"user_id": str(doc.id)}))
    listed = {x["id"] for x in ok(client.get(f"{API}/physician/cases"))}
    assert listed == {world.case_kita["id"], world.case_metall["id"]}
    detail = ok(client.get(f"{API}/physician/cases/{world.case_kita['id']}"))
    assert "offers" not in detail and "email" not in detail
    # Kartei der Personalabteilung bleibt verschlossen
    assert client.get(CASES).status_code == 403
    assert client.get(EMPS).status_code == 403
    # Ende der Beauftragung entzieht den Zugriff
    yesterday = (berlin_today() - timedelta(days=1)).isoformat()
    ok(
        hr.client.post(
            f"{API}/catalog/providers/{world.provider['id']}/members",
            json={"user_id": str(doc.id), "valid_until": yesterday},
        )
    )
    assert ok(client.get(f"{API}/physician/cases")) == []
    r = client.post(f"{API}/physician/cases/{world.case_kita['id']}/completions", json=_completion())
    assert r.status_code == 404


@pytest.mark.at("A22")
def test_only_hr_and_physician_may_confirm(db, client_factory, admin, org, world):
    body = _completion() | {"evidence_basis": "sonstiger_nachweis"}
    url = f"{CASES}/{world.case_kita['id']}/completions"
    assert admin.client.post(url, json=body).status_code == 403
    for username, role, scope, unit in (
        ("leitung.q", "bereichsleitung", "org_unit", org["kita"].id),
        ("ds.q", "datenschutz", "global", None),
        ("as.q", "arbeitsschutz", "global", None),
    ):
        make_user(db, username, roles=[(role, scope, unit)])
        c = client_factory()
        login(c, username)
        assert c.post(url, json=body).status_code == 403, username
        assert c.post(f"{API}/physician/cases/{world.case_kita['id']}/completions", json=body).status_code == 403


def test_admin_role_cannot_receive_completion_rights(db, admin):
    r = admin.client.post(
        f"{API}/admin/roles",
        json={
            "key": "misch",
            "name": "Mischrolle",
            "description": "Unzulässig",
            "permissions": ["system.users.manage", "completion.confirm_hr"],
        },
    )
    assert r.status_code == 400


@pytest.mark.at("AT-50")
@pytest.mark.at("AT-59")
def test_role_grant_and_revoke_effective_on_next_request(db, admin, client_factory, org, world):
    from app.models import Role

    make_user(db, "wechsel.person")
    other = client_factory()
    login(other, "wechsel.person")
    assert other.get(EMPS).status_code == 403

    users = admin.client.get(f"{API}/admin/users").json()
    uid = next(u["id"] for u in users if u["username"] == "wechsel.person")
    role_id = str(db.execute(select(Role.id).where(Role.key == "personalabteilung")).scalar_one())
    body = {"role_id": role_id, "scope_type": "org_unit", "org_unit_id": str(org["metall"].id)}
    r = admin.client.post(f"{API}/admin/users/{uid}/roles", json=body)
    assert r.status_code == 400 and r.json()["field_errors"]["reason"]  # Begründung Pflicht
    r = admin.client.post(f"{API}/admin/users/{uid}/roles", json=body | {"reason": "Vertretung HR"})
    assert r.status_code == 201, r.text
    assignment_id = r.json()["assignments"][0]["id"]

    assert {x["id"] for x in ok(other.get(EMPS))} == {world.emp_metall["id"]}
    assert other.get(f"{CASES}/{world.case_metall['id']}").status_code == 200
    assert other.get(f"{CASES}/{world.case_kita['id']}").status_code == 404

    ok(admin.client.delete(f"{API}/admin/users/{uid}/roles/{assignment_id}"))
    assert other.get(EMPS).status_code == 403


@pytest.mark.at("AT-61")
def test_internal_deactivation_ends_session(db, admin, client_factory, world):
    make_user(db, "deakt.person", roles=[("personalabteilung", "global", None)])
    other = client_factory()
    login(other, "deakt.person")
    assert other.get(EMPS).status_code == 200
    detail = next(u for u in admin.client.get(f"{API}/admin/users").json() if u["username"] == "deakt.person")
    full = admin.client.get(f"{API}/admin/users/{detail['id']}").json()
    r = admin.client.patch(f"{API}/admin/users/{detail['id']}", json={"version": full["version"], "is_active": False})
    assert r.status_code == 200, r.text
    assert other.get(EMPS).status_code == 401


def test_case_detail_access_is_audited_without_personal_data(db, hr, world):
    from app.models import AuditEntry

    ok(hr.client.get(f"{CASES}/{world.case_kita['id']}"))
    entries = db.execute(select(AuditEntry).where(AuditEntry.action == "case.viewed")).scalars().all()
    assert entries and entries[-1].object_id == world.case_kita["id"]
    assert world.emp_kita["last_name"] not in str(entries[-1].details)
