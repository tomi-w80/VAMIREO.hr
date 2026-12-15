import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { DeletionCandidate, DeletionLogEntry, DeletionReview } from "../../../api/types";
import { formatDate, formatDateTime, todayBerlin } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, TextArea } from "../../../components/ui";
import { Badge } from "../common";
import { ExtractsSection } from "./ExtractsSection";
import { itemsLabel } from "./RetentionPage";

/** Löschprüfung ausgeschiedener Beschäftigter (§9). Das System prüft, die Personalabteilung löscht. */
export function DeletionsPage() {
  const [dueOnly, setDueOnly] = useState(true);
  const q = useQuery({
    queryKey: ["deletions", dueOnly],
    queryFn: () => api.get<DeletionCandidate[]>(`/privacy/deletions?due_only=${dueOnly}`),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Löschprüfung</h1>
          <p className="muted">
            Ausgeschiedene Beschäftigte mit dem Ergebnis der Prüfung. Gelöscht wird erst, wenn alle Punkte
            erfüllt sind, und nur nach Bestätigung mit der Personalnummer.
          </p>
        </div>
      </div>
      <section className="card" aria-labelledby="kandidaten">
        <h2 id="kandidaten">Ausgeschiedene Beschäftigte</h2>
        <label className="check">
          <input type="checkbox" checked={dueOnly} onChange={(e) => setDueOnly(e.target.checked)} />
          Nur Personen mit abgelaufener Aufbewahrungsfrist
        </label>
        <ErrorAlert error={q.error} />
        {q.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-labelledby="kandidaten" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Personalnummer</th>
                  <th>Bereich</th>
                  <th>Ausgeschieden</th>
                  <th>Löschbar ab</th>
                  <th>Prüfung</th>
                </tr>
              </thead>
              <tbody>
                {q.data?.map((c) => (
                  <tr key={c.employee_id}>
                    <td>
                      <Link to={`/loeschpruefung/${c.employee_id}`}>{c.name}</Link>
                    </td>
                    <td>{c.personnel_number}</td>
                    <td>{c.org_unit_name ?? "–"}</td>
                    <td>{formatDate(c.employment_end)}</td>
                    <td>{c.due_on ? formatDate(c.due_on) : "Frist nicht freigegeben"}</td>
                    <td>
                      {c.ready ? (
                        <Badge kind="ok">bereit zur Löschung</Badge>
                      ) : (
                        <span className="small">offen: {c.open_checks.join("; ")}</span>
                      )}
                    </td>
                  </tr>
                ))}
                {q.data?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      {dueOnly
                        ? "Keine Person mit abgelaufener Frist."
                        : "Keine ausgeschiedenen Beschäftigten."}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

export function DeletionDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const q = useQuery({
    queryKey: ["deletions", "detail", id],
    queryFn: () => api.get<DeletionReview>(`/privacy/deletions/${id}`),
  });
  const [holdOpen, setHoldOpen] = useState(false);
  const [releasing, setReleasing] = useState<string | null>(null);
  const [execOpen, setExecOpen] = useState(false);
  const [done, setDone] = useState<DeletionLogEntry | null>(null);
  if (done)
    return (
      <>
        <h1>Löschprüfung</h1>
        <Alert kind="ok">
          Die Vorsorgekartei wurde gelöscht ({itemsLabel(done.items)}). Das Löschprotokoll enthält keine
          Namen.
        </Alert>
        <button className="btn" type="button" onClick={() => navigate("/loeschpruefung")}>
          Zur Löschprüfung
        </button>
      </>
    );
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const r = q.data;
  return (
    <>
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/loeschpruefung">Löschprüfung</Link> ›
          </p>
          <h1>{r.name}</h1>
          <p className="muted">
            Personalnummer {r.personnel_number}
            {r.org_unit_name ? ` · ${r.org_unit_name}` : ""} · ausgeschieden {formatDate(r.employment_end)}
            {r.due_on ? ` · löschbar ab ${formatDate(r.due_on)}` : ""}
          </p>
        </div>
        {r.ready && (
          <button className="btn danger" type="button" onClick={() => setExecOpen(true)}>
            Vorsorgekartei löschen
          </button>
        )}
      </div>
      <section className="card" aria-labelledby="pruefung">
        <h2 id="pruefung">Prüfung</h2>
        <ul className="checklist">
          {r.checks.map((c) => (
            <li key={c.key}>
              <Badge kind={c.ok ? "ok" : "warn"}>{c.ok ? "erfüllt" : "offen"}</Badge> {c.label}
              {c.detail && <span className="muted small"> – {c.detail}</span>}
            </li>
          ))}
        </ul>
      </section>
      <section className="card" aria-labelledby="sperren">
        <div className="row space-between">
          <h2 id="sperren">Löschsperren</h2>
          {r.can_manage_holds && (
            <button className="btn" type="button" onClick={() => setHoldOpen(true)}>
              Löschsperre setzen
            </button>
          )}
        </div>
        <p className="muted small">
          Für eine abweichende Aufbewahrungspflicht, z. B. ein laufendes Verfahren. Keine medizinischen
          Angaben.
        </p>
        {r.holds.length === 0 ? (
          <p className="muted">Keine aktive Löschsperre.</p>
        ) : (
          <ul>
            {r.holds.map((h) => (
              <li key={h.id}>
                {h.reason} – erneut prüfen am {formatDate(h.review_on)}{" "}
                <span className="muted small">
                  ({formatDateTime(h.created_at)}
                  {h.created_by_name ? `, ${h.created_by_name}` : ""})
                </span>{" "}
                {r.can_manage_holds && (
                  <button className="btn small" type="button" onClick={() => setReleasing(h.id)}>
                    Aufheben
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      <ExtractsSection employeeId={r.employee_id} invalidate={[["deletions"]]} />
      {holdOpen && <HoldDialog employeeId={r.employee_id} onClose={() => setHoldOpen(false)} />}
      {releasing && <ReleaseHoldDialog holdId={releasing} onClose={() => setReleasing(null)} />}
      {execOpen && (
        <ExecuteDialog review={r} onClose={() => setExecOpen(false)} onDone={(entry) => setDone(entry)} />
      )}
    </>
  );
}

function HoldDialog({ employeeId, onClose }: { employeeId: string; onClose: () => void }) {
  const [reason, setReason] = useState("");
  const [reviewOn, setReviewOn] = useState("");
  const save = useAction(
    (body: object) => api.post(`/privacy/deletions/${employeeId}/holds`, body),
    [["deletions"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await save.mutateAsync({ reason, review_on: reviewOn }).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title="Löschsperre setzen" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <TextArea
          label="Grund (ohne medizinische Angaben)"
          value={reason}
          onChange={setReason}
          maxLength={300}
          required
        />
        <Field
          label="Erneut prüfen am"
          type="date"
          min={todayBerlin()}
          value={reviewOn}
          onChange={(e) => setReviewOn(e.target.value)}
          required
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Sperre setzen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function ReleaseHoldDialog({ holdId, onClose }: { holdId: string; onClose: () => void }) {
  const [reason, setReason] = useState("");
  const save = useAction(
    (body: object) => api.post(`/privacy/holds/${holdId}/release`, body),
    [["deletions"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await save.mutateAsync({ reason }).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title="Löschsperre aufheben" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <TextArea label="Begründung" value={reason} onChange={setReason} maxLength={300} required />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Aufheben
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function ExecuteDialog({
  review,
  onClose,
  onDone,
}: {
  review: DeletionReview;
  onClose: () => void;
  onDone: (entry: DeletionLogEntry) => void;
}) {
  const [confirm, setConfirm] = useState("");
  const run = useAction(
    (body: object) => api.post<DeletionLogEntry>(`/privacy/deletions/${review.employee_id}/execute`, body),
    [["deletions"], ["employees"], ["cases"], ["dashboard"], ["deletion-log"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const entry = await run.mutateAsync({ confirm }).catch(() => null);
    if (entry) onDone(entry);
  }
  return (
    <Dialog open title="Vorsorgekartei endgültig löschen" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={run.error} />
        <Alert kind="warn">
          Gelöscht werden die Stammdaten, alle Vorsorgeanlässe, Quittierungen, Angebote, Bescheinigungen und
          Schreiben von {review.name}. Das lässt sich nicht rückgängig machen.
        </Alert>
        <Field
          label={`Zur Bestätigung die Personalnummer ${review.personnel_number} eingeben`}
          value={confirm}
          autoComplete="off"
          onChange={(e) => setConfirm(e.target.value)}
          required
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button
            className="btn danger"
            type="submit"
            disabled={run.isPending || confirm.trim() !== review.personnel_number}
          >
            Endgültig löschen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
