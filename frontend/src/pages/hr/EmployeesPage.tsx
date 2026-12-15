import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { Employee, EmployeeListItem } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { EMPLOYEE_STATUS, unitLabel } from "../../components/format";
import { Dialog, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { EmployeeFields, emptyEmployee, toBody, type EmployeeForm } from "./EmployeeForm";
import { Light } from "./common";

export function EmployeesPage() {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const units = useUnitOptions();
  const query = new URLSearchParams();
  if (q) query.set("q", q);
  for (const k of ["org_unit_id", "status"]) if (params.get(k)) query.set(k, params.get(k) as string);
  if (params.get("klaerfall")) query.set("clarification", "true");
  const list = useQuery({
    queryKey: ["employees", query.toString()],
    queryFn: () => api.get<EmployeeListItem[]>(`/employees?${query}`),
  });
  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v);
    else next.delete(k);
    setParams(next, { replace: true });
  };
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Beschäftigte</h1>
          <p className="muted">
            Stammdaten, Tätigkeitsprofile und Klärfälle. Gesundheitsdaten werden hier nicht gespeichert.
          </p>
        </div>
        {can("employee.manage") && (
          <div className="row">
            {can("employee.import") && (
              <Link className="btn" to="/beschaeftigte/import">
                CSV-Import
              </Link>
            )}
            <button className="btn primary" onClick={() => setCreateOpen(true)}>
              Person anlegen
            </button>
          </div>
        )}
      </div>
      <div className="card">
        <div className="filter-bar">
          <Field
            label="Suche"
            type="search"
            placeholder="Name oder Personalnummer"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <SelectField
            label="Organisationseinheit"
            value={params.get("org_unit_id") ?? ""}
            onChange={(v) => set("org_unit_id", v)}
            options={[
              { value: "", label: "Alle" },
              ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
            ]}
          />
          <SelectField
            label="Status"
            value={params.get("status") ?? ""}
            onChange={(v) => set("status", v)}
            options={[
              { value: "", label: "Alle" },
              ...Object.entries(EMPLOYEE_STATUS).map(([value, label]) => ({ value, label })),
            ]}
          />
          <label className="check">
            <input
              type="checkbox"
              checked={!!params.get("klaerfall")}
              onChange={(e) => set("klaerfall", e.target.checked ? "1" : "")}
            />
            <span>Nur mit Klärungsbedarf</span>
          </label>
        </div>
        <ErrorAlert error={list.error} />
        {list.isLoading ? (
          <Loading />
        ) : (
          <div
            className="table-wrap"
            role="region"
            aria-label="Beschäftigte"
            tabIndex={0}
            style={{ marginTop: 12 }}
          >
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Personalnummer</th>
                  <th>Bereich</th>
                  <th>Status</th>
                  <th>Tätigkeitsprofile</th>
                  <th>Vorsorge</th>
                  <th>Klärungsbedarf</th>
                </tr>
              </thead>
              <tbody>
                {list.data?.map((e) => (
                  <tr key={e.id}>
                    <td>
                      <Link to={`/beschaeftigte/${e.id}`}>
                        {e.last_name}, {e.first_name}
                      </Link>
                    </td>
                    <td>{e.personnel_number}</td>
                    <td>{e.org_unit_name ?? "–"}</td>
                    <td>{EMPLOYEE_STATUS[e.status]}</td>
                    <td>{e.profile_names.join(", ") || <span className="muted">keine</span>}</td>
                    <td>
                      <Light value={e.worst_light} short />
                    </td>
                    <td className="small">{e.clarifications.join(" · ")}</td>
                  </tr>
                ))}
                {list.data?.length === 0 && (
                  <tr>
                    <td colSpan={7} className="muted">
                      Keine Beschäftigten gefunden.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {createOpen && <CreateEmployeeDialog onClose={() => setCreateOpen(false)} />}
    </>
  );
}

function CreateEmployeeDialog({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate();
  const [f, setF] = useState<EmployeeForm>(emptyEmployee);
  const save = useAction((body: object) => api.post<Employee>("/employees", body), [["employees"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const created = await save.mutateAsync(toBody(f)).catch(() => null);
    if (created) navigate(`/beschaeftigte/${created.id}`);
  }
  return (
    <Dialog open title="Person anlegen" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <EmployeeFields f={f} setF={setF} error={save.error} />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Anlegen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
