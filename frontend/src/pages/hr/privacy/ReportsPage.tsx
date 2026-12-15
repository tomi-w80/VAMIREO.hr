import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { API, api } from "../../../api/client";
import { useUnitOptions } from "../../../api/hooks";
import type { ReportDocument, ReportInfo } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { todayBerlin, unitLabel } from "../../../components/format";
import { Alert, ErrorAlert, Field, Loading, SelectField } from "../../../components/ui";
import { useMeasures } from "../common";
import { DocumentView, FORMATS } from "./DocumentView";

function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** Auswertungen und Exporte (§10): Vorschau im Browser, Download als PDF, XLSX oder CSV. */
export function ReportsPage() {
  const { can } = useAuth();
  const list = useQuery({ queryKey: ["reports"], queryFn: () => api.get<ReportInfo[]>("/reports") });
  const [key, setKey] = useState("");
  const today = todayBerlin();
  const [days, setDays] = useState("90");
  const [unit, setUnit] = useState("");
  const [measure, setMeasure] = useState("");
  const [from, setFrom] = useState(addDays(today, -365));
  const [to, setTo] = useState(today);
  const [year, setYear] = useState(String(new Date().getFullYear() + 1));
  const [persons, setPersons] = useState(false);
  const units = useUnitOptions();
  const measures = useMeasures(can("catalog.read"));
  const report = list.data?.find((r) => r.key === key) ?? list.data?.[0];
  const has = (f: string) => report?.filters.includes(f) ?? false;
  const params = new URLSearchParams();
  if (has("days")) params.set("days", days || "90");
  if (has("org_unit_id") && unit) params.set("org_unit_id", unit);
  if (has("measure_id") && measure) params.set("measure_id", measure);
  if (has("date_from") && from) params.set("date_from", from);
  if (has("date_to") && to) params.set("date_to", to);
  if (has("year") && year) params.set("year", year);
  if (has("persons") && persons) params.set("persons", "true");
  const query = params.toString();
  const preview = useQuery({
    queryKey: ["report", report?.key, query],
    queryFn: () => api.get<ReportDocument>(`/reports/${report?.key}?${query}`),
    enabled: !!report,
  });
  const href = (fmt: string) => `${API}/reports/${report?.key}?${query}${query ? "&" : ""}format=${fmt}`;

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Auswertungen</h1>
          <p className="muted">
            Berichte im eigenen Geltungsbereich, als Vorschau oder zum Herunterladen. Jeder Download wird
            protokolliert. Rückmeldungen zu Angeboten und medizinische Inhalte sind nicht Teil der Berichte.
          </p>
        </div>
      </div>
      <ErrorAlert error={list.error} />
      {list.isLoading ? (
        <Loading />
      ) : !report ? (
        <Alert kind="info">Ihnen stehen keine Auswertungen zur Verfügung.</Alert>
      ) : (
        <>
          <section className="card" aria-labelledby="auswahl">
            <h2 id="auswahl">Bericht und Filter</h2>
            <SelectField
              label="Bericht"
              value={report.key}
              onChange={setKey}
              options={list.data!.map((r) => ({ value: r.key, label: r.title }))}
              hint={report.description}
            />
            <div className="grid grid-2">
              {has("days") && (
                <Field
                  label="Fällig innerhalb von (Tagen)"
                  type="number"
                  min={1}
                  max={730}
                  value={days}
                  onChange={(e) => setDays(e.target.value)}
                />
              )}
              {has("org_unit_id") && (
                <SelectField
                  label="Organisationseinheit"
                  value={unit}
                  onChange={setUnit}
                  options={[
                    { value: "", label: "Alle im Geltungsbereich" },
                    ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
                  ]}
                />
              )}
              {has("measure_id") && can("catalog.read") && (
                <SelectField
                  label="Maßnahme"
                  value={measure}
                  onChange={setMeasure}
                  options={[
                    { value: "", label: "Alle Maßnahmen" },
                    ...(measures.data ?? []).map((m) => ({ value: m.id, label: `${m.code} – ${m.title}` })),
                  ]}
                />
              )}
              {has("date_from") && (
                <Field label="Von" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
              )}
              {has("date_to") && (
                <Field label="Bis" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
              )}
              {has("year") && (
                <Field
                  label="Kalenderjahr"
                  type="number"
                  min={2000}
                  max={2100}
                  value={year}
                  onChange={(e) => setYear(e.target.value)}
                />
              )}
            </div>
            {has("persons") && can("report.read") && (
              <label className="check">
                <input type="checkbox" checked={persons} onChange={(e) => setPersons(e.target.checked)} />
                Teilnehmerlisten mit Namen aufnehmen
              </label>
            )}
            <div className="row" role="group" aria-label="Herunterladen">
              {FORMATS.map((f) => (
                <a key={f.key} className="btn" href={href(f.key)} download>
                  {f.label} herunterladen
                </a>
              ))}
            </div>
            {report.personal && (
              <p className="muted small">
                Dieser Bericht enthält personenbezogene Daten. Dateien nur im Rahmen der Aufgabe verwenden und
                nach Gebrauch löschen.
              </p>
            )}
          </section>
          <section className="card" aria-label="Vorschau">
            <ErrorAlert error={preview.error} />
            {preview.isLoading ? <Loading /> : preview.data && <DocumentView doc={preview.data} />}
          </section>
        </>
      )}
    </>
  );
}
