import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { Impact, Measure, MeasureType, SyncResult } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { MEASURE_STATUS, MEASURE_TYPES, formatDateTime } from "../../../components/format";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  TextArea,
  fieldError,
} from "../../../components/ui";
import { Badge, orNull, useMeasures, useProviders } from "../common";

const INVALIDATE = [["catalog"], ["cases"], ["dashboard"]];

export function MeasuresPage() {
  const { can } = useAuth();
  const measures = useMeasures();
  const providers = useProviders();
  const [editing, setEditing] = useState<Measure | "new" | null>(null);
  const [statusFor, setStatusFor] = useState<Measure | null>(null);
  const manage = can("catalog.manage");
  const providerName = (id: string | null) => providers.data?.find((p) => p.id === id)?.name ?? "–";
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Maßnahmenkatalog</h1>
          <p className="muted">
            Versionierte Maßnahmen mit Fristen. Wirksam werden nur freigegebene Maßnahmen; eine Änderung der
            Fristregeln erzeugt eine neue Fassung, die erneut freigegeben werden muss.
          </p>
        </div>
        {manage && (
          <button className="btn primary" onClick={() => setEditing("new")}>
            Maßnahme anlegen
          </button>
        )}
      </div>
      <div className="card">
        <ErrorAlert error={measures.error} />
        {measures.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Maßnahmen" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Bezeichnung</th>
                  <th>Art</th>
                  <th>Fristen (Monate)</th>
                  <th>Dienst</th>
                  <th>Profile</th>
                  <th>Status</th>
                  {manage && <th>Aktionen</th>}
                </tr>
              </thead>
              <tbody>
                {measures.data?.map((m) => (
                  <tr key={m.id}>
                    <td className="mono">{m.code}</td>
                    <td>
                      {m.title}
                      <div className="small muted">
                        {m.hazard}
                        {m.subsequent ? " · nachgehende Vorsorge" : ""}
                        {m.is_vaccination_offer ? " · Impfangebot" : ""}
                      </div>
                    </td>
                    <td>{MEASURE_TYPES[m.type]}</td>
                    <td className="small">
                      Vorlauf {m.lead_months} · zweite {m.second_months ?? "–"} · weitere{" "}
                      {m.repeat_months ?? "–"}
                    </td>
                    <td>{providerName(m.provider_id)}</td>
                    <td className="small">{m.profile_names.join(", ") || "–"}</td>
                    <td>
                      <Badge kind={MEASURE_STATUS[m.status].kind}>{MEASURE_STATUS[m.status].label}</Badge>
                      <div className="small muted">
                        Fassung {m.revision}
                        {m.released_at ? `, freigegeben ${formatDateTime(m.released_at)}` : ""}
                      </div>
                    </td>
                    {manage && (
                      <td className="actions">
                        <button className="link-btn" onClick={() => setEditing(m)}>
                          Bearbeiten
                        </button>{" "}
                        <button className="link-btn" onClick={() => setStatusFor(m)}>
                          Status
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
                {measures.data?.length === 0 && (
                  <tr>
                    <td colSpan={8} className="muted">
                      Noch keine Maßnahmen angelegt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {editing && <MeasureDialog m={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      {statusFor && <StatusDialog m={statusFor} onClose={() => setStatusFor(null)} />}
    </>
  );
}

function MeasureDialog({ m, onClose }: { m: Measure | null; onClose: () => void }) {
  const providers = useProviders();
  const [f, setF] = useState({
    code: m?.code ?? "",
    title: m?.title ?? "",
    description: m?.description ?? "",
    hazard: m?.hazard ?? "",
    type: (m?.type ?? "pflicht") as MeasureType,
    subsequent: m?.subsequent ?? false,
    is_vaccination_offer: m?.is_vaccination_offer ?? false,
    is_health_offer: m?.is_health_offer ?? false,
    legal_basis: m?.legal_basis ?? "",
    gbu_reference: m?.gbu_reference ?? "",
    lead_months: String(m?.lead_months ?? 3),
    second_months: m ? String(m.second_months ?? "") : "12",
    repeat_months: m ? String(m.repeat_months ?? "") : "36",
    reminder_days: (m?.reminder_days ?? [90, 60, 30]).join(", "),
    provider_id: m?.provider_id ?? "",
    valid_from: m?.valid_from ?? "",
    valid_until: m?.valid_until ?? "",
  });
  const save = useAction(
    (body: object) =>
      m
        ? api.put(`/catalog/measures/${m.id}?version=${m.version}`, body)
        : api.post("/catalog/measures", body),
    INVALIDATE,
  );
  const num = (v: string) => (v.trim() ? Number(v) : null);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      ...f,
      description: orNull(f.description),
      legal_basis: orNull(f.legal_basis),
      gbu_reference: orNull(f.gbu_reference),
      lead_months: Number(f.lead_months),
      second_months: num(f.second_months),
      repeat_months: num(f.repeat_months),
      reminder_days: f.reminder_days
        .split(/[,;\s]+/)
        .filter(Boolean)
        .map(Number),
      provider_id: orNull(f.provider_id),
      valid_from: orNull(f.valid_from),
      valid_until: orNull(f.valid_until),
    };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  const text = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.value });
  const check = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setF({ ...f, [k]: e.target.checked });
  const err = (k: string) => fieldError(save.error, k);
  return (
    <Dialog open title={m ? `Maßnahme ${m.code} bearbeiten` : "Maßnahme anlegen"} onClose={onClose}>
      <form onSubmit={submit}>
        {m?.status === "freigegeben" && (
          <Alert kind="info">
            Änderungen an Art oder Fristen erzeugen eine neue Fassung im Status „Entwurf“; bis zur erneuten
            Freigabe gilt sie nicht für neue Fälle.
          </Alert>
        )}
        <ErrorAlert error={save.error} />
        <div className="grid grid-2">
          <Field
            label="Code"
            value={f.code}
            onChange={text("code")}
            required
            maxLength={50}
            error={err("code")}
          />
          <Field
            label="Bezeichnung"
            value={f.title}
            onChange={text("title")}
            required
            maxLength={200}
            error={err("title")}
          />
          <SelectField
            label="Art"
            value={f.type}
            onChange={(v) => setF({ ...f, type: v as MeasureType })}
            options={Object.entries(MEASURE_TYPES).map(([value, label]) => ({ value, label }))}
          />
          <Field
            label="Gefährdung bzw. Anlass"
            value={f.hazard}
            onChange={text("hazard")}
            maxLength={300}
            error={err("hazard")}
          />
          <Field
            label="Rechtsgrundlage"
            value={f.legal_basis}
            onChange={text("legal_basis")}
            maxLength={300}
            hint="z. B. ArbMedVV Anhang …"
          />
          <Field
            label="Bezug Gefährdungsbeurteilung"
            value={f.gbu_reference}
            onChange={text("gbu_reference")}
            maxLength={200}
          />
          <Field
            label="Vorlauf (Monate)"
            type="number"
            min={0}
            max={12}
            value={f.lead_months}
            onChange={text("lead_months")}
            error={err("lead_months")}
          />
          <Field
            label="Zweite Vorsorge nach (Monaten)"
            type="number"
            min={1}
            max={120}
            value={f.second_months}
            onChange={text("second_months")}
            error={err("second_months")}
            hint="leer = keine feste Frist"
          />
          <Field
            label="Weitere Vorsorge alle (Monate)"
            type="number"
            min={1}
            max={120}
            value={f.repeat_months}
            onChange={text("repeat_months")}
            error={err("repeat_months")}
            hint="leer = keine feste Frist"
          />
          <Field
            label="Erinnerungen (Tage vor Fälligkeit)"
            value={f.reminder_days}
            onChange={text("reminder_days")}
            error={err("reminder_days")}
            hint="z. B. 90, 60, 30"
          />
          <SelectField
            label="Zuständiger Dienst"
            value={f.provider_id}
            onChange={(v) => setF({ ...f, provider_id: v })}
            options={[
              { value: "", label: "Nicht festgelegt" },
              ...(providers.data ?? []).map((p) => ({ value: p.id, label: p.name })),
            ]}
          />
          <Field label="Gültig ab" type="date" value={f.valid_from} onChange={text("valid_from")} />
          <Field
            label="Gültig bis"
            type="date"
            value={f.valid_until}
            onChange={text("valid_until")}
            error={err("valid_until")}
          />
        </div>
        <TextArea
          label="Beschreibung"
          value={f.description}
          onChange={(v) => setF({ ...f, description: v })}
          maxLength={4000}
        />
        <label className="check">
          <input type="checkbox" checked={f.subsequent} onChange={check("subsequent")} />
          <span>Nachgehende Vorsorge nach Ende der Tätigkeit</span>
        </label>
        <label className="check">
          <input type="checkbox" checked={f.is_vaccination_offer} onChange={check("is_vaccination_offer")} />
          <span>Impfangebot (es wird kein Impfstatus gespeichert)</span>
        </label>
        <label className="check">
          <input type="checkbox" checked={f.is_health_offer} onChange={check("is_health_offer")} />
          <span>Freiwilliges Gesundheitsangebot</span>
        </label>
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function StatusDialog({ m, onClose }: { m: Measure; onClose: () => void }) {
  const impactQ = useQuery({
    queryKey: ["measure-impact", m.id],
    queryFn: () => api.get<Impact>(`/catalog/measures/${m.id}/impact`),
  });
  const impact = impactQ.data;
  const [result, setResult] = useState<SyncResult | null>(null);
  const run = useAction(
    (status: string) => api.post<SyncResult>(`/catalog/measures/${m.id}/status`, { status }),
    INVALIDATE,
  );
  async function setStatus(status: string) {
    const r = await run.mutateAsync(status).catch(() => null);
    if (r) setResult(r);
  }
  return (
    <Dialog open title={`Status von ${m.code}`} onClose={onClose}>
      <ErrorAlert error={run.error} />
      {result ? (
        <Alert kind="ok">
          Übernommen. {result.created} Fälle angelegt, {result.updated} aktualisiert, {result.ended} beendet.
        </Alert>
      ) : (
        <>
          <p>
            Aktueller Status: <strong>{MEASURE_STATUS[m.status].label}</strong> (Fassung {m.revision}).
          </p>
          {impact && (
            <p>
              Betroffen: {impact.employees} Beschäftigte, {impact.open_cases} offene Fälle.
            </p>
          )}
          <div className="row">
            {m.status !== "freigegeben" && (
              <button
                className="btn primary"
                onClick={() => setStatus("freigegeben")}
                disabled={run.isPending}
              >
                Freigeben
              </button>
            )}
            {m.status !== "deaktiviert" && (
              <button className="btn" onClick={() => setStatus("deaktiviert")} disabled={run.isPending}>
                Deaktivieren
              </button>
            )}
          </div>
        </>
      )}
      <div className="row end">
        <button className="btn" type="button" onClick={onClose}>
          Schließen
        </button>
      </div>
    </Dialog>
  );
}
