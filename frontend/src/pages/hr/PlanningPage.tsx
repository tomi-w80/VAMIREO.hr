import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import type { PlanningData } from "../../api/types";
import { monthLabel } from "../../components/format";
import { ErrorAlert, Loading, SelectField } from "../../components/ui";

/** Jahresvorschau (§7.1): nur aggregierte Zahlen je Monat und Bereich, keine Namen. */
export function PlanningPage() {
  const { can } = useAuth();
  const thisYear = new Date().getFullYear();
  const [year, setYear] = useState("");
  const [byMeasure, setByMeasure] = useState(false);
  const q = useQuery({
    queryKey: ["planning", year, byMeasure],
    queryFn: () =>
      api.get<PlanningData>(`/planning/preview?by_measure=${byMeasure}${year ? `&year=${year}` : ""}`),
  });
  const rows = new Map<string, { label: string; counts: Record<string, number> }>();
  for (const c of q.data?.cells ?? []) {
    const key = `${c.org_unit_name}|${c.measure_code ?? ""}`;
    const row = rows.get(key) ?? {
      label: c.measure_code ? `${c.org_unit_name} – ${c.measure_code} ${c.measure_title}` : c.org_unit_name,
      counts: {},
    };
    row.counts[c.month] = (row.counts[c.month] ?? 0) + c.count;
    rows.set(key, row);
  }
  const months = q.data?.months ?? [];
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Jahresvorschau</h1>
          <p className="muted">
            Anstehende Maßnahmen je Monat und Bereich als Zählwerte – zur Planung von Untersuchungstagen.
            Personen werden hier nicht angezeigt.
          </p>
        </div>
        {can("plan.read") && (
          <Link className="btn primary" to="/jahresplanung">
            Zur Jahresplanung
          </Link>
        )}
      </div>
      <div className="card">
        <div className="filter-bar">
          <SelectField
            label="Zeitraum"
            value={year}
            onChange={setYear}
            options={[
              { value: "", label: "Nächste 12 Monate" },
              ...[thisYear, thisYear + 1].map((y) => ({ value: String(y), label: `Kalenderjahr ${y}` })),
            ]}
          />
          <label className="check">
            <input type="checkbox" checked={byMeasure} onChange={(e) => setByMeasure(e.target.checked)} />
            <span>Nach Maßnahme aufschlüsseln</span>
          </label>
        </div>
        <ErrorAlert error={q.error} />
        {q.isLoading ? (
          <Loading />
        ) : q.data ? (
          <>
            <p>
              Bereits überfällig: {q.data.overdue_total} · ohne berechenbare Fälligkeit (Klärfälle):{" "}
              {q.data.undated}
            </p>
            <div className="table-wrap" role="region" aria-label="Jahresvorschau je Monat" tabIndex={0}>
              <table className="plan-table">
                <caption className="sr-only">Anstehende Maßnahmen je Monat</caption>
                <thead>
                  <tr>
                    <th scope="col">Bereich</th>
                    {months.map((m) => (
                      <th scope="col" key={m} className="num">
                        {monthLabel(m)}
                      </th>
                    ))}
                    <th scope="col" className="num">
                      Summe
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {[...rows.values()].map((r) => (
                    <tr key={r.label}>
                      <th scope="row">{r.label}</th>
                      {months.map((m) => (
                        <td key={m} className="num">
                          {r.counts[m] ?? ""}
                        </td>
                      ))}
                      <td className="num">{Object.values(r.counts).reduce((a, b) => a + b, 0)}</td>
                    </tr>
                  ))}
                  {rows.size === 0 && (
                    <tr>
                      <td colSpan={months.length + 2} className="muted">
                        Im Zeitraum stehen keine Maßnahmen an.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </div>
    </>
  );
}
