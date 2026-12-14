import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { PlanDetail, PlanListItem } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { PLAN_STATUS, formatDateTime } from "../../../components/format";
import { Dialog, ErrorAlert, Field, Loading } from "../../../components/ui";
import { Badge } from "../common";

export function PlanStatusBadge({ status }: { status: string }) {
  const s = PLAN_STATUS[status] ?? { label: status, kind: "" as const };
  return <Badge kind={s.kind}>{s.label}</Badge>;
}

/** Übersicht der Jahrespläne (§7.1). */
export function AnnualPlansPage() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const plans = useQuery({ queryKey: ["plans"], queryFn: () => api.get<PlanListItem[]>("/plans") });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Jahresplanung</h1>
          <p className="muted">
            Praxistage, Zeitfenster und Ersatztermine je Kalenderjahr – abgestimmt mit Betriebsarzt und
            Arbeitsschutz, freigegeben durch die Personalabteilung. Fälligkeiten werden durch den Plan nicht
            verändert.
          </p>
        </div>
        {can("plan.manage") && (
          <button className="btn primary" type="button" onClick={() => setOpen(true)}>
            Jahresplan anlegen
          </button>
        )}
      </div>
      <div className="card">
        <ErrorAlert error={plans.error} />
        {plans.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Jahrespläne" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Jahr</th>
                  <th>Bezeichnung</th>
                  <th>Status</th>
                  <th className="num">Stand</th>
                  <th className="num">Einträge</th>
                  <th>Zuletzt freigegeben</th>
                </tr>
              </thead>
              <tbody>
                {plans.data?.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <Link to={`/jahresplanung/${p.id}`}>{p.year}</Link>
                    </td>
                    <td>{p.title}</td>
                    <td>
                      <PlanStatusBadge status={p.status} />
                    </td>
                    <td className="num">{p.revision}</td>
                    <td className="num">{p.items}</td>
                    <td>
                      {p.released_revision
                        ? `Stand ${p.released_revision}, ${formatDateTime(p.released_at)}`
                        : "noch nicht freigegeben"}
                    </td>
                  </tr>
                ))}
                {plans.data?.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      Noch kein Jahresplan angelegt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <CreatePlanDialog
        open={open}
        onClose={(id) => {
          setOpen(false);
          if (id) navigate(`/jahresplanung/${id}`);
        }}
      />
    </>
  );
}

function CreatePlanDialog({ open, onClose }: { open: boolean; onClose: (id?: string) => void }) {
  const [year, setYear] = useState(String(new Date().getFullYear() + 1));
  const [title, setTitle] = useState("");
  const create = useAction((body: object) => api.post<PlanDetail>("/plans", body), [["plans"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await create.mutateAsync({ year: Number(year), title: title.trim() || null }).catch(() => null);
    if (r) onClose(r.id);
  }
  return (
    <Dialog
      open={open}
      title="Jahresplan anlegen"
      onClose={() => {
        create.reset();
        onClose();
      }}
    >
      <form onSubmit={submit}>
        <ErrorAlert error={create.error} />
        <Field
          label="Kalenderjahr"
          type="number"
          min={2000}
          max={2100}
          value={year}
          onChange={(e) => setYear(e.target.value)}
          required
        />
        <Field
          label="Bezeichnung (optional)"
          value={title}
          maxLength={200}
          hint={`Ohne Angabe: „Jahresplanung ${year}“`}
          onChange={(e) => setTitle(e.target.value)}
        />
        <div className="row end">
          <button className="btn primary" type="submit" disabled={create.isPending}>
            Anlegen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
