import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { ImportResult } from "../../api/types";
import { Alert, ErrorAlert } from "../../components/ui";

const ACTIONS: Record<string, string> = {
  neu: "Neu",
  aktualisieren: "Aktualisieren",
  unverändert: "Unverändert",
  fehler: "Fehler",
};

/** CSV-Import mit Vorschau, Spaltenzuordnung und Fehlerliste (§3.1). Übernommen wird erst nach Bestätigung. */
export function ImportPage() {
  const [file, setFile] = useState<File | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [result, setResult] = useState<ImportResult | null>(null);
  const run = useAction(
    ({ apply }: { apply: boolean }) => {
      const fd = new FormData();
      fd.append("file", file as File);
      fd.append("mapping", JSON.stringify(mapping));
      fd.append("apply", apply ? "true" : "false");
      return api.post<ImportResult>("/employees/import", fd);
    },
    [["employees"], ["cases"], ["dashboard"]],
  );
  async function preview(e: FormEvent) {
    e.preventDefault();
    const r = await run.mutateAsync({ apply: false }).catch(() => null);
    if (r) {
      setResult(r);
      setMapping(r.mapping);
    }
  }
  async function apply() {
    const r = await run.mutateAsync({ apply: true }).catch(() => null);
    if (r) setResult(r);
  }
  const errors = result?.rows.filter((r) => r.action === "fehler").length ?? 0;
  return (
    <>
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/beschaeftigte">Beschäftigte</Link> ›
          </p>
          <h1>Beschäftigte importieren</h1>
          <p className="muted">
            CSV-Datei (Trennzeichen Semikolon oder Komma, UTF-8 oder Windows-1252, höchstens 2 MB und 5.000
            Zeilen). Erkennung über die Personalnummer; Tätigkeitsprofile werden nur ergänzt, nie entfernt.
          </p>
        </div>
      </div>
      <form className="card" onSubmit={preview}>
        <div className="field">
          <label htmlFor="csv">CSV-Datei</label>
          <input
            id="csv"
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setResult(null);
              setMapping({});
            }}
            required
          />
        </div>
        {result && (
          <fieldset>
            <legend>Spaltenzuordnung</legend>
            <div className="grid grid-2">
              {Object.entries(result.fields).map(([key, label]) => (
                <div className="field" key={key}>
                  <label htmlFor={`map-${key}`}>{label}</label>
                  <select
                    id={`map-${key}`}
                    value={mapping[key] ?? ""}
                    onChange={(e) => setMapping({ ...mapping, [key]: e.target.value })}
                  >
                    <option value="">nicht übernehmen</option>
                    {result.headers.map((h) => (
                      <option key={h} value={h}>
                        {h}
                      </option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </fieldset>
        )}
        <ErrorAlert error={run.error} />
        <div className="row">
          <button className="btn" type="submit" disabled={!file || run.isPending}>
            {result ? "Vorschau aktualisieren" : "Vorschau erstellen"}
          </button>
          {result && !result.applied && result.rows.length > 0 && (
            <button className="btn primary" type="button" onClick={apply} disabled={run.isPending}>
              Fehlerfreie Zeilen übernehmen
            </button>
          )}
        </div>
      </form>
      {result && (
        <section className="card" aria-labelledby="vorschau">
          <h2 id="vorschau">{result.applied ? "Ergebnis" : "Vorschau"}</h2>
          {result.applied && (
            <Alert kind="ok">
              Übernommen: {result.summary.neu ?? 0} neu, {result.summary.aktualisieren ?? 0} aktualisiert.
              Fehlerhafte Zeilen ({errors}) wurden nicht übernommen.
            </Alert>
          )}
          {!result.applied && result.rows.length === 0 && (
            <Alert kind="warn">Bitte mindestens Personalnummer, Vorname und Nachname zuordnen.</Alert>
          )}
          {!result.applied && result.rows.length > 0 && (
            <p>
              {Object.entries(result.summary)
                .map(([k, v]) => `${ACTIONS[k] ?? k}: ${v}`)
                .join(" · ")}
            </p>
          )}
          <div className="table-wrap" role="region" aria-label="Importvorschau" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Zeile</th>
                  <th>Personalnummer</th>
                  <th>Ergebnis</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {result.rows.map((r) => (
                  <tr key={r.line}>
                    <td>{r.line}</td>
                    <td>{r.personnel_number ?? "–"}</td>
                    <td>
                      <span
                        className={`badge ${r.action === "fehler" ? "err" : r.action === "neu" ? "ok" : ""}`}
                      >
                        {ACTIONS[r.action]}
                      </span>
                    </td>
                    <td className="small">
                      {[
                        ...r.errors,
                        ...r.changes.map((c) => `Änderung: ${c}`),
                        ...r.profiles_added.map((p) => `Profil: ${p}`),
                      ].join(" · ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
