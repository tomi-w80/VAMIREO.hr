import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { Inspection, InspectionResult } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { formatDateTime } from "../../../components/format";
import { Alert, ErrorAlert, Field, fieldError } from "../../../components/ui";
import { DocumentView } from "./DocumentView";

/** Anlassbezogenes Lesen für den Datenschutz: eine Person, mit Anlass, jede Einsicht protokolliert. */
export function InspectionPage() {
  const { can } = useAuth();
  const [number, setNumber] = useState("");
  const [reason, setReason] = useState("");
  const [reference, setReference] = useState("");
  const [result, setResult] = useState<InspectionResult | null>(null);
  const run = useAction(
    (body: object) => api.post<InspectionResult>("/privacy/inspections", body),
    [["inspections"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await run
      .mutateAsync({ personnel_number: number, reason, reference: reference || null })
      .catch(() => null);
    if (r) setResult(r);
  }
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Prüfeinsicht</h1>
          <p className="muted">
            Lesender Einblick in die Vorsorgekartei einer einzelnen Person, nur mit dokumentiertem Anlass (z.
            B. Auskunftsersuchen, Beschwerde, Kontrolle). Jede Einsicht wird mit Anlass protokolliert und ist
            für die Personalabteilung sichtbar.
          </p>
        </div>
      </div>
      {can("privacy.inspect") && (
        <section className="card" aria-labelledby="einsicht">
          <h2 id="einsicht">Einsicht nehmen</h2>
          <form onSubmit={submit}>
            <ErrorAlert error={run.error} />
            <div className="grid grid-2">
              <Field
                label="Personalnummer"
                value={number}
                maxLength={50}
                autoComplete="off"
                error={fieldError(run.error, "personnel_number")}
                onChange={(e) => setNumber(e.target.value)}
                required
              />
              <Field
                label="Aktenzeichen (optional)"
                value={reference}
                maxLength={100}
                onChange={(e) => setReference(e.target.value)}
              />
            </div>
            <Field
              label="Anlass der Einsicht"
              value={reason}
              maxLength={300}
              error={fieldError(run.error, "reason")}
              onChange={(e) => setReason(e.target.value)}
              required
            />
            <div className="row end">
              <button className="btn primary" type="submit" disabled={run.isPending}>
                Einsicht nehmen
              </button>
            </div>
          </form>
        </section>
      )}
      {result && (
        <section className="card" aria-label="Ergebnis der Einsicht">
          <Alert kind="info">
            Einsicht protokolliert am {formatDateTime(result.inspection.created_at)}:{" "}
            {result.inspection.reason}
          </Alert>
          <DocumentView doc={result.record} />
        </section>
      )}
      <InspectionLog />
    </>
  );
}

function InspectionLog() {
  const q = useQuery({
    queryKey: ["inspections"],
    queryFn: () => api.get<Inspection[]>("/privacy/inspections"),
  });
  return (
    <section className="card" aria-labelledby="einsichten">
      <h2 id="einsichten">Protokoll der Prüfeinsichten</h2>
      <p className="muted small">Ohne Namen der eingesehenen Personen; Zuordnung über die interne Kennung.</p>
      <ErrorAlert error={q.error} />
      <div className="table-wrap" role="region" aria-labelledby="einsichten" tabIndex={0}>
        <table>
          <thead>
            <tr>
              <th>Zeitpunkt</th>
              <th>Durch</th>
              <th>Anlass</th>
              <th>Aktenzeichen</th>
              <th>Kennung der Person</th>
            </tr>
          </thead>
          <tbody>
            {q.data?.map((i) => (
              <tr key={i.id}>
                <td>{formatDateTime(i.created_at)}</td>
                <td>{i.user_name ?? "–"}</td>
                <td>{i.reason}</td>
                <td>{i.reference ?? "–"}</td>
                <td className="mono small">{i.employee_id ? i.employee_id.slice(0, 8) : "gelöscht"}</td>
              </tr>
            ))}
            {q.data?.length === 0 && (
              <tr>
                <td colSpan={5} className="muted">
                  Noch keine Prüfeinsicht.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
