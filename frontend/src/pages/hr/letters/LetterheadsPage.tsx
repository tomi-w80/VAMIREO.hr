import { useQuery } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { API, api } from "../../../api/client";
import { useAction, useUnitOptions } from "../../../api/hooks";
import type { Letterhead } from "../../../api/types";
import { formatBytes, formatDate, unitLabel } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField } from "../../../components/ui";
import { Badge, orNull, useLocationOptions } from "../common";

const LAYOUT: { key: keyof Letterhead; label: string }[] = [
  { key: "address_left", label: "Anschriftfeld links" },
  { key: "address_top", label: "Anschriftfeld oben" },
  { key: "margin_left", label: "Rand links" },
  { key: "margin_right", label: "Rand rechts" },
  { key: "first_top", label: "Erste Seite: Text beginnt bei" },
  { key: "first_bottom", label: "Erste Seite: Rand unten" },
  { key: "follow_top", label: "Folgeseiten: Rand oben" },
  { key: "follow_bottom", label: "Folgeseiten: Rand unten" },
  { key: "qr_left", label: "QR-Code links (erste Seite)" },
  { key: "qr_top", label: "QR-Code oben (erste Seite)" },
  { key: "qr_size", label: "QR-Code Kantenlänge (18–40)" },
];

export function LetterheadsPage() {
  const data = useQuery({ queryKey: ["letterheads"], queryFn: () => api.get<Letterhead[]>("/letterheads") });
  const [edit, setEdit] = useState<Letterhead | null>(null);
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Briefpapier</h1>
          <p className="muted">
            PDF im Format DIN A4 mit einer oder zwei Seiten (erste Seite, Folgeseite). Jede Datei wird vor dem
            Speichern auf Schadsoftware geprüft. Geänderte Einstellungen wirken nur auf neue Schreiben.
          </p>
        </div>
      </div>
      <UploadCard />
      <div className="card">
        <ErrorAlert error={data.error} />
        {data.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Briefpapier" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Seiten</th>
                  <th>Gültig</th>
                  <th>Status</th>
                  <th>
                    <span className="sr-only">Aktionen</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.data?.map((h) => (
                  <tr key={h.id}>
                    <td>
                      {h.name}
                      <div className="small muted">{formatBytes(h.size)}</div>
                    </td>
                    <td>{h.page_count}</td>
                    <td className="small">
                      {h.valid_from || h.valid_until
                        ? `${formatDate(h.valid_from)} – ${formatDate(h.valid_until)}`
                        : "unbegrenzt"}
                    </td>
                    <td>{h.active ? <Badge kind="ok">Aktiv</Badge> : <Badge kind="">Inaktiv</Badge>}</td>
                    <td>
                      <div className="row">
                        <a
                          className="btn"
                          href={`${API}/letterheads/${h.id}/preview.pdf`}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Vorschau
                        </a>
                        <button className="btn" type="button" onClick={() => setEdit(h)}>
                          Einstellungen
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {data.data?.length === 0 && (
                  <tr>
                    <td colSpan={5} className="muted">
                      Noch kein Briefpapier hinterlegt. Schreiben werden dann ohne Hintergrund erzeugt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {edit && <EditDialog letterhead={edit} onClose={() => setEdit(null)} />}
    </>
  );
}

function UploadCard() {
  const fileRef = useRef<HTMLInputElement>(null);
  const [name, setName] = useState("");
  const [done, setDone] = useState(false);
  const upload = useAction((form: FormData) => api.post<Letterhead>("/letterheads", form), [["letterheads"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("name", name);
    form.append("file", file);
    setDone(false);
    if (await upload.mutateAsync(form).catch(() => null)) {
      setDone(true);
      setName("");
      if (fileRef.current) fileRef.current.value = "";
    }
  }
  return (
    <section className="card">
      <h2>Briefpapier hochladen</h2>
      <form onSubmit={submit}>
        <ErrorAlert error={upload.error} />
        {done && <Alert kind="ok">Das Briefpapier wurde geprüft und gespeichert.</Alert>}
        <div className="grid-2">
          <Field label="Name" value={name} maxLength={200} onChange={(e) => setName(e.target.value)} />
          <div className="field">
            <label htmlFor="letterhead-file">PDF-Datei (höchstens 5 MB)</label>
            <input id="letterhead-file" ref={fileRef} type="file" accept="application/pdf,.pdf" required />
          </div>
        </div>
        <div className="row end">
          <button className="btn primary" type="submit" disabled={upload.isPending}>
            {upload.isPending ? "Wird geprüft …" : "Hochladen"}
          </button>
        </div>
      </form>
    </section>
  );
}

function EditDialog({ letterhead, onClose }: { letterhead: Letterhead; onClose: () => void }) {
  const units = useUnitOptions();
  const locations = useLocationOptions();
  const [form, setForm] = useState({
    ...letterhead,
    valid_from: letterhead.valid_from ?? "",
    valid_until: letterhead.valid_until ?? "",
    org_unit_id: letterhead.org_unit_id ?? "",
    location_id: letterhead.location_id ?? "",
  });
  const save = useAction(
    (b: object) => api.put<Letterhead>(`/letterheads/${letterhead.id}`, b),
    [["letterheads"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      ...form,
      valid_from: orNull(form.valid_from),
      valid_until: orNull(form.valid_until),
      org_unit_id: orNull(form.org_unit_id),
      location_id: orNull(form.location_id),
    };
    if (await save.mutateAsync(body).catch(() => null)) onClose();
  }
  return (
    <Dialog open title={`Briefpapier „${letterhead.name}“`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field
          label="Name"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          required
        />
        <div className="grid-2">
          <Field
            label="Gültig ab"
            type="date"
            value={form.valid_from}
            onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
          />
          <Field
            label="Gültig bis"
            type="date"
            value={form.valid_until}
            onChange={(e) => setForm({ ...form, valid_until: e.target.value })}
          />
        </div>
        <SelectField
          label="Organisationseinheit"
          value={form.org_unit_id}
          onChange={(v) => setForm({ ...form, org_unit_id: v })}
          hint="Leer: allgemein. Ein Standort hat Vorrang vor der Einheit."
          options={[
            { value: "", label: "Allgemein" },
            ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
          ]}
        />
        <SelectField
          label="Standort"
          value={form.location_id}
          onChange={(v) => setForm({ ...form, location_id: v })}
          options={[
            { value: "", label: "Alle" },
            ...(locations.data ?? []).map((l) => ({ value: l.id, label: l.name })),
          ]}
        />
        <fieldset className="plain">
          <legend>Layout in Millimetern</legend>
          <div className="grid-2">
            {LAYOUT.map((l) => (
              <Field
                key={l.key}
                label={l.label}
                type="number"
                value={String(form[l.key])}
                onChange={(e) => setForm({ ...form, [l.key]: Number(e.target.value) })}
              />
            ))}
          </div>
        </fieldset>
        <SelectField
          label="Hintergrund der Folgeseiten"
          value={form.follow_page}
          onChange={(v) => setForm({ ...form, follow_page: v as Letterhead["follow_page"] })}
          options={[
            ...(letterhead.page_count > 1 ? [{ value: "seite2", label: "Seite 2 des Briefpapiers" }] : []),
            { value: "seite1", label: "Wie die erste Seite" },
            { value: "keine", label: "Ohne Hintergrund" },
          ]}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={form.active}
            onChange={(e) => setForm({ ...form, active: e.target.checked })}
          />{" "}
          Aktiv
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
