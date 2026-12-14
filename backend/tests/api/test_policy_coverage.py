"""Policy-Abdeckung (CLAUDE.md Regel 3): Jeder interne Endpunkt hat eine Berechtigungsprüfung.

Schlägt fehl, sobald ein Endpunkt unter /api/internal ohne Abhängigkeit aus app.authn.deps
hinzukommt. Öffentliche Endpunkte müssen ausdrücklich gekennzeichnet und hier freigegeben sein.
"""

from fastapi.routing import APIRoute, iter_route_contexts

from app.main import app

PUBLIC_INTERNAL = {
    ("POST", "/api/internal/v1/auth/login"),
    # Windows-Anmeldung (Kerberos): Anmeldeendpunkt, prüft das Ticket selbst
    ("POST", "/api/internal/v1/auth/kerberos"),
}
PUBLIC_PREFIXES = ("/api/public/", "/api/health/")


def _markers(dependant) -> set[str]:  # noqa: ANN001
    found = set()
    for dep in dependant.dependencies:
        marker = getattr(dep.call, "__authz__", None)
        if marker:
            found.add(marker)
        found |= _markers(dep)
    return found


def _routes():  # noqa: ANN202
    for ctx in iter_route_contexts(app.routes):
        route = ctx.original_route
        if isinstance(route, APIRoute):
            for method in ctx.methods or []:
                yield method, ctx.path, route


def test_every_internal_endpoint_is_authorized():
    missing, unexpected_public = [], []
    count = 0
    for method, path, route in _routes():
        if not path.startswith("/api/internal/"):
            continue
        count += 1
        markers = _markers(route.dependant)
        if "public" in markers:
            if (method, path) not in PUBLIC_INTERNAL:
                unexpected_public.append(f"{method} {path}")
        elif not markers:
            missing.append(f"{method} {path}")
    assert count > 30
    assert not missing, f"Endpunkte ohne Berechtigungsprüfung: {missing}"
    assert not unexpected_public, f"Nicht freigegebene öffentliche Endpunkte: {unexpected_public}"


def test_public_routes_only_under_known_prefixes():
    for _method, path, _route in _routes():
        assert path.startswith("/api/internal/") or path.startswith(PUBLIC_PREFIXES), path


def test_admin_endpoints_require_system_permissions():
    """Verwaltungsendpunkte dürfen nicht nur 'angemeldet' verlangen."""
    for method, path, route in _routes():
        if path.startswith("/api/internal/v1/admin/"):
            markers = _markers(route.dependant)
            assert any(m.startswith(("system:", "system_any:")) for m in markers), f"{method} {path}: {markers}"


def test_record_endpoints_use_object_permissions():
    """Beschäftigte, Fälle und Betriebsarztzugang prüfen objektbezogen mit Geltungsbereich (A10, A18, A19)."""
    checked = 0
    for method, path, route in _routes():
        if path.startswith(("/api/internal/v1/employees", "/api/internal/v1/cases", "/api/internal/v1/physician")):
            checked += 1
            markers = _markers(route.dependant)
            allowed = (
                "object:employee.",
                "object:case.",
                "object:offer.",
                "object:completion.",
                "object:certificate.",
                "object_any:case.",
                "object_any:completion.",
                "system:employee.import",
            )
            assert any(m.startswith(allowed) for m in markers), f"{method} {path}: {markers}"
    assert checked > 15


def test_qr_and_certificate_endpoints_are_scoped():
    """QR-Auflösung nur mit Betriebsarztrecht; Bescheinigungsdateien nur mit eigenem Objektrecht (Phase 3)."""
    seen = 0
    for method, path, route in _routes():
        markers = _markers(route.dependant)
        if path.startswith(("/api/internal/v1/physician/qr", "/api/internal/v1/physician/letters")):
            seen += 1
            assert "object:completion.confirm_physician" in markers, f"{method} {path}: {markers}"
        if path.endswith("/certificate/file") or path.endswith("/certificate/remove"):
            seen += 1
            assert "object:certificate.manage" in markers, f"{method} {path}: {markers}"
    assert seen >= 7


def test_openapi_not_public(client):
    for url in ("/openapi.json", "/docs", "/redoc", "/api/internal/v1/openapi.json"):
        assert client.get(url).status_code in (401, 404), url


def test_phase2_endpoints_use_matching_permissions():
    """Schreiben prüfen objektbezogen (Geltungsbereich der Person), Termine und Vorlagen über Systemrechte."""
    expected = {
        "/api/internal/v1/letters": ("object:letter.",),
        "/api/internal/v1/appointments": ("system:appointment.",),
        "/api/internal/v1/lettertemplates": ("system:lettertemplate.",),
        "/api/internal/v1/letterheads": ("system:lettertemplate.",),
    }
    checked = 0
    for method, path, route in _routes():
        for prefix, allowed in expected.items():
            if path == prefix or path.startswith(prefix + "/"):
                checked += 1
                markers = _markers(route.dependant)
                assert any(m.startswith(allowed) for m in markers), f"{method} {path}: {markers}"
    assert checked > 30
