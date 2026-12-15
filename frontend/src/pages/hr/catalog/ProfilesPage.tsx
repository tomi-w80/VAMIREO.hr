import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { Impact, MeasureType, Profile, SyncResult } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { MEASURE_TYPES, formatDate } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField, TextArea } from "../../../components/ui";
import { Badge, orNull, useMeasures, useProfiles } from "../common";

const INVALIDATE = [["catalog"], ["cases"], ["dashboard"], ["employees"]];

export function ProfilesPage() {
  const { can } = useAuth();
  const profiles = useProfiles();
  const [editing, setEditing] = useState<Profile | "new" | null>(null);
  const [measuresFor, setMeasuresFor] = useState<string | null>(null);
  const [releaseFor, setReleaseFor] = useState<Profile | null>(null);
  const manage = can("catalog.manage");
  const current = profiles.data?.find((p) => p.id === measuresFor) ?? null;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Tätigkeitsprofile</h1>
          <p className="muted">
            Ein Profil bündelt die Maßnahmen einer Tätigkeit. Erst die Freigabe erzeugt Vorsorgefälle für die
            zugeordneten Beschäftigten.
          </p>
        </div>
        {manage && (
          <button className="btn primary" onClick={() => setEditing("new")}>
            Profil anlegen
          </button>
        )}
      </div>
      <ErrorAlert error={profiles.error} />
      {profiles.isLoading ? (
        <Loading />
      ) : profiles.data?.length === 0 ? (
        <p className="muted">Noch keine Tätigkeitsprofile angelegt.</p>
      ) : (
        profiles.data?.map((p) => (
          <section className="card" key={p.id} aria-labelledby={`p-${p.id}`}>
            <div className="row space-between">
              <div>
                <h2 id={`p-${p.id}`}>{p.name}</h2>
                <p className="muted small">
                  {p.employee_count} Beschäftigte
                  {p.gbu_reference ? ` · GBU ${p.gbu_reference}` : ""}
                  {p.valid_from || p.valid_until
                    ? ` · gültig ${formatDate(p.valid_from)} bis ${formatDate(p.valid_until)}`
                    : ""}
                </p>
              </div>
              <div className="row">
                <Badge kind={p.released ? "ok" : "warn"}>
                  {p.released ? "Freigegeben" : "Nicht freigegeben"}
                </Badge>
                {manage && (
                  <>
                    <button className="btn" onClick={() => setEditing(p)}>
                      Bearbeiten
                    </button>
                    <button className="btn" onClick={() => setMeasuresFor(p.id)}>
                      Maßnahmen
                    </button>
                    <button className="btn" onClick={() => setReleaseFor(p)}>
                      {p.released ? "Freigabe zurücknehmen" : "Freigeben"}
                    </button>
                  </>
                )}
              </div>
            </div>
            {p.description && <p>{p.description}</p>}
            {p.measures.length === 0 ? (
              <p className="muted">Keine Maßnahmen zugeordnet.</p>
            ) : (
              <ul>
                {p.measures.map((m) => (
                  <li key={m.measure_id}>
                    <span className="mono">{m.code}</span> {m.title} –{" "}
                    {MEASURE_TYPES[m.type_override ?? m.type]}
                    {m.second_months_override ? `, zweite nach ${m.second_months_override} Monaten` : ""}
                    {m.repeat_months_override ? `, weitere alle ${m.repeat_months_override} Monate` : ""}
                    {m.measure_status !== "freigegeben" && (
                      <span className="muted"> (Maßnahme nicht freigegeben)</span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))
      )}
      {editing && <ProfileDialog p={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      {current && <ProfileMeasuresDialog p={current} onClose={() => setMeasuresFor(null)} />}
      {releaseFor && <ReleaseDialog p={releaseFor} onClose={() => setReleaseFor(null)} />}
    </>
  );
}

function ProfileDialog({ p, onClose }: { p: Profile | null; onClose: () => void }) {
  const [name, setName] = useState(p?.name ?? "");
  const [description, setDescription] = useState(p?.description ?? "");
  const [gbu, setGbu] = useState(p?.gbu_reference ?? "");
  const [from, setFrom] = useState(p?.valid_from ?? "");
  const [until, setUntil] = useState(p?.valid_until ?? "");
  const save = useAction(
    (body: object) => (p ? api.put(`/catalog/profiles/${p.id}`, body) : api.post("/catalog/profiles", body)),
    INVALIDATE,
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      name,
      description: orNull(description),
      gbu_reference: orNull(gbu),
      valid_from: orNull(from),
      valid_until: orNull(until),
    };
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title={p ? "Profil bearbeiten" : "Profil anlegen"} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field label="Name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        <TextArea label="Beschreibung" value={description} onChange={setDescription} maxLength={4000} />
        <Field
          label="Bezug Gefährdungsbeurteilung"
          value={gbu}
          onChange={(e) => setGbu(e.target.value)}
          maxLength={200}
        />
        <div className="grid grid-2">
          <Field label="Gültig ab" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          <Field label="Gültig bis" type="date" value={until} onChange={(e) => setUntil(e.target.value)} />
        </div>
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

function ProfileMeasuresDialog({ p, onClose }: { p: Profile; onClose: () => void }) {
  const measures = useMeasures();
  const [measure, setMeasure] = useState("");
  const [type, setType] = useState("");
  const [second, setSecond] = useState("");
  const [repeat, setRepeat] = useState("");
  const add = useAction((body: object) => api.put(`/catalog/profiles/${p.id}/measures`, body), INVALIDATE);
  const remove = useAction((id: string) => api.del(`/catalog/profiles/${p.id}/measures/${id}`), INVALIDATE);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      measure_id: measure,
      type_override: orNull(type),
      second_months_override: second ? Number(second) : null,
      repeat_months_override: repeat ? Number(repeat) : null,
    };
    if (
      await add.mutateAsync(body).then(
        () => true,
        () => false,
      )
    ) {
      setMeasure("");
      setType("");
      setSecond("");
      setRepeat("");
    }
  }
  const assigned = new Set(p.measures.map((m) => m.measure_id));
  return (
    <Dialog open title={`Maßnahmen von „${p.name}“`} onClose={onClose}>
      <ErrorAlert error={add.error ?? remove.error} />
      {p.released && (
        <Alert kind="info">
          Das Profil ist freigegeben: Änderungen wirken sofort auf die zugeordneten Beschäftigten.
        </Alert>
      )}
      <ul>
        {p.measures.map((m) => (
          <li key={m.measure_id}>
            <span className="mono">{m.code}</span> {m.title}{" "}
            <button className="link-btn" onClick={() => remove.mutate(m.measure_id)}>
              Entfernen
            </button>
          </li>
        ))}
      </ul>
      <form onSubmit={submit}>
        <SelectField
          label="Maßnahme hinzufügen bzw. Abweichung festlegen"
          value={measure}
          onChange={setMeasure}
          options={[
            { value: "", label: "Bitte wählen" },
            ...(measures.data ?? [])
              .filter((m) => m.status !== "deaktiviert")
              .map((m) => ({
                value: m.id,
                label: `${m.code} – ${m.title}${assigned.has(m.id) ? " (zugeordnet)" : ""}`,
              })),
          ]}
        />
        <SelectField
          label="Abweichende Art (optional)"
          value={type}
          onChange={setType}
          options={[
            { value: "", label: "Wie Maßnahme" },
            ...Object.entries(MEASURE_TYPES).map(([value, label]) => ({
              value: value as MeasureType,
              label,
            })),
          ]}
        />
        <div className="grid grid-2">
          <Field
            label="Zweite Vorsorge nach (Monaten)"
            type="number"
            min={1}
            max={120}
            value={second}
            onChange={(e) => setSecond(e.target.value)}
            hint="Nur kürzer als in der Maßnahme"
          />
          <Field
            label="Weitere Vorsorge alle (Monate)"
            type="number"
            min={1}
            max={120}
            value={repeat}
            onChange={(e) => setRepeat(e.target.value)}
            hint="Nur kürzer als in der Maßnahme"
          />
        </div>
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Schließen
          </button>
          <button className="btn primary" type="submit" disabled={!measure || add.isPending}>
            Übernehmen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function ReleaseDialog({ p, onClose }: { p: Profile; onClose: () => void }) {
  const impact = useQuery({
    queryKey: ["profile-impact", p.id],
    queryFn: () => api.get<Impact>(`/catalog/profiles/${p.id}/impact`),
  });
  const [result, setResult] = useState<SyncResult | null>(null);
  const run = useAction(
    () => api.post<SyncResult>(`/catalog/profiles/${p.id}/release`, { released: !p.released }),
    INVALIDATE,
  );
  return (
    <Dialog open title={p.released ? "Freigabe zurücknehmen" : "Profil freigeben"} onClose={onClose}>
      <ErrorAlert error={run.error} />
      {result ? (
        <Alert kind="ok">
          Übernommen: {result.created} Fälle angelegt, {result.updated} aktualisiert, {result.ended} beendet.
        </Alert>
      ) : (
        <>
          <p>
            {p.released
              ? "Ohne Freigabe entstehen keine neuen Fälle; offene Fälle aus diesem Profil werden beendet, soweit kein anderes Profil sie trägt."
              : "Mit der Freigabe werden für alle zugeordneten Beschäftigten die Vorsorgefälle angelegt und die Fristen berechnet."}
          </p>
          {impact.data && <p>Betroffen: {impact.data.employees} Beschäftigte.</p>}
          <button
            className="btn primary"
            disabled={run.isPending}
            onClick={async () => {
              const r = await run.mutateAsync(undefined).catch(() => null);
              if (r) setResult(r);
            }}
          >
            {p.released ? "Freigabe zurücknehmen" : "Freigeben"}
          </button>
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
