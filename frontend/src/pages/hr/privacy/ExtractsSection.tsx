import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api, downloadPost } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { RecordExtract } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { EXTRACT_KINDS, formatDateTime } from "../../../components/format";
import { Dialog, ErrorAlert, Field, TextArea } from "../../../components/ui";

/** Auszug der Vorsorgekartei beim Ausscheiden, Verzicht und Export für Behörden (§9). */
export function ExtractsSection({
  employeeId,
  invalidate = [],
}: {
  employeeId: string;
  invalidate?: string[][];
}) {
  const { can } = useAuth();
  const qc = useQueryClient();
  const key = ["extracts", employeeId];
  const q = useQuery({
    queryKey: key,
    queryFn: () => api.get<RecordExtract[]>(`/privacy/employees/${employeeId}/extracts`),
  });
  const [dialog, setDialog] = useState<"behoerde" | "verzicht" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const refresh = () => [key, ...invalidate].forEach((k) => qc.invalidateQueries({ queryKey: k }));
  async function extract() {
    setBusy(true);
    setError(null);
    try {
      await downloadPost(`/privacy/employees/${employeeId}/extracts`, { kind: "auszug" });
      refresh();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="card" aria-labelledby={`auszug-${employeeId}`}>
      <div className="row space-between">
        <h2 id={`auszug-${employeeId}`}>Auszug der Vorsorgekartei</h2>
        <div className="row">
          {can("record.extract") && (
            <>
              <button className="btn" type="button" disabled={busy} onClick={extract}>
                Auszug erstellen (PDF)
              </button>
              <button className="btn" type="button" onClick={() => setDialog("verzicht")}>
                Verzicht dokumentieren
              </button>
            </>
          )}
          {can("record.authority") && (
            <button className="btn" type="button" onClick={() => setDialog("behoerde")}>
              Export für Behörde
            </button>
          )}
        </div>
      </div>
      <p className="muted small">
        Beim Ausscheiden erhält die Person einen Auszug ihrer Vorsorgedaten (ohne Befunde). Der Export für
        Behörden enthält keine Rückmeldungen zu Angeboten und nur auf Anordnung. Jede Erstellung wird
        protokolliert.
      </p>
      <ErrorAlert error={error ?? q.error} />
      {q.data && q.data.length > 0 ? (
        <div className="table-wrap" role="region" aria-label="Erstellte Auszüge" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Zeitpunkt</th>
                <th>Art</th>
                <th>Angaben</th>
                <th>Erstellt von</th>
              </tr>
            </thead>
            <tbody>
              {q.data.map((x) => (
                <tr key={x.id}>
                  <td>{formatDateTime(x.created_at)}</td>
                  <td>{EXTRACT_KINDS[x.kind] ?? x.kind}</td>
                  <td className="small">
                    {[x.authority, x.reference, x.note].filter(Boolean).join(" · ") || "–"}
                    {x.sha256 && (
                      <div className="muted mono" title="Prüfsumme (SHA-256) der erzeugten Datei">
                        SHA-256 {x.sha256.slice(0, 16)}…
                      </div>
                    )}
                  </td>
                  <td>{x.created_by_name ?? "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        !q.isLoading && <p className="muted">Noch kein Auszug erstellt und kein Verzicht dokumentiert.</p>
      )}
      {dialog && (
        <ExtractDialog
          kind={dialog}
          employeeId={employeeId}
          onClose={() => setDialog(null)}
          onDone={() => {
            setDialog(null);
            refresh();
          }}
        />
      )}
    </section>
  );
}

function ExtractDialog({
  kind,
  employeeId,
  onClose,
  onDone,
}: {
  kind: "behoerde" | "verzicht";
  employeeId: string;
  onClose: () => void;
  onDone: () => void;
}) {
  const [authority, setAuthority] = useState("");
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<unknown>(null);
  const waive = useAction(
    (body: object) => api.post(`/privacy/employees/${employeeId}/extracts`, body),
    [["extracts", employeeId]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      if (kind === "verzicht") await waive.mutateAsync({ kind, note });
      else
        await downloadPost(`/privacy/employees/${employeeId}/extracts`, {
          kind,
          authority,
          reference,
          note: note || null,
        });
      onDone();
    } catch (err) {
      setError(err);
    }
  }
  return (
    <Dialog
      open
      title={kind === "verzicht" ? "Verzicht auf den Auszug" : "Export für eine Behörde"}
      onClose={onClose}
    >
      <form onSubmit={submit}>
        <ErrorAlert error={error} />
        {kind === "behoerde" && (
          <>
            <Field
              label="Behörde"
              value={authority}
              maxLength={200}
              onChange={(e) => setAuthority(e.target.value)}
              required
            />
            <Field
              label="Aktenzeichen der Anordnung"
              value={reference}
              maxLength={100}
              onChange={(e) => setReference(e.target.value)}
              required
            />
          </>
        )}
        <TextArea
          label={
            kind === "verzicht"
              ? "Vermerk (z. B. wann und wie der Verzicht erklärt wurde)"
              : "Vermerk (optional)"
          }
          value={note}
          onChange={setNote}
          maxLength={300}
          required={kind === "verzicht"}
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={waive.isPending}>
            {kind === "verzicht" ? "Verzicht dokumentieren" : "Export erstellen (PDF)"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
