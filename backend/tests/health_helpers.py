"""Fiktive Vorsorge-Szenarien über die API (nur Beispieldaten, keine realen Personen)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from app.core.time import berlin_today

API = "/api/internal/v1"


def ok(r, status: int = 200):  # noqa: ANN001, ANN201
    assert r.status_code == status, r.text
    return r.json()


def create_measure(c, code: str, type_: str = "pflicht", provider_id: str | None = None, **extra):  # noqa: ANN001, ANN003, ANN201
    body = {"code": code, "title": f"Vorsorge {code}", "hazard": "Beispielgefährdung", "type": type_}
    body |= {"provider_id": provider_id} | extra
    m = ok(c.post(f"{API}/catalog/measures", json=body), 201)
    ok(c.post(f"{API}/catalog/measures/{m['id']}/status", json={"status": "freigegeben"}))
    return m


def create_profile(c, name: str, measure_ids: list[str], release: bool = True, **overrides):  # noqa: ANN001, ANN003, ANN201
    p = ok(c.post(f"{API}/catalog/profiles", json={"name": name}), 201)
    for mid in measure_ids:
        ok(c.put(f"{API}/catalog/profiles/{p['id']}/measures", json={"measure_id": mid} | overrides))
    if release:
        ok(c.post(f"{API}/catalog/profiles/{p['id']}/release", json={"released": True}))
    return p


def create_employee(c, number: str, unit_id, start: date | None, **extra):  # noqa: ANN001, ANN003, ANN201
    body = {
        "personnel_number": number,
        "first_name": "Erika",
        "last_name": f"Beispiel{number}",
        "email": f"p{number}@example.invalid",
        "org_unit_id": str(unit_id) if unit_id else None,
        "employment_start": start.isoformat() if start else None,
    } | extra
    return ok(c.post(f"{API}/employees", json=body), 201)


def assign(c, emp_id: str, profile_id: str, start: date | None):  # noqa: ANN001, ANN201
    body = {"profile_id": profile_id, "valid_from": start.isoformat() if start else None, "is_primary": True}
    return ok(c.post(f"{API}/employees/{emp_id}/profiles", json=body))


def cases_of(c, emp_id: str) -> list[dict]:  # noqa: ANN001
    return ok(c.get(f"{API}/cases", params={"employee_id": emp_id}))


@dataclass
class World:
    provider: dict
    measure: dict
    profile: dict
    emp_kita: dict
    emp_metall: dict
    case_kita: dict
    case_metall: dict
    extra: dict = field(default_factory=dict)


def build_world(hr, org) -> World:  # noqa: ANN001
    """Ein Dienst, eine Pflichtvorsorge, ein Profil, je eine fiktive Person in Kita und Werkstatt."""
    c = hr.client
    provider = ok(c.post(f"{API}/catalog/providers", json={"name": "Betriebsarztdienst Beispiel"}), 201)
    measure = create_measure(c, "P-01", "pflicht", provider["id"])
    profile = create_profile(c, "Beispieltätigkeit", [measure["id"]])
    start = berlin_today() + timedelta(days=40)
    emp_kita = create_employee(c, "90001", org["kita"].id, start)
    emp_metall = create_employee(c, "90002", org["metall"].id, start)
    assign(c, emp_kita["id"], profile["id"], start)
    assign(c, emp_metall["id"], profile["id"], start)
    (case_kita,) = cases_of(c, emp_kita["id"])
    (case_metall,) = cases_of(c, emp_metall["id"])
    return World(provider, measure, profile, emp_kita, emp_metall, case_kita, case_metall)
