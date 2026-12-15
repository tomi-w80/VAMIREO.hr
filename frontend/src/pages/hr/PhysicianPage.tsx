import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { PhysicianCase, PhysicianCompletion } from "../../api/types";
import { MEASURE_TYPES, formatDate, formatDateTime, todayBerlin } from "../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { orNull } from "./common";

/** Betriebsarzt: datensparsame Liste der Fälle der eigenen Dienste und Quittierung am Arbeitsplatz (§4, §7.2). */
export function PhysicianPage() {
  const [q, setQ] = useState("");
  const list = useQuery({
    queryKey: ["physician-cases", q],
    queryFn: () => api.get<PhysicianCase[]>(`/physician/cases${q ? `?q=${encodeURIComponent(q)}` : ""}`),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Betriebsarzt</h1>
          <p className="muted">
            Offene Vorsorgefälle Ihrer Dienste. Sie sehen nur die für die Durchführung nötigen Angaben;
            quittiert wird nur die Durchführung – keine Diagnosen oder Befunde.
          </p>
        </div>
        <div className="row">
          <Link className="btn primary" to="/betriebsarzt/mobil">
            QR-Code scannen
          </Link>
          <Link className="btn" to="/betriebsarzt/mobil?ansicht=termine">
            Meine Termine
          </Link>
        </div>
      </div>
      <div className="card">
        <Field
          label="Person suchen"
          type="search"
          placeholder="Name oder Personalnummer"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <ErrorAlert error={list.error} />
        {list.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Offene Fälle" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Person</th>
                  <th>Personalnummer</th>
                  <th>Maßnahme</th>
                  <th>Art</th>
                  <th>Fällig</th>
                  <th>Zuletzt quittiert</th>
                </tr>
              </thead>
              <tbody>
                {list.data?.map((c) => {
                  const last = c.completions.find((x) => !x.superseded_at);
                  return (
                    <tr key={c.id}>
                      <td>
                        <Link to={`/betriebsarzt/${c.id}`}>{c.employee_name}</Link>
                      </td>
                      <td>{c.personnel_number}</td>
                      <td>{c.measure_title}</td>
                      <td>{MEASURE_TYPES[c.type]}</td>
                      <td>{formatDate(c.due_date)}</td>
                      <td>{last ? formatDate(last.performed_on) : "–"}</td>
                    </tr>
                  );
                })}
                {list.data?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Keine offenen Fälle Ihrer Dienste{q ? " für diese Suche" : ""}.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}

export function PhysicianCasePage() {
  const { id = "" } = useParams();
  const q = useQuery({
    queryKey: ["physician-case", id],
    queryFn: () => api.get<PhysicianCase>(`/physician/cases/${id}`),
  });
  const [correcting, setCorrecting] = useState<PhysicianCompletion | null>(null);
  const [done, setDone] = useState(false);
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  const c = q.data;
  return (
    <>
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/betriebsarzt">Betriebsarzt</Link> ›
          </p>
          <h1>{c.employee_name}</h1>
          <p className="muted">
            Personalnummer {c.personnel_number} · {c.measure_title} ({MEASURE_TYPES[c.type]}) · fällig{" "}
            {formatDate(c.due_date)}
          </p>
        </div>
      </div>
      {done && (
        <Alert kind="ok">
          Die Durchführung ist quittiert. Die Personalabteilung sieht den Eintrag sofort.
        </Alert>
      )}
      <div className="grid grid-2">
        <section className="card" aria-labelledby="quittieren">
          <h2 id="quittieren">Durchführung quittieren</h2>
          <CompletionForm caseId={c.id} onDone={() => setDone(true)} />
        </section>
        <section className="card" aria-labelledby="bisher">
          <h2 id="bisher">Bisherige Quittierungen</h2>
          {c.completions.length === 0 ? (
            <p className="muted">Noch keine Quittierung.</p>
          ) : (
            <ul className="timeline">
              {c.completions.map((x) => (
                <li key={x.id} className={x.superseded_at ? "superseded" : undefined}>
                  <strong>{formatDate(x.performed_on)}</strong>
                  {x.next_date ? ` · nächster Termin ${formatDate(x.next_date)}` : ""}
                  <div className="small muted">
                    erfasst {formatDateTime(x.created_at)}
                    {x.own ? " (von Ihnen)" : ""}
                  </div>
                  {x.own && !x.superseded_at && (
                    <button className="link-btn" onClick={() => setCorrecting(x)}>
                      Berichtigen oder zurücknehmen
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
      {correcting && <CorrectDialog caseId={c.id} comp={correcting} onClose={() => setCorrecting(null)} />}
    </>
  );
}

function CompletionForm({ caseId, onDone }: { caseId: string; onDone: () => void }) {
  const [performed, setPerformed] = useState(todayBerlin());
  const [mode, setMode] = useState("keine_angabe");
  const [next, setNext] = useState("");
  // Schlüssel je Formularaufruf: doppeltes Absenden erzeugt keinen zweiten Eintrag (A20)
  const [key] = useState(() => crypto.randomUUID());
  const save = useAction(
    (body: object) => api.post(`/physician/cases/${caseId}/completions`, body),
    [["physician-case"], ["physician-cases"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      performed_on: performed,
      next_date_mode: mode,
      next_date: mode === "datum" ? orNull(next) : null,
      idempotency_key: key,
    };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onDone();
  }
  return (
    <form onSubmit={submit}>
      <ErrorAlert error={save.error} />
      <Field
        label="Durchgeführt am"
        type="date"
        value={performed}
        max={todayBerlin()}
        onChange={(e) => setPerformed(e.target.value)}
        required
      />
      <SelectField
        label="Nächster Termin"
        value={mode}
        onChange={setMode}
        options={[
          { value: "keine_angabe", label: "Keine Angabe – regelhafte Frist gilt" },
          { value: "datum", label: "Datum angeben" },
        ]}
      />
      {mode === "datum" && (
        <Field
          label="Nächster Termin"
          type="date"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          required
          hint="Ein früherer Termin hat Vorrang vor der regelhaften Frist."
        />
      )}
      <button className="btn primary" type="submit" disabled={save.isPending}>
        Durchführung bestätigen
      </button>
    </form>
  );
}

function CorrectDialog({
  caseId,
  comp,
  onClose,
}: {
  caseId: string;
  comp: PhysicianCompletion;
  onClose: () => void;
}) {
  const [reason, setReason] = useState("");
  const [withdraw, setWithdraw] = useState(false);
  const [performed, setPerformed] = useState(comp.performed_on);
  const run = useAction(
    (body: object) => api.post(`/physician/cases/${caseId}/completions/${comp.id}/correct`, body),
    [["physician-case"], ["physician-cases"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      reason,
      withdraw,
      data: withdraw
        ? null
        : { performed_on: performed, next_date_mode: comp.next_date_mode, next_date: comp.next_date },
    };
    if (
      await run.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title="Quittierung berichtigen" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={run.error} />
        <Field
          label="Grund"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          required
          minLength={5}
          maxLength={300}
        />
        <label className="check">
          <input type="checkbox" checked={withdraw} onChange={(e) => setWithdraw(e.target.checked)} />
          <span>Quittierung zurücknehmen</span>
        </label>
        {!withdraw && (
          <Field
            label="Durchgeführt am"
            type="date"
            value={performed}
            max={todayBerlin()}
            onChange={(e) => setPerformed(e.target.value)}
            required
          />
        )}
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={run.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}
