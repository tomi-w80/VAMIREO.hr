import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, openPdf } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type {
  LetterSettings,
  Letterhead,
  NamedLabel,
  TemplateDetail,
  TemplateListItem,
  TemplateVersion,
} from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { RichTextField } from "../../../components/RichTextField";
import { LETTER_KINDS, formatDateTime } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField, TextArea } from "../../../components/ui";
import { Badge, useLocationOptions, useMeasures } from "../common";

const useMeta = () =>
  useQuery({
    queryKey: ["lettertemplates", "meta"],
    queryFn: () => api.get<{ variables: NamedLabel[]; amr51: NamedLabel[] }>("/lettertemplates/meta"),
    staleTime: Infinity,
  });

export function TemplatesPage() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const data = useQuery({
    queryKey: ["lettertemplates"],
    queryFn: () => api.get<TemplateListItem[]>("/lettertemplates"),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Textvorlagen</h1>
          <p className="muted">
            Vorlagen für PDF-Schreiben und Begleit-E-Mails. Verwendet werden nur freigegebene Fassungen; die
            mitgelieferten Texte sind Entwürfe und müssen vor der Freigabe betrieblich angepasst werden.
          </p>
        </div>
        <button className="btn primary" type="button" onClick={() => setOpen(true)}>
          Abweichende Vorlage anlegen
        </button>
      </div>
      <LetterSettingsCard />
      <div className="card">
        <ErrorAlert error={data.error} />
        {data.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Textvorlagen" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Vorlage</th>
                  <th>Art</th>
                  <th>Gilt für</th>
                  <th>Freigegeben</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.data?.map((t) => (
                  <tr key={t.id}>
                    <td>
                      <Link to={`/textvorlagen/${t.id}`}>{t.name}</Link>
                    </td>
                    <td>{LETTER_KINDS[t.kind]}</td>
                    <td className="small">
                      {[t.measure_title, t.location_name].filter(Boolean).join(" · ") || "Allgemein"}
                    </td>
                    <td>
                      {t.released_number
                        ? `Fassung ${t.released_number}, ${formatDateTime(t.released_at)}`
                        : "–"}
                    </td>
                    <td>
                      {!t.active ? (
                        <Badge kind="">Deaktiviert</Badge>
                      ) : t.released_number ? (
                        <Badge kind="ok">Aktiv</Badge>
                      ) : (
                        <Badge kind="warn">Nicht freigegeben</Badge>
                      )}
                      {t.has_draft && t.released_number ? (
                        <div className="small">Entwurf vorhanden</div>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <CreateDialog
        open={open}
        onClose={(id) => {
          setOpen(false);
          if (id) navigate(`/textvorlagen/${id}`);
        }}
      />
    </>
  );
}

function LetterSettingsCard() {
  const data = useQuery({
    queryKey: ["lettertemplates", "settings"],
    queryFn: () => api.get<LetterSettings>("/lettertemplates/settings"),
  });
  if (!data.data) return <ErrorAlert error={data.error} />;
  return <LetterSettingsForm initial={data.data} />;
}

function LetterSettingsForm({ initial }: { initial: LetterSettings }) {
  const [form, setForm] = useState<LetterSettings>(initial);
  const [saved, setSaved] = useState(false);
  const save = useAction(
    (body: LetterSettings) => api.put<LetterSettings>("/lettertemplates/settings", body),
    [["lettertemplates", "settings"]],
  );
  return (
    <section className="card">
      <h2>Absender und Rückmeldung</h2>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setSaved(false);
          const ok = await save
            .mutateAsync({ ...form, response_days: Number(form.response_days) })
            .catch(() => null);
          if (ok) setSaved(true);
        }}
      >
        <ErrorAlert error={save.error} />
        {saved && <Alert kind="ok">Gespeichert.</Alert>}
        <div className="grid-2">
          <Field
            label="Absender ({{absender.name}})"
            value={form.sender_name}
            onChange={(e) => setForm({ ...form, sender_name: e.target.value })}
            required
          />
          <Field
            label="Kontakt des Absenders ({{absender.kontakt}})"
            value={form.sender_contact}
            onChange={(e) => setForm({ ...form, sender_contact: e.target.value })}
          />
          <Field
            label="Kontakt für Rückmeldungen ({{rueckmeldung.kontakt}})"
            value={form.response_contact}
            onChange={(e) => setForm({ ...form, response_contact: e.target.value })}
          />
          <Field
            label="Rückmeldefrist in Tagen"
            type="number"
            min={1}
            max={90}
            value={String(form.response_days)}
            onChange={(e) => setForm({ ...form, response_days: Number(e.target.value) })}
          />
        </div>
        <div className="row end">
          <button className="btn" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </section>
  );
}

function CreateDialog({ open, onClose }: { open: boolean; onClose: (id?: string) => void }) {
  const measures = useMeasures(open);
  const locations = useLocationOptions();
  const [form, setForm] = useState({ kind: "angebot", name: "", measure_id: "", location_id: "" });
  const save = useAction(
    (body: object) => api.post<TemplateDetail>("/lettertemplates", body),
    [["lettertemplates"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await save
      .mutateAsync({ ...form, measure_id: form.measure_id || null, location_id: form.location_id || null })
      .catch(() => null);
    if (r) onClose(r.id);
  }
  return (
    <Dialog open={open} title="Abweichende Vorlage anlegen" onClose={() => onClose()}>
      <form onSubmit={submit}>
        <p className="small muted">
          Für eine Maßnahme bzw. einen Standort kann eine eigene Vorlage gelten. Sie startet als Kopie der
          allgemeinen Vorlage derselben Art.
        </p>
        <ErrorAlert error={save.error} />
        <SelectField
          label="Art"
          value={form.kind}
          onChange={(v) => setForm({ ...form, kind: v })}
          options={Object.entries(LETTER_KINDS).map(([value, label]) => ({ value, label }))}
        />
        <Field
          label="Name"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          required
        />
        <SelectField
          label="Maßnahme"
          value={form.measure_id}
          onChange={(v) => setForm({ ...form, measure_id: v })}
          options={[
            { value: "", label: "Alle" },
            ...(measures.data ?? []).map((m) => ({ value: m.id, label: `${m.code} – ${m.title}` })),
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
        <div className="row end">
          <button className="btn" type="button" onClick={() => onClose()}>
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

export function TemplateDetailPage() {
  const { id = "" } = useParams();
  const { can } = useAuth();
  const navigate = useNavigate();
  const data = useQuery({
    queryKey: ["lettertemplates", id],
    queryFn: () => api.get<TemplateDetail>(`/lettertemplates/${id}`),
  });
  const meta = useMeta();
  const [shown, setShown] = useState<string | null>(null);
  const [releaseOpen, setReleaseOpen] = useState(false);
  const keys = [["lettertemplates"]];
  const newDraft = useAction(() => api.post<TemplateDetail>(`/lettertemplates/${id}/draft`), keys);
  const toggle = useAction((active: boolean) => api.put(`/lettertemplates/${id}/active`, { active }), keys);
  const remove = useAction(() => api.del(`/lettertemplates/${id}`), keys);
  if (data.isLoading) return <Loading />;
  if (!data.data) return <ErrorAlert error={data.error} />;
  const t = data.data;
  const draft = t.versions.find((v) => v.status === "entwurf");
  const view = t.versions.find((v) => v.id === shown) ?? draft ?? t.versions[0];
  return (
    <>
      <div className="page-head">
        <div>
          <p className="small">
            <Link to="/textvorlagen">Textvorlagen</Link>
          </p>
          <h1>{t.name}</h1>
          <p className="muted">
            {LETTER_KINDS[t.kind]} ·{" "}
            {[t.measure_title, t.location_name].filter(Boolean).join(" · ") || "Allgemein"}
            {t.used ? ` · für ${t.used} Schreiben verwendet` : ""}
          </p>
        </div>
        <div className="row">
          {!draft && (
            <button className="btn" type="button" onClick={() => newDraft.mutate(undefined)}>
              Neue Fassung bearbeiten
            </button>
          )}
          <button className="btn" type="button" onClick={() => toggle.mutate(!t.active)}>
            {t.active ? "Deaktivieren" : "Aktivieren"}
          </button>
          {(t.measure_id || t.location_id) && !t.used && (
            <button
              className="btn danger"
              type="button"
              onClick={async () => {
                if (await remove.mutateAsync(undefined).catch(() => null)) navigate("/textvorlagen");
              }}
            >
              Löschen
            </button>
          )}
        </div>
      </div>
      <ErrorAlert error={newDraft.error ?? toggle.error ?? remove.error} />
      <nav className="worklists" aria-label="Fassungen">
        {t.versions.map((v) => (
          <button
            key={v.id}
            type="button"
            className={`btn${view?.id === v.id ? " primary" : ""}`}
            aria-pressed={view?.id === v.id}
            onClick={() => setShown(v.id)}
          >
            Fassung {v.number} (
            {v.status === "entwurf" ? "Entwurf" : v.status === "freigegeben" ? "freigegeben" : "ersetzt"})
          </button>
        ))}
      </nav>
      {view &&
        (view.status === "entwurf" ? (
          <DraftEditor
            key={view.id + view.version}
            template={t}
            version={view}
            onRelease={can("lettertemplate.release") ? () => setReleaseOpen(true) : undefined}
          />
        ) : (
          <VersionView version={view} />
        ))}
      <section className="card">
        <h2>Verfügbare Variablen</h2>
        <p className="small muted">
          Schreibweise <code>{"{{name}}"}</code>. Abschnitte nur bei vorhandenem Wert:{" "}
          <code>{"{{#termin}} … {{/termin}}"}</code>, bei fehlendem Wert:{" "}
          <code>{"{{^termin}} … {{/termin}}"}</code>. Fehlt ein verwendeter Wert, wird das Schreiben nicht
          freigegeben.
        </p>
        <ul className="var-list">
          {meta.data?.variables.map((v) => (
            <li key={v.name}>
              <code>{`{{${v.name}}}`}</code> – {v.label}
            </li>
          ))}
        </ul>
      </section>
      {draft && (
        <ReleaseDialog
          open={releaseOpen}
          template={t}
          version={draft}
          amr={t.kind === "angebot" ? (meta.data?.amr51 ?? []) : []}
          onClose={() => setReleaseOpen(false)}
        />
      )}
    </>
  );
}

function VersionView({ version }: { version: TemplateVersion }) {
  const [error, setError] = useState<unknown>(null);
  return (
    <section className="card">
      <h2>Fassung {version.number}</h2>
      <p className="small muted">
        {version.released_at
          ? `Freigegeben ${formatDateTime(version.released_at)}${version.released_by_name ? ` von ${version.released_by_name}` : ""}. Freigegebene Fassungen sind unveränderlich.`
          : ""}
      </p>
      <ErrorAlert error={error} />
      <div className="row">
        <button
          className="btn"
          type="button"
          onClick={() =>
            openPdf("/lettertemplates/preview.pdf", {
              pdf_body: version.pdf_body,
              email_subject: version.email_subject,
            }).catch(setError)
          }
        >
          PDF-Vorschau mit Beispieldaten
        </button>
      </div>
      <h3>E-Mail</h3>
      <p>
        <strong>Betreff:</strong> {version.email_subject}
      </p>
      <pre className="mail-body">{version.email_body}</pre>
      {Object.keys(version.release_checklist).length > 0 && (
        <p className="small">Bei der Freigabe bestätigt: Inhalte nach AMR 5.1.</p>
      )}
    </section>
  );
}

function DraftEditor({
  template,
  version,
  onRelease,
}: {
  template: TemplateDetail;
  version: TemplateVersion;
  onRelease?: () => void;
}) {
  const { data: letterheads } = useQuery({
    queryKey: ["letterheads"],
    queryFn: () => api.get<Letterhead[]>("/letterheads"),
  });
  const [pdfBody, setPdfBody] = useState(version.pdf_body);
  const [subject, setSubject] = useState(version.email_subject);
  const [body, setBody] = useState(version.email_body);
  const [letterhead, setLetterhead] = useState("");
  const [saved, setSaved] = useState(false);
  const [previewError, setPreviewError] = useState<unknown>(null);
  const save = useAction(
    (b: object) => api.put<TemplateDetail>(`/lettertemplates/${template.id}/versions/${version.id}`, b),
    [["lettertemplates"]],
  );
  const dirty =
    pdfBody !== version.pdf_body || subject !== version.email_subject || body !== version.email_body;
  return (
    <section className="card">
      <h2>Fassung {version.number} (Entwurf)</h2>
      <ErrorAlert error={save.error ?? previewError} />
      {saved && !dirty && <Alert kind="ok">Gespeichert.</Alert>}
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setSaved(false);
          const ok = await save
            .mutateAsync({
              version: version.version,
              pdf_body: pdfBody,
              email_subject: subject,
              email_body: body,
            })
            .catch(() => null);
          if (ok) setSaved(true);
        }}
      >
        <RichTextField label="PDF-Inhalt" value={pdfBody} onChange={setPdfBody} rows={14} />
        <Field
          label="E-Mail-Betreff"
          value={subject}
          maxLength={300}
          onChange={(e) => setSubject(e.target.value)}
        />
        <TextArea label="E-Mail-Text" value={body} onChange={setBody} rows={8} maxLength={20000} />
        <div className="row">
          <SelectField
            label="Briefpapier für die Vorschau"
            value={letterhead}
            onChange={setLetterhead}
            options={[
              { value: "", label: "Ohne" },
              ...(letterheads ?? []).map((h) => ({ value: h.id, label: h.name })),
            ]}
          />
        </div>
        <div className="row end">
          <button
            className="btn"
            type="button"
            onClick={() =>
              openPdf("/lettertemplates/preview.pdf", {
                pdf_body: pdfBody,
                email_subject: subject,
                letterhead_id: letterhead || null,
              }).catch(setPreviewError)
            }
          >
            PDF-Vorschau mit Beispieldaten
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending || !dirty}>
            Entwurf speichern
          </button>
          {onRelease && (
            <button className="btn" type="button" disabled={dirty} onClick={onRelease}>
              Freigeben …
            </button>
          )}
        </div>
        {dirty && onRelease && <p className="small muted">Vor der Freigabe bitte speichern.</p>}
      </form>
    </section>
  );
}

function ReleaseDialog({
  open,
  template,
  version,
  amr,
  onClose,
}: {
  open: boolean;
  template: TemplateDetail;
  version: TemplateVersion;
  amr: NamedLabel[];
  onClose: () => void;
}) {
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const run = useAction(
    (b: object) =>
      api.post<TemplateDetail>(`/lettertemplates/${template.id}/versions/${version.id}/release`, b),
    [["lettertemplates"]],
  );
  const allChecked = amr.every((a) => checked[a.name]);
  return (
    <Dialog open={open} title={`Fassung ${version.number} freigeben`} onClose={onClose}>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          if (await run.mutateAsync({ version: version.version, checklist: checked }).catch(() => null))
            onClose();
        }}
      >
        <p>
          Ab der Freigabe werden neue Schreiben mit dieser Fassung erzeugt. Bereits freigegebene Schreiben
          bleiben unverändert.
        </p>
        <ErrorAlert error={run.error} />
        {amr.length > 0 && (
          <fieldset className="plain">
            <legend>Die Vorlage enthält die Inhalte nach AMR 5.1:</legend>
            {amr.map((a) => (
              <label key={a.name} className="check">
                <input
                  type="checkbox"
                  checked={!!checked[a.name]}
                  onChange={(e) => setChecked({ ...checked, [a.name]: e.target.checked })}
                />{" "}
                {a.label}
              </label>
            ))}
            <p className="small muted">
              Die Bestätigung ist eine fachliche Prüfung; das System prüft nur die Variablen.
            </p>
          </fieldset>
        )}
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={run.isPending || !allChecked}>
            Freigeben
          </button>
        </div>
      </form>
    </Dialog>
  );
}
