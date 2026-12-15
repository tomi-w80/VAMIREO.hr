import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { DashboardData } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ADMIN_NAV, REPORT_PERMS, allowed } from "../components/shell/nav";
import { LIGHT_SHORT, SCOPE_LABELS } from "../components/format";
import { Alert, ErrorAlert, Loading } from "../components/ui";

const WINDOWS = [30, 60, 90];

function Dashboard() {
  const [days, setDays] = useState(90);
  const dash = useQuery({
    queryKey: ["dashboard", days],
    queryFn: () => api.get<DashboardData>(`/dashboard?days=${days}`),
  });
  if (dash.isLoading) return <Loading />;
  if (!dash.data) return <ErrorAlert error={dash.error} />;
  const d = dash.data;
  return (
    <section aria-labelledby="dash-head">
      <div className="row space-between">
        <h2 id="dash-head">Vorsorge auf einen Blick</h2>
        <div
          className="segmented"
          role="group"
          aria-label="Zeitfenster für „demnächst fällig“"
          style={{ width: 280 }}
        >
          {WINDOWS.map((w) => (
            <button key={w} type="button" aria-pressed={days === w} onClick={() => setDays(w)}>
              {w} Tage
            </button>
          ))}
        </div>
      </div>
      <div className="stat-grid">
        {d.kpis.map((k) => (
          <Link
            key={k.key}
            className={`stat${k.key === "ueberfaellig" && k.count > 0 ? " warn" : ""}`}
            to={`/faelle?worklist=${k.key}&days=${days}`}
          >
            <span className="stat-value">{k.count}</span>
            <span className="stat-label">{k.label}</span>
          </Link>
        ))}
        <Link className="stat" to="/beschaeftigte?klaerfall=1">
          <span className="stat-value">{d.employee_clarifications}</span>
          <span className="stat-label">Beschäftigte mit Klärungsbedarf</span>
        </Link>
        {d.letters_drafts !== null && (
          <Link className="stat" to="/schreiben?liste=entwurf">
            <span className="stat-value">{d.letters_drafts}</span>
            <span className="stat-label">Schreiben im Entwurf</span>
          </Link>
        )}
        {d.letters_failed !== null && (
          <Link
            className={`stat${d.letters_failed > 0 ? " warn" : ""}`}
            to="/schreiben?liste=versandklaerung"
          >
            <span className="stat-value">{d.letters_failed}</span>
            <span className="stat-label">Versandklärung</span>
          </Link>
        )}
      </div>
      <div className="card">
        <h3>Ampel der offenen Fälle</h3>
        <ul className="plain row">
          {(["rot", "gelb", "gruen", "grau"] as const).map((l) => (
            <li key={l}>
              <Link to={`/faelle?light=${l}`} className={`light ${l}`}>
                {LIGHT_SHORT[l]}: {d.lights[l] ?? 0}
              </Link>
            </li>
          ))}
        </ul>
        <p className="muted small">
          Grau bedeutet: Die Frist lässt sich ohne Klärung nicht berechnen (z. B. unbekannte Vorsorgehistorie
          oder unbestätigter Regelkonflikt). Es werden keine Ersatzdaten angenommen.
        </p>
      </div>
    </section>
  );
}

export function HomePage() {
  const { me, can } = useAuth();
  if (!me) return null;
  const adminItems = ADMIN_NAV.filter((i) => allowed(i.perm, can));
  const quick = [
    { to: "/bereichsstatus", label: "Status meines Bereichs", perm: "case.read_status" },
    {
      to: "/betriebsarzt",
      label: "Vorsorgefälle meiner Dienste quittieren",
      perm: "completion.confirm_physician",
    },
    { to: "/jahresplanung", label: "Jahresplanung abstimmen und Vorschläge einreichen", perm: "plan.read" },
    { to: "/planung", label: "Jahresvorschau der anstehenden Maßnahmen", perm: "planning.aggregate" },
    { to: "/katalog/massnahmen", label: "Maßnahmenkatalog", perm: "catalog.read" },
    { to: "/auswertungen", label: "Auswertungen und Exporte", perm: REPORT_PERMS },
    { to: "/pruefeinsicht", label: "Prüfeinsicht in die Vorsorgekartei", perm: "privacy.inspect" },
    { to: "/aufbewahrung", label: "Aufbewahrungsfristen prüfen und freigeben", perm: "retention.release" },
  ].filter((q) => allowed(q.perm, can));
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Willkommen, {me.user.first_name}</h1>
          <p className="muted">Arbeitsmedizinische Vorsorge und Gesundheitsangebote</p>
        </div>
      </div>

      {me.grants.length === 0 && (
        <Alert kind="info">
          Ihrem Konto sind noch keine Rollen zugewiesen. Die Zuweisung erfolgt durch die Benutzerverwaltung
          von VAMIREO.hr. Bis dahin stehen Ihnen keine fachlichen Funktionen zur Verfügung.
        </Alert>
      )}

      {can("dashboard.read") && can("case.read") && <Dashboard />}

      <div className="grid grid-2">
        {quick.length > 0 && (
          <section className="card" aria-labelledby="schnell">
            <h2 id="schnell">Ihre Aufgaben</h2>
            <ul>
              {quick.map((q) => (
                <li key={q.to}>
                  <Link to={q.to}>{q.label}</Link>
                </li>
              ))}
            </ul>
          </section>
        )}
        <section className="card" aria-labelledby="rollen">
          <h2 id="rollen">Ihre Rollen</h2>
          {me.grants.length === 0 ? (
            <p className="muted">Keine Rollen zugewiesen.</p>
          ) : (
            <ul>
              {me.grants.map((g, i) => (
                <li key={i}>
                  <strong>{g.role_name}</strong> <span className="muted">– {SCOPE_LABELS[g.scope_type]}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {adminItems.length > 0 && (
          <section className="card" aria-labelledby="admin">
            <h2 id="admin">Administration</h2>
            <ul>
              {adminItems.map((i) => (
                <li key={i.to}>
                  <Link to={i.to}>{i.label}</Link>
                </li>
              ))}
            </ul>
            {!me.has_business_role && (
              <p className="muted">
                Administrationsrechte umfassen keinen Zugriff auf Beschäftigtendaten oder die Vorsorgekartei
                und erlauben keine Quittierung.
              </p>
            )}
          </section>
        )}
      </div>
    </>
  );
}
