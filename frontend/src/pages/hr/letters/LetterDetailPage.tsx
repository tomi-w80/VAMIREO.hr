import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { API, api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { LetterCheck, LetterDetail, Letterhead } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import {
  LETTER_CHANNELS,
  LETTER_KINDS,
  MAIL_STATUS,
  MEASURE_TYPES,
  formatDate,
  formatDateTime,
  todayBerlin,
} from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField, TextArea } from "../../../components/ui";
import { LetterStatus } from "./LettersPage";

export function LetterDetailPage() {
  const { id = "" } = useParams();
  const { can } = useAuth();
  const letter = useQuery({
    queryKey: ["letters", id],
    queryFn: () => api.get<LetterDetail>(`/letters/${id}`),
  });
  const check = useQuery({
    queryKey: ["letters", id, "check"],
    queryFn: () => api.get<LetterCheck>(`/letters/${id}/check`),
    enabled: !!letter.data,
  });
  const keys = [["letters"], ["dashboard"], ["cases"]];
  const release = useAction(() => api.post<LetterDetail>(`/letters/${id}/release`), keys);
  const send = useAction(() => api.post<LetterDetail>(`/letters/${id}/send`), keys);
  const resend = useAction(() => api.post<LetterDetail>(`/letters/${id}/resend`), keys);
  const [dialog, setDialog] = useState<"" | "edit" | "handover" | "bounce" | "cancel" | "qr">("");
  if (letter.isLoading) return <Loading />;
  if (!letter.data) return <ErrorAlert error={letter.error} />;
  const l = letter.data;
  const canSend = can("letter.send");
  const problems = check.data?.problems ?? [];
  const actionError = release.error ?? send.error ?? resend.error;
  return (
    <>
      <div className="page-head">
        <div>
          <p className="small">
            <Link to="/schreiben?liste=offen">Schreiben</Link>
          </p>
          <h1>
            {LETTER_KINDS[l.kind] ?? l.kind} an {l.employee_name}
          </h1>
          <p className="muted">
            Referenz {l.reference} · <LetterStatus status={l.status} />
          </p>
        </div>
      </div>
      <ErrorAlert error={actionError} />
      {l.failure_note && <Alert kind="error">{l.failure_note}</Alert>}
      {l.status === "entwurf" && problems.length > 0 && (
        <Alert kind="error">
          <strong>Freigabe nicht möglich:</strong>
          <ul>
            {problems.map((p, i) => (
              <li key={i}>{p}</li>
            ))}
          </ul>
        </Alert>
      )}
      {l.status === "entwurf" &&
        check.data?.warnings.map((w, i) => (
          <Alert key={i} kind="warn">
            {w}
          </Alert>
        ))}
      <div className="grid-2">
        <section className="card">
          <h2>Angaben</h2>
          <dl className="facts">
            <dt>Person</dt>
            <dd>
              {l.employee_name} ({l.personnel_number})
            </dd>
            <dt>Anlässe</dt>
            <dd>
              <ul className="plain">
                {l.cases.map((c) => (
                  <li key={c.case_id}>
                    <Link to={`/faelle/${c.case_id}`}>{c.measure_title}</Link>{" "}
                    <span className="small muted">
                      {MEASURE_TYPES[c.type]}, fällig {formatDate(c.due_date)}
                      {c.offer_id ? " · Angebot dokumentiert" : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </dd>
            <dt>Zustellweg</dt>
            <dd>
              {LETTER_CHANNELS[l.channel]}
              {l.channel === "email" && (
                <div className="small">{l.to_address ?? "keine Adresse hinterlegt"}</div>
              )}
            </dd>
            <dt>Termin</dt>
            <dd>
              {l.appointment_id ? (
                <Link to={`/termine/${l.appointment_id}`}>{l.appointment_text}</Link>
              ) : (
                "Ohne festen Termin (Vereinbarungsweg)"
              )}
              {l.appointment_before && <div className="small muted">bisher: {l.appointment_before}</div>}
            </dd>
            <dt>Rückmeldung bis</dt>
            <dd>{formatDate(l.response_by)}</dd>
            <dt>Vorlage</dt>
            <dd>{l.template_label ?? check.data?.template_label ?? "–"}</dd>
            <dt>Briefpapier</dt>
            <dd>{check.data?.letterhead_name ?? "Ohne Briefpapier"}</dd>
            {l.supersedes_id && (
              <>
                <dt>Ersetzt</dt>
                <dd>
                  <Link to={`/schreiben/${l.supersedes_id}`}>früheres Schreiben</Link>
                </dd>
              </>
            )}
          </dl>
        </section>
        <section className="card">
          <h2>Versand und Nachweis</h2>
          <dl className="facts">
            <dt>Angelegt</dt>
            <dd>{formatDateTime(l.created_at)}</dd>
            <dt>Freigegeben</dt>
            <dd>{formatDateTime(l.released_at)}</dd>
            {l.mail_status && (
              <>
                <dt>E-Mail</dt>
                <dd>
                  {MAIL_STATUS[l.mail_status]?.label ?? l.mail_status}
                  {l.send_attempt > 0 && ` (Versuch ${l.send_attempt + 1})`}
                </dd>
              </>
            )}
            <dt>Versandt</dt>
            <dd>{formatDateTime(l.sent_at)}</dd>
            {l.handed_over_on && (
              <>
                <dt>Übergeben</dt>
                <dd>
                  {formatDate(l.handed_over_on)}
                  {l.handover_note && <div className="small">{l.handover_note}</div>}
                </dd>
              </>
            )}
            {l.cancel_reason && (
              <>
                <dt>Storniert</dt>
                <dd>{l.cancel_reason}</dd>
              </>
            )}
            {l.qr && (
              <>
                <dt>QR-Code</dt>
                <dd>
                  <span className={`badge ${QR_STATUS[l.qr.status].kind}`}>
                    {QR_STATUS[l.qr.status].label}
                  </span>
                  <div className="small">
                    {l.qr.status === "gesperrt"
                      ? `gesperrt ${formatDateTime(l.qr.revoked_at)}${l.qr.revoke_reason ? ` – ${l.qr.revoke_reason}` : ""}`
                      : `gültig bis ${formatDate(l.qr.valid_until)}`}
                  </div>
                </dd>
              </>
            )}
          </dl>
          <div className="row">
            {l.status === "entwurf" ? (
              <a className="btn" href={`${API}/letters/${l.id}/preview.pdf`} target="_blank" rel="noreferrer">
                PDF-Vorschau öffnen
              </a>
            ) : (
              l.has_pdf && (
                <a className="btn" href={`${API}/letters/${l.id}/pdf`} target="_blank" rel="noreferrer">
                  Freigegebenes PDF öffnen
                </a>
              )
            )}
          </div>
          {l.content_removed_at && (
            <p className="muted small">
              Der Inhalt dieses Schreibens wurde am {formatDateTime(l.content_removed_at)} nach Ablauf der
              Aufbewahrungsfrist gelöscht. Der Versandnachweis bleibt bis zum Ablauf seiner eigenen Frist
              erhalten.
            </p>
          )}
        </section>
      </div>
      {(check.data?.subject || l.email_subject) && l.channel === "email" && (
        <section className="card">
          <h2>E-Mail-Text</h2>
          <p>
            <strong>Betreff:</strong> {l.email_subject ?? check.data?.subject}
          </p>
          <pre className="mail-body">{l.email_body ?? check.data?.body}</pre>
          <p className="small muted">Das PDF wird als Anhang „Schreiben-{l.reference}.pdf“ versendet.</p>
        </section>
      )}
      <section className="card">
        <h2>Aktionen</h2>
        <div className="row">
          {l.status === "entwurf" && can("letter.manage") && (
            <button className="btn" type="button" onClick={() => setDialog("edit")}>
              Zustellweg und Frist ändern
            </button>
          )}
          {canSend && l.status === "entwurf" && (
            <button
              className="btn primary"
              type="button"
              disabled={problems.length > 0 || release.isPending}
              onClick={() => release.mutate(undefined)}
            >
              Freigeben
            </button>
          )}
          {canSend && l.status === "freigegeben" && l.channel === "email" && (
            <button
              className="btn primary"
              type="button"
              disabled={send.isPending}
              onClick={() => send.mutate(undefined)}
            >
              Per E-Mail versenden
            </button>
          )}
          {canSend && l.status === "versandfehler" && (
            <button
              className="btn primary"
              type="button"
              disabled={resend.isPending}
              onClick={() => resend.mutate(undefined)}
            >
              Erneut per E-Mail senden
            </button>
          )}
          {canSend && ["freigegeben", "versandfehler"].includes(l.status) && (
            <button className="btn" type="button" onClick={() => setDialog("handover")}>
              Übergabe erfassen
            </button>
          )}
          {canSend && l.status === "versandt" && (
            <button className="btn" type="button" onClick={() => setDialog("bounce")}>
              Rückläufer erfassen
            </button>
          )}
          {canSend && l.qr?.status === "gueltig" && (
            <button className="btn" type="button" onClick={() => setDialog("qr")}>
              QR-Code sperren
            </button>
          )}
          {["entwurf", "freigegeben", "versandfehler"].includes(l.status) && (
            <button className="btn danger" type="button" onClick={() => setDialog("cancel")}>
              Stornieren
            </button>
          )}
        </div>
        {l.status === "freigegeben" && l.channel === "papier" && (
          <p className="small muted">
            Bitte das PDF drucken, übergeben bzw. versenden und anschließend die Übergabe erfassen.
          </p>
        )}
      </section>
      <EditDialog open={dialog === "edit"} letter={l} onClose={() => setDialog("")} />
      <HandoverDialog open={dialog === "handover"} letter={l} onClose={() => setDialog("")} />
      <NoteDialog
        open={dialog === "bounce"}
        title="Rückläufer erfassen"
        label="Was kam zurück?"
        hint="Zum Beispiel „Brief unzustellbar“ oder „Unzustellbarkeitsnachricht“. Keine Gesundheitsangaben."
        path={`/letters/${l.id}/bounce`}
        field="note"
        onClose={() => setDialog("")}
      />
      <NoteDialog
        open={dialog === "qr"}
        title="QR-Code sperren"
        label="Organisatorischer Grund"
        hint="Zum Beispiel „Schreiben verloren“. Danach ist keine Quittierung über den Code mehr möglich; die Suche über die Referenz bleibt."
        path={`/letters/${l.id}/qr/revoke`}
        field="reason"
        onClose={() => setDialog("")}
      />
      <NoteDialog
        open={dialog === "cancel"}
        title="Schreiben stornieren"
        label="Organisatorischer Grund"
        hint="Zum Beispiel „doppelt angelegt“. Keine Gesundheitsangaben."
        path={`/letters/${l.id}/cancel`}
        field="reason"
        onClose={() => setDialog("")}
      />
    </>
  );
}

function EditDialog({ open, letter, onClose }: { open: boolean; letter: LetterDetail; onClose: () => void }) {
  const [channel, setChannel] = useState<string>(letter.channel);
  const [responseBy, setResponseBy] = useState(letter.response_by ?? "");
  const [letterhead, setLetterhead] = useState(letter.letterhead_id ?? "");
  const { can } = useAuth();
  const heads = useQuery({
    queryKey: ["letterheads"],
    queryFn: () => api.get<Letterhead[]>("/letterheads"),
    enabled: open && can("lettertemplate.manage"),
  });
  const save = useAction(
    (body: object) => api.put<LetterDetail>(`/letters/${letter.id}`, body),
    [["letters"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const ok = await save
      .mutateAsync({
        version: letter.version,
        channel,
        response_by: responseBy || null,
        letterhead_id: letterhead || null,
      })
      .then(() => true)
      .catch(() => false);
    if (ok) onClose();
  }
  return (
    <Dialog open={open} title="Entwurf ändern" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <SelectField
          label="Zustellweg"
          value={channel}
          onChange={setChannel}
          options={Object.entries(LETTER_CHANNELS).map(([value, label]) => ({ value, label }))}
        />
        <Field
          label="Rückmeldung bis"
          type="date"
          value={responseBy}
          onChange={(e) => setResponseBy(e.target.value)}
        />
        {can("lettertemplate.manage") && (
          <SelectField
            label="Briefpapier"
            value={letterhead}
            onChange={setLetterhead}
            hint="Automatisch: nach Standort bzw. Organisationseinheit der Person."
            options={[
              { value: "", label: "Automatisch" },
              ...(heads.data ?? []).filter((h) => h.active).map((h) => ({ value: h.id, label: h.name })),
            ]}
          />
        )}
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

function HandoverDialog({
  open,
  letter,
  onClose,
}: {
  open: boolean;
  letter: LetterDetail;
  onClose: () => void;
}) {
  const [on, setOn] = useState(todayBerlin());
  const [how, setHow] = useState("papier");
  const [note, setNote] = useState("");
  const save = useAction(
    (body: object) => api.post<LetterDetail>(`/letters/${letter.id}/handover`, body),
    [["letters"], ["cases"], ["dashboard"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const ok = await save
      .mutateAsync({ on, how, note: note || null })
      .then(() => true)
      .catch(() => false);
    if (ok) onClose();
  }
  return (
    <Dialog open={open} title="Übergabe erfassen" onClose={onClose}>
      <form onSubmit={submit}>
        <p>Mit der Übergabe gilt das Schreiben als übermittelt; Angebote werden dokumentiert.</p>
        <ErrorAlert error={save.error} />
        <Field
          label="Datum"
          type="date"
          value={on}
          max={todayBerlin()}
          onChange={(e) => setOn(e.target.value)}
          required
        />
        <SelectField
          label="Weg"
          value={how}
          onChange={setHow}
          options={[
            { value: "papier", label: "Per Post bzw. Hauspost" },
            { value: "persoenlich", label: "Persönlich übergeben" },
          ]}
        />
        <Field
          label="Notiz (optional)"
          value={note}
          maxLength={300}
          onChange={(e) => setNote(e.target.value)}
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Übergabe speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

const QR_STATUS: Record<"gueltig" | "abgelaufen" | "gesperrt", { label: string; kind: string }> = {
  gueltig: { label: "gültig", kind: "ok" },
  abgelaufen: { label: "abgelaufen", kind: "warn" },
  gesperrt: { label: "gesperrt", kind: "err" },
};

function NoteDialog({
  open,
  title,
  label,
  hint,
  path,
  field,
  onClose,
}: {
  open: boolean;
  title: string;
  label: string;
  hint: string;
  path: string;
  field: string;
  onClose: () => void;
}) {
  const [text, setText] = useState("");
  const save = useAction((body: object) => api.post(path, body), [["letters"], ["cases"], ["dashboard"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const ok = await save
      .mutateAsync({ [field]: text })
      .then(() => true)
      .catch(() => false);
    if (ok) {
      setText("");
      onClose();
    }
  }
  return (
    <Dialog open={open} title={title} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <TextArea label={label} hint={hint} value={text} onChange={setText} required maxLength={300} />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={save.isPending || text.trim().length < 5}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}
