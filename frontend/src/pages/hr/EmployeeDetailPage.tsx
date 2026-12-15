import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { CaseListItem, Employee, EmployeeProfile } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { EMPLOYEE_STATUS, MEASURE_TYPES, formatDate, todayBerlin } from "../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { EmployeeFields, fromEmployee, toBody } from "./EmployeeForm";
import { ExtractsSection } from "./privacy/ExtractsSection";
import { Light, orNull, useProfiles } from "./common";

const INVALIDATE = [["employee"], ["employees"], ["cases"], ["dashboard"]];

export function EmployeeDetailPage() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["employee", id], queryFn: () => api.get<Employee>(`/employees/${id}`) });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  return <EmployeeView key={q.data.version} e={q.data} />;
}

function EmployeeView({ e }: { e: Employee }) {
  const { can } = useAuth();
  const [editing, setEditing] = useState(false);
  const [f, setF] = useState(fromEmployee(e));
  const [assignOpen, setAssignOpen] = useState(false);
  const [ending, setEnding] = useState<EmployeeProfile | null>(null);
  const save = useAction((body: object) => api.put<Employee>(`/employees/${e.id}`, body), INVALIDATE);
  async function submit(ev: FormEvent) {
    ev.preventDefault();
    if (
      await save.mutateAsync({ ...toBody(f), version: e.version }).then(
        () => true,
        () => false,
      )
    )
      setEditing(false);
  }
  return (
    <>
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/beschaeftigte">Beschäftigte</Link> ›
          </p>
          <h1>
            {e.first_name} {e.last_name}
          </h1>
          <p className="muted">
            Personalnummer {e.personnel_number} · {EMPLOYEE_STATUS[e.status]}
            {e.org_unit_name ? ` · ${e.org_unit_name}` : ""}
          </p>
        </div>
        {e.can_manage && !editing && (
          <button className="btn" onClick={() => setEditing(true)}>
            Stammdaten bearbeiten
          </button>
        )}
      </div>
      {e.clarifications.length > 0 && (
        <Alert kind="warn">
          <strong>Klärungsbedarf:</strong> {e.clarifications.join(" · ")}
        </Alert>
      )}
      {editing ? (
        <form className="card" onSubmit={submit}>
          <ErrorAlert error={save.error} />
          <EmployeeFields f={f} setF={setF} error={save.error} />
          <p className="muted small">
            Mit einem Beschäftigungsende in der Vergangenheit gilt die Person als ausgeschieden; ihre
            Vorsorgefälle werden beendet bzw. als nachgehende Vorsorge fortgeführt.
          </p>
          <div className="row end">
            <button className="btn" type="button" onClick={() => setEditing(false)}>
              Abbrechen
            </button>
            <button className="btn primary" type="submit" disabled={save.isPending}>
              Speichern
            </button>
          </div>
        </form>
      ) : (
        <section className="card" aria-labelledby="stamm">
          <h2 id="stamm">Stammdaten</h2>
          <dl className="codes">
            <dt>E-Mail</dt>
            <dd>{e.email ?? "–"}</dd>
            <dt>Anschrift</dt>
            <dd>
              {[e.street, [e.postal_code, e.city].filter(Boolean).join(" ")].filter(Boolean).join(", ") ||
                "–"}
            </dd>
            <dt>Standort</dt>
            <dd>{e.location_name ?? "–"}</dd>
            <dt>Beschäftigung</dt>
            <dd>
              {formatDate(e.employment_start)} bis {e.employment_end ? formatDate(e.employment_end) : "offen"}
            </dd>
          </dl>
        </section>
      )}

      <section className="card" aria-labelledby="profile">
        <div className="row space-between">
          <h2 id="profile">Tätigkeitsprofile</h2>
          {e.can_manage && e.status !== "ausgeschieden" && (
            <button className="btn" onClick={() => setAssignOpen(true)}>
              Profil zuordnen
            </button>
          )}
        </div>
        {e.profiles.length === 0 ? (
          <p className="muted">Kein Tätigkeitsprofil zugeordnet.</p>
        ) : (
          <div className="table-wrap" role="region" aria-label="Tätigkeitsprofile" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Profil</th>
                  <th>Tätigkeitsbeginn</th>
                  <th>Ende</th>
                  <th>Status</th>
                  {e.can_manage && <th>Aktionen</th>}
                </tr>
              </thead>
              <tbody>
                {e.profiles.map((p) => (
                  <tr key={p.id}>
                    <td>
                      {p.profile_name}
                      {p.is_primary && <span className="muted"> (Haupttätigkeit)</span>}
                    </td>
                    <td>{formatDate(p.valid_from)}</td>
                    <td>{formatDate(p.valid_until)}</td>
                    <td>{p.active ? "Aktiv" : "Beendet"}</td>
                    {e.can_manage && (
                      <td className="actions">
                        {p.active && (
                          <button className="link-btn" onClick={() => setEnding(p)}>
                            Beenden
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {e.can_read_cases && <EmployeeCases id={e.id} canCreate={can("case.manage")} />}
      {(can("record.extract") || can("record.authority")) && <ExtractsSection employeeId={e.id} />}
      {e.status === "ausgeschieden" && can("deletion.execute") && (
        <p>
          <Link to={`/loeschpruefung/${e.id}`}>Löschprüfung für diese Person öffnen</Link>
        </p>
      )}
      {assignOpen && <AssignDialog e={e} onClose={() => setAssignOpen(false)} />}
      {ending && <EndProfileDialog e={e} ep={ending} onClose={() => setEnding(null)} />}
    </>
  );
}

function EmployeeCases({ id, canCreate }: { id: string; canCreate: boolean }) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ["cases", `employee_id=${id}&worklist=alle`],
    queryFn: () => api.get<CaseListItem[]>(`/cases?employee_id=${id}`),
  });
  const ended = useQuery({
    queryKey: ["cases", `employee_id=${id}&worklist=beendet`],
    queryFn: () => api.get<CaseListItem[]>(`/cases?employee_id=${id}&worklist=beendet`),
  });
  const rows = [...(q.data ?? []), ...(ended.data ?? [])];
  return (
    <section className="card" aria-labelledby="faelle">
      <div className="row space-between">
        <h2 id="faelle">Vorsorgefälle</h2>
        {canCreate && (
          <button className="btn" onClick={() => setOpen(true)}>
            Individuellen Fall anlegen
          </button>
        )}
      </div>
      <ErrorAlert error={q.error} />
      {q.isLoading ? (
        <Loading />
      ) : rows.length === 0 ? (
        <p className="muted">Keine Vorsorgefälle.</p>
      ) : (
        <div className="table-wrap" role="region" aria-label="Vorsorgefälle der Person" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Maßnahme</th>
                <th>Art</th>
                <th>Fällig</th>
                <th>Ampel</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id}>
                  <td>
                    <Link to={`/faelle/${c.id}`}>{c.measure_title}</Link>
                  </td>
                  <td>{MEASURE_TYPES[c.type]}</td>
                  <td>{formatDate(c.due_date)}</td>
                  <td>
                    <Light value={c.light} short />
                  </td>
                  <td>
                    {c.status === "beendet" ? "Beendet" : c.status === "nachgehend" ? "Nachgehend" : "Aktiv"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && <IndividualCaseDialog employeeId={id} onClose={() => setOpen(false)} />}
    </section>
  );
}

function IndividualCaseDialog({ employeeId, onClose }: { employeeId: string; onClose: () => void }) {
  const measures = useQuery({
    queryKey: ["catalog", "measures"],
    queryFn: () => api.get<import("../../api/types").Measure[]>("/catalog/measures"),
  });
  const [measure, setMeasure] = useState("");
  const [reason, setReason] = useState("");
  const [start, setStart] = useState("");
  const [target, setTarget] = useState("");
  const save = useAction((body: object) => api.post("/cases", body), INVALIDATE);
  async function submit(ev: FormEvent) {
    ev.preventDefault();
    const body = {
      employee_id: employeeId,
      measure_id: measure,
      reason,
      activity_start: orNull(start),
      target_date: orNull(target),
    };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  const released = (measures.data ?? []).filter((m) => m.status === "freigegeben");
  return (
    <Dialog open title="Individuellen Vorsorgefall anlegen" onClose={onClose}>
      <form onSubmit={submit}>
        <p className="muted small">
          Für Anlässe außerhalb der Tätigkeitsprofile, z. B. Wunschvorsorge. Der Anlass ist Pflicht;
          medizinische Angaben gehören nicht hierher.
        </p>
        <ErrorAlert error={save.error} />
        <SelectField
          label="Maßnahme"
          value={measure}
          onChange={setMeasure}
          required
          options={[
            { value: "", label: "Bitte wählen" },
            ...released.map((m) => ({ value: m.id, label: `${m.code} – ${m.title}` })),
          ]}
        />
        <Field
          label="Anlass"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          required
          minLength={5}
          maxLength={500}
        />
        <Field
          label="Beginn der Tätigkeit (falls zutreffend)"
          type="date"
          value={start}
          onChange={(e) => setStart(e.target.value)}
        />
        <Field label="Wunschtermin" type="date" value={target} onChange={(e) => setTarget(e.target.value)} />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending || !measure}>
            Anlegen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function AssignDialog({ e, onClose }: { e: Employee; onClose: () => void }) {
  const profiles = useProfiles();
  const [profile, setProfile] = useState("");
  const [from, setFrom] = useState(e.employment_start ?? todayBerlin());
  const [primary, setPrimary] = useState(e.profiles.every((p) => !p.active));
  const save = useAction((body: object) => api.post(`/employees/${e.id}/profiles`, body), INVALIDATE);
  async function submit(ev: FormEvent) {
    ev.preventDefault();
    const body = { profile_id: profile, valid_from: orNull(from), is_primary: primary };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  const released = (profiles.data ?? []).filter((p) => p.released);
  return (
    <Dialog open title="Tätigkeitsprofil zuordnen" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <SelectField
          label="Tätigkeitsprofil"
          value={profile}
          onChange={setProfile}
          required
          options={[
            { value: "", label: "Bitte wählen" },
            ...released.map((p) => ({ value: p.id, label: p.name })),
          ]}
        />
        <Field
          label="Beginn der Tätigkeit"
          type="date"
          value={from}
          onChange={(ev) => setFrom(ev.target.value)}
          hint="Liegt der Beginn in der Vergangenheit, entsteht ein Klärfall „Historie unbekannt“."
        />
        <label className="check">
          <input type="checkbox" checked={primary} onChange={(ev) => setPrimary(ev.target.checked)} />
          <span>Haupttätigkeit</span>
        </label>
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending || !profile}>
            Zuordnen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function EndProfileDialog({ e, ep, onClose }: { e: Employee; ep: EmployeeProfile; onClose: () => void }) {
  const [until, setUntil] = useState(todayBerlin());
  const save = useAction(
    (body: object) => api.post(`/employees/${e.id}/profiles/${ep.id}/end`, body),
    INVALIDATE,
  );
  async function submit(ev: FormEvent) {
    ev.preventDefault();
    if (
      await save.mutateAsync({ valid_until: until }).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title={`Profil „${ep.profile_name}“ beenden`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field
          label="Letzter Tag der Tätigkeit"
          type="date"
          value={until}
          onChange={(ev) => setUntil(ev.target.value)}
          required
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Beenden
          </button>
        </div>
      </form>
    </Dialog>
  );
}
