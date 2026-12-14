import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { Location, Provider, ProviderMember } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { formatDate } from "../../../components/format";
import { Dialog, ErrorAlert, Field, Loading, SelectField, TextArea } from "../../../components/ui";
import { orNull, useLocations, useProviders } from "../common";

export function ProvidersPage() {
  const { can } = useAuth();
  const providers = useProviders();
  const [editing, setEditing] = useState<Provider | "new" | null>(null);
  const [membersFor, setMembersFor] = useState<string | null>(null);
  const manage = can("catalog.manage");
  const current = providers.data?.find((p) => p.id === membersFor) ?? null;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Betriebsarztdienste</h1>
          <p className="muted">
            Externe oder interne Dienste mit persönlichen Konten. Ein Betriebsarzt sieht nur Fälle der
            Dienste, denen sein Konto zugeordnet ist.
          </p>
        </div>
        {manage && (
          <button className="btn primary" onClick={() => setEditing("new")}>
            Dienst anlegen
          </button>
        )}
      </div>
      <ErrorAlert error={providers.error} />
      {providers.isLoading ? (
        <Loading />
      ) : (
        providers.data?.map((p) => (
          <section className="card" key={p.id} aria-labelledby={`prov-${p.id}`}>
            <div className="row space-between">
              <h2 id={`prov-${p.id}`}>
                {p.name} {!p.active && <span className="badge">inaktiv</span>}
              </h2>
              {manage && (
                <div className="row">
                  <button className="btn" onClick={() => setEditing(p)}>
                    Bearbeiten
                  </button>
                  <button className="btn" onClick={() => setMembersFor(p.id)}>
                    Konten
                  </button>
                </div>
              )}
            </div>
            <p className="small">
              {[p.contact_person, p.phone, p.email].filter(Boolean).join(" · ") || "Keine Kontaktdaten"}
              {p.city
                ? ` · ${[p.street, [p.postal_code, p.city].filter(Boolean).join(" ")].filter(Boolean).join(", ")}`
                : ""}
            </p>
            {p.exam_locations.length > 0 && (
              <p className="small">Untersuchungsorte: {p.exam_locations.join(", ")}</p>
            )}
            {p.booking_instructions && <p className="small pre-line">{p.booking_instructions}</p>}
            {manage && (
              <p className="small muted">
                Konten: {p.members.length ? p.members.map((m) => m.user_name).join(", ") : "keine"}
              </p>
            )}
          </section>
        ))
      )}
      {providers.data?.length === 0 && <p className="muted">Noch keine Dienste angelegt.</p>}
      {editing && <ProviderDialog p={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
      {current && <MembersDialog p={current} onClose={() => setMembersFor(null)} />}
    </>
  );
}

function ProviderDialog({ p, onClose }: { p: Provider | null; onClose: () => void }) {
  const [f, setF] = useState({
    name: p?.name ?? "",
    contact_person: p?.contact_person ?? "",
    phone: p?.phone ?? "",
    email: p?.email ?? "",
    street: p?.street ?? "",
    postal_code: p?.postal_code ?? "",
    city: p?.city ?? "",
    exam_locations: (p?.exam_locations ?? []).join("\n"),
    booking_instructions: p?.booking_instructions ?? "",
    active: p?.active ?? true,
  });
  const save = useAction(
    (body: object) =>
      p ? api.put(`/catalog/providers/${p.id}`, body) : api.post("/catalog/providers", body),
    [["catalog"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      ...f,
      contact_person: orNull(f.contact_person),
      phone: orNull(f.phone),
      email: orNull(f.email),
      street: orNull(f.street),
      postal_code: orNull(f.postal_code),
      city: orNull(f.city),
      booking_instructions: orNull(f.booking_instructions),
      exam_locations: f.exam_locations
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean),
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
  return (
    <Dialog open title={p ? "Dienst bearbeiten" : "Dienst anlegen"} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <div className="grid grid-2">
          <Field label="Name" value={f.name} onChange={text("name")} required maxLength={200} />
          <Field label="Ansprechperson" value={f.contact_person} onChange={text("contact_person")} />
          <Field label="Telefon" value={f.phone} onChange={text("phone")} />
          <Field label="E-Mail" type="email" value={f.email} onChange={text("email")} />
          <Field label="Straße" value={f.street} onChange={text("street")} />
          <Field label="PLZ" value={f.postal_code} onChange={text("postal_code")} />
          <Field label="Ort" value={f.city} onChange={text("city")} />
        </div>
        <TextArea
          label="Untersuchungsorte (einer je Zeile)"
          value={f.exam_locations}
          onChange={(v) => setF({ ...f, exam_locations: v })}
        />
        <TextArea
          label="Hinweise zur Terminvereinbarung"
          value={f.booking_instructions}
          onChange={(v) => setF({ ...f, booking_instructions: v })}
          maxLength={2000}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={f.active}
            onChange={(e) => setF({ ...f, active: e.target.checked })}
          />
          <span>Aktiv</span>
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

function MembersDialog({ p, onClose }: { p: Provider; onClose: () => void }) {
  const accounts = useQuery({
    queryKey: ["physician-accounts"],
    queryFn: () => api.get<ProviderMember[]>("/catalog/physician-accounts"),
  });
  const [user, setUser] = useState("");
  const [until, setUntil] = useState("");
  const add = useAction(
    (body: object) => api.post(`/catalog/providers/${p.id}/members`, body),
    [["catalog"], ["physician-accounts"]],
  );
  const remove = useAction(
    (id: string) => api.del(`/catalog/providers/${p.id}/members/${id}`),
    [["catalog"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await add.mutateAsync({ user_id: user, valid_until: orNull(until) }).then(
        () => true,
        () => false,
      )
    ) {
      setUser("");
      setUntil("");
    }
  }
  return (
    <Dialog open title={`Konten von „${p.name}“`} onClose={onClose}>
      <p className="muted small">
        Nur persönliche Konten mit der Rolle Betriebsarzt. Mit dem Ende der Beauftragung erlischt der Zugriff
        automatisch.
      </p>
      <ErrorAlert error={add.error ?? remove.error} />
      <ul>
        {p.members.map((m) => (
          <li key={m.id}>
            {m.user_name} {m.valid_until ? `(bis ${formatDate(m.valid_until)})` : ""}{" "}
            <button className="link-btn" onClick={() => remove.mutate(m.id)}>
              Entfernen
            </button>
          </li>
        ))}
        {p.members.length === 0 && <li className="muted">Keine Konten zugeordnet.</li>}
      </ul>
      <form onSubmit={submit}>
        <SelectField
          label="Konto"
          value={user}
          onChange={setUser}
          options={[
            { value: "", label: "Bitte wählen" },
            ...(accounts.data ?? []).map((a) => ({ value: a.user_id, label: a.user_name })),
          ]}
        />
        <Field
          label="Ende der Beauftragung (optional)"
          type="date"
          value={until}
          onChange={(e) => setUntil(e.target.value)}
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Schließen
          </button>
          <button className="btn primary" type="submit" disabled={!user || add.isPending}>
            Zuordnen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

export function LocationsPage() {
  const { can } = useAuth();
  const locations = useLocations();
  const [editing, setEditing] = useState<Location | "new" | null>(null);
  const manage = can("catalog.manage");
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Standorte</h1>
          <p className="muted">
            Arbeitsorte der Beschäftigten, z. B. für Planung und Untersuchungstage vor Ort.
          </p>
        </div>
        {manage && (
          <button className="btn primary" onClick={() => setEditing("new")}>
            Standort anlegen
          </button>
        )}
      </div>
      <div className="card">
        <ErrorAlert error={locations.error} />
        {locations.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Standorte" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Anschrift</th>
                  <th>Status</th>
                  {manage && <th>Aktionen</th>}
                </tr>
              </thead>
              <tbody>
                {locations.data?.map((l) => (
                  <tr key={l.id}>
                    <td>{l.name}</td>
                    <td>
                      {[l.street, [l.postal_code, l.city].filter(Boolean).join(" ")]
                        .filter(Boolean)
                        .join(", ") || "–"}
                    </td>
                    <td>{l.active ? "Aktiv" : "Inaktiv"}</td>
                    {manage && (
                      <td className="actions">
                        <button className="link-btn" onClick={() => setEditing(l)}>
                          Bearbeiten
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
                {locations.data?.length === 0 && (
                  <tr>
                    <td colSpan={4} className="muted">
                      Noch keine Standorte angelegt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {editing && <LocationDialog l={editing === "new" ? null : editing} onClose={() => setEditing(null)} />}
    </>
  );
}

function LocationDialog({ l, onClose }: { l: Location | null; onClose: () => void }) {
  const [f, setF] = useState({
    name: l?.name ?? "",
    street: l?.street ?? "",
    postal_code: l?.postal_code ?? "",
    city: l?.city ?? "",
    active: l?.active ?? true,
  });
  const save = useAction(
    (body: object) =>
      l ? api.put(`/catalog/locations/${l.id}`, body) : api.post("/catalog/locations", body),
    [["catalog"], ["location-options"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = { ...f, street: orNull(f.street), postal_code: orNull(f.postal_code), city: orNull(f.city) };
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
  return (
    <Dialog open title={l ? "Standort bearbeiten" : "Standort anlegen"} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field label="Name" value={f.name} onChange={text("name")} required maxLength={200} />
        <Field label="Straße" value={f.street} onChange={text("street")} />
        <div className="grid grid-2">
          <Field label="PLZ" value={f.postal_code} onChange={text("postal_code")} />
          <Field label="Ort" value={f.city} onChange={text("city")} />
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={f.active}
            onChange={(e) => setF({ ...f, active: e.target.checked })}
          />
          <span>Aktiv</span>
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
