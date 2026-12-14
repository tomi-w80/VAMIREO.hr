import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { API, api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { CaseDetail, Completion, Offer } from "../../api/types";
import {
  CASE_STATUS,
  CERTIFICATE,
  CHANNELS,
  COMPLETION_SOURCES,
  EVIDENCE,
  MEASURE_TYPES,
  PHASES,
  RESPONSES,
  formatBytes,
  formatDate,
  formatDateTime,
  todayBerlin,
} from "../../components/format";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  fieldError,
  useConfirm,
} from "../../components/ui";
import { Badge, Light, orNull, useProviders } from "./common";

const INVALIDATE = [["case"], ["cases"], ["dashboard"]];

export function CaseDetailPage() {
  const { id = "" } = useParams();
  const q = useQuery({ queryKey: ["case", id], queryFn: () => api.get<CaseDetail>(`/cases/${id}`) });
  if (q.isLoading) return <Loading />;
  if (!q.data) return <ErrorAlert error={q.error} />;
  return <CaseView c={q.data} />;
}

function CaseView({ c }: { c: CaseDetail }) {
  const can = (p: string) => c.permissions.includes(p);
  const { confirm, element } = useConfirm();
  const [editOpen, setEditOpen] = useState(false);
  const [endOpen, setEndOpen] = useState(false);
  const post = useAction((path: string) => api.post(`/cases/${c.id}/${path}`), INVALIDATE);
  const closed = c.status === "beendet";
  return (
    <>
      {element}
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/faelle">Vorsorgefälle</Link> ›
          </p>
          <h1>
            {c.measure_title} – {c.employee_name}
          </h1>
          <p className="muted">
            <Link to={`/beschaeftigte/${c.employee_id}`}>Personalnummer {c.personnel_number}</Link>
            {c.org_unit_name ? ` · ${c.org_unit_name}` : ""} · {MEASURE_TYPES[c.type]} ·{" "}
            {c.origin === "profil" ? "aus Tätigkeitsprofil" : "individuell angelegt"} ·{" "}
            {CASE_STATUS[c.status]}
          </p>
        </div>
        <div className="row">
          {can("case.manage") && !closed && (
            <>
              <button className="btn" onClick={() => setEditOpen(true)}>
                Falldaten bearbeiten
              </button>
              <button className="btn" onClick={() => setEndOpen(true)}>
                Fall beenden
              </button>
            </>
          )}
        </div>
      </div>
      <ErrorAlert error={post.error} />

      {c.conflict && !c.conflict_confirmed_at && (
        <Alert kind="warn">
          <strong>Regelkonflikt:</strong> {c.conflict} Es gilt die strengste Regel; die Frist wird erst nach
          Bestätigung angezeigt.{" "}
          {can("case.manage") && (
            <button
              className="btn"
              onClick={async () => {
                if (await confirm("Strengste Regel für diesen Fall bestätigen?"))
                  post.mutate("confirm-conflict");
              }}
            >
              Strengste Regel bestätigen
            </button>
          )}
        </Alert>
      )}
      {c.history === "unbekannt" && (
        <Alert kind="warn">
          <strong>Vorsorgehistorie unbekannt:</strong> Die Tätigkeit begann vor der Erfassung. Bitte frühere
          Nachweise als Quittierung erfassen und die Historie danach als geklärt markieren.{" "}
          {can("case.manage") && (
            <button
              className="btn"
              onClick={async () => {
                if (
                  await confirm(
                    "Historie als geklärt markieren? Erfasste Nachweise gelten; ohne Nachweis gilt die Vorsorge als offen.",
                  )
                )
                  post.mutate("resolve-history");
              }}
            >
              Historie ist geklärt
            </button>
          )}
        </Alert>
      )}
      {c.clarifications.length > 0 && (
        <Alert kind="info">
          <strong>Klärungsbedarf:</strong> {c.clarifications.join(" · ")}
        </Alert>
      )}

      <div className="grid grid-2">
        <section className="card" aria-labelledby="frist">
          <h2 id="frist">Frist</h2>
          <dl className="codes">
            <dt>Status</dt>
            <dd>
              <Light value={c.light} />
            </dd>
            <dt>Nächste Fälligkeit</dt>
            <dd>{formatDate(c.due_date)}</dd>
            <dt>Phase</dt>
            <dd>{PHASES[c.phase] ?? c.phase}</dd>
            {c.planning_from && (
              <>
                <dt>Planbar ab</dt>
                <dd>{formatDate(c.planning_from)}</dd>
              </>
            )}
            <dt>Tätigkeitsbeginn</dt>
            <dd>{formatDate(c.activity_start)}</dd>
            {c.target_date && (
              <>
                <dt>Wunschtermin</dt>
                <dd>{formatDate(c.target_date)}</dd>
              </>
            )}
            <dt>Fristen</dt>
            <dd>
              Vorlauf {c.lead_months} Monate
              {c.second_months ? ` · zweite Vorsorge nach ${c.second_months} Monaten` : ""}
              {c.repeat_months ? ` · danach alle ${c.repeat_months} Monate` : ""}
            </dd>
            <dt>Dienst</dt>
            <dd>{c.provider_name ?? "–"}</dd>
            {c.source_profiles.length > 0 && (
              <>
                <dt>Tätigkeitsprofile</dt>
                <dd>{c.source_profiles.join(", ")}</dd>
              </>
            )}
            {c.reason && (
              <>
                <dt>Anlass</dt>
                <dd>{c.reason}</dd>
              </>
            )}
            {c.end_reason && (
              <>
                <dt>Beendet, weil</dt>
                <dd>{c.end_reason}</dd>
              </>
            )}
          </dl>
          {c.hints.length > 0 && (
            <ul className="small">
              {c.hints.map((h, i) => (
                <li key={i}>{h}</li>
              ))}
            </ul>
          )}
        </section>
        <section className="card" aria-labelledby="rechenweg">
          <h2 id="rechenweg">Nachvollziehbare Berechnung</h2>
          <ol className="small">
            {c.steps.map((s, i) => (
              <li key={i}>
                {s.text} <span className="muted">({s.source})</span>
              </li>
            ))}
          </ol>
          <p className="muted small">
            Gefährdung: {c.measure_hazard || "–"}
            {c.measure_legal_basis ? ` · Rechtsgrundlage: ${c.measure_legal_basis}` : ""}
          </p>
        </section>
      </div>

      <Offers c={c} />
      <Completions c={c} />

      {editOpen && <EditCaseDialog c={c} onClose={() => setEditOpen(false)} />}
      <EndCaseDialog id={c.id} open={endOpen} onClose={() => setEndOpen(false)} />
    </>
  );
}

function Offers({ c }: { c: CaseDetail }) {
  const can = c.permissions.includes("offer.manage") && c.status !== "beendet";
  const [day, setDay] = useState(todayBerlin());
  const [channel, setChannel] = useState("email");
  const [voiding, setVoiding] = useState<Offer | null>(null);
  const add = useAction((body: object) => api.post(`/cases/${c.id}/offers`, body), INVALIDATE);
  const respond = useAction(
    ({ offer, response }: { offer: Offer; response: string }) =>
      api.post(`/cases/${c.id}/offers/${offer.id}/response`, { response, response_on: todayBerlin() }),
    INVALIDATE,
  );
  const active = c.offers.filter((o) => !o.voided_at);
  async function submit(e: FormEvent) {
    e.preventDefault();
    await add.mutateAsync({ offered_on: day, channel }).catch(() => null);
  }
  return (
    <section className="card" aria-labelledby="angebote">
      <h2 id="angebote">{c.type === "pflicht" ? "Veranlassungen" : "Angebote"}</h2>
      {c.type === "pflicht" && (
        <p className="muted small">Bei Pflichtvorsorge ist eine Veranlassung kein Nachweis der Teilnahme.</p>
      )}
      <ErrorAlert error={add.error ?? respond.error} />
      {c.offers.length === 0 ? (
        <p className="muted">Noch nichts dokumentiert.</p>
      ) : (
        <div className="table-wrap" role="region" aria-label="Angebote und Veranlassungen" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Datum</th>
                <th>Weg</th>
                <th>Rückmeldung</th>
                <th>Erfasst</th>
                {can && <th>Aktionen</th>}
              </tr>
            </thead>
            <tbody>
              {c.offers.map((o) => (
                <tr key={o.id} className={o.voided_at ? "muted" : undefined}>
                  <td>{formatDate(o.offered_on)}</td>
                  <td>{CHANNELS[o.channel] ?? o.channel}</td>
                  <td>
                    {o.voided_at ? `Storniert: ${o.void_reason}` : RESPONSES[o.response]}
                    {o.response_on && !o.voided_at ? ` (${formatDate(o.response_on)})` : ""}
                  </td>
                  <td className="small">
                    {formatDateTime(o.created_at)}
                    {o.recorded_by_name ? ` · ${o.recorded_by_name}` : ""}
                  </td>
                  {can && (
                    <td className="actions">
                      {!o.voided_at && (
                        <>
                          {o.response === "offen" && (
                            <>
                              <button
                                className="link-btn"
                                onClick={() => respond.mutate({ offer: o, response: "angenommen" })}
                              >
                                Angenommen
                              </button>{" "}
                              <button
                                className="link-btn"
                                onClick={() => respond.mutate({ offer: o, response: "abgelehnt" })}
                              >
                                {c.type === "pflicht" ? "Nicht wahrgenommen" : "Abgelehnt"}
                              </button>{" "}
                            </>
                          )}
                          <button className="link-btn" onClick={() => setVoiding(o)}>
                            Stornieren
                          </button>
                        </>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {active.some((o) => o.response === "abgelehnt") && c.type !== "pflicht" && (
        <p className="muted small">
          Ein abgelehntes Angebot zählt als unterbreitet; ein Grund wird nicht gespeichert.
        </p>
      )}
      {can && (
        <form className="row" onSubmit={submit} style={{ alignItems: "end", marginTop: 12 }}>
          <Field
            label="Datum"
            type="date"
            value={day}
            max={todayBerlin()}
            onChange={(e) => setDay(e.target.value)}
            required
          />
          <SelectField
            label="Weg"
            value={channel}
            onChange={setChannel}
            options={Object.entries(CHANNELS).map(([value, label]) => ({ value, label }))}
          />
          <button className="btn primary" type="submit" disabled={add.isPending}>
            {c.type === "pflicht" ? "Veranlassung dokumentieren" : "Angebot dokumentieren"}
          </button>
        </form>
      )}
      {voiding && (
        <ReasonDialog
          title="Eintrag stornieren"
          path={`/cases/${c.id}/offers/${voiding.id}/void`}
          onClose={() => setVoiding(null)}
        />
      )}
    </section>
  );
}

function Completions({ c }: { c: CaseDetail }) {
  const canHr = c.permissions.includes("completion.confirm_hr");
  const canFile = c.permissions.includes("certificate.manage");
  const [correcting, setCorrecting] = useState<Completion | null>(null);
  const [removing, setRemoving] = useState<Completion | null>(null);
  const [adding, setAdding] = useState(false);
  const cert = useAction(
    ({ comp, status }: { comp: Completion; status: string }) =>
      api.post(`/cases/${c.id}/completions/${comp.id}/certificate`, {
        status,
        certificate_date: status === "ausstehend" ? null : todayBerlin(),
      }),
    INVALIDATE,
  );
  return (
    <section className="card" aria-labelledby="durchfuehrung">
      <div className="row space-between">
        <h2 id="durchfuehrung">Durchführung (Vorsorgekartei)</h2>
        {canHr && c.status !== "beendet" && (
          <button className="btn primary" onClick={() => setAdding(true)}>
            Durchführung quittieren
          </button>
        )}
      </div>
      <p className="muted small">
        Gespeichert werden nur Datum, Herkunft und Nachweisart – keine Diagnosen, Befunde oder Gründe.
      </p>
      <ErrorAlert error={cert.error} />
      {c.completions.length === 0 ? (
        <p className="muted">Keine Durchführung quittiert.</p>
      ) : (
        <ul className="timeline">
          {c.completions.map((comp) => (
            <li key={comp.id} className={comp.superseded_at ? "superseded" : undefined}>
              <strong>{formatDate(comp.performed_on)}</strong> – {COMPLETION_SOURCES[comp.source]}
              {comp.evidence_basis ? ` · ${EVIDENCE[comp.evidence_basis]}` : ""}
              {comp.evidence_reference ? ` (${comp.evidence_reference})` : ""}
              {comp.next_date_mode === "datum" && comp.next_date
                ? ` · nächster Termin ${formatDate(comp.next_date)}`
                : ""}
              <div className="small muted">
                erfasst {formatDateTime(comp.created_at)}
                {comp.recorded_by_name ? ` von ${comp.recorded_by_name}` : ""}
                {comp.letter_reference ? ` · Schreiben ${comp.letter_reference}` : ""}
                {comp.correction_reason ? ` · Berichtigung: ${comp.correction_reason}` : ""}
                {comp.superseded_at ? ` · ersetzt am ${formatDateTime(comp.superseded_at)}` : ""}
              </div>
              {!comp.superseded_at && (
                <div className="row">
                  <Badge kind={CERTIFICATE[comp.certificate_status].kind}>
                    {CERTIFICATE[comp.certificate_status].label}
                  </Badge>
                  {canHr && comp.certificate_status === "ausstehend" && !comp.certificate && (
                    <button className="link-btn" onClick={() => cert.mutate({ comp, status: "vorhanden" })}>
                      Bescheinigung liegt vor
                    </button>
                  )}
                  {canHr && comp.certificate_status === "vorhanden" && (
                    <button className="link-btn" onClick={() => cert.mutate({ comp, status: "geprueft" })}>
                      Als geprüft markieren
                    </button>
                  )}
                  {canHr && comp.source === "hr_nachweis" && (
                    <button className="link-btn" onClick={() => setCorrecting(comp)}>
                      Berichtigen
                    </button>
                  )}
                </div>
              )}
              {!comp.superseded_at && canFile && (
                <CertificateFile caseId={c.id} comp={comp} onRemove={() => setRemoving(comp)} />
              )}
            </li>
          ))}
        </ul>
      )}
      {adding && <CompletionDialog caseId={c.id} onClose={() => setAdding(false)} />}
      {correcting && (
        <CompletionDialog caseId={c.id} correcting={correcting} onClose={() => setCorrecting(null)} />
      )}
      {removing && (
        <ReasonDialog
          title="Fehlablage entfernen"
          path={`/cases/${c.id}/completions/${removing.id}/certificate/remove`}
          hint="Zum Beispiel „ärztlicher Befund statt Bescheinigung“. Der Dateiinhalt wird gelöscht."
          onClose={() => setRemoving(null)}
        />
      )}
    </section>
  );
}

/** Hochgeladene arbeitgeberseitige Bescheinigung: ansehen (protokolliert), hochladen, Fehlablage entfernen. */
function CertificateFile({
  caseId,
  comp,
  onRemove,
}: {
  caseId: string;
  comp: Completion;
  onRemove: () => void;
}) {
  const upload = useAction((file: File) => {
    const body = new FormData();
    body.append("file", file);
    return api.post(`/cases/${caseId}/completions/${comp.id}/certificate/file`, body);
  }, INVALIDATE);
  const f = comp.certificate;
  return (
    <div className="small">
      <ErrorAlert error={upload.error} />
      {f ? (
        <div className="row">
          <a
            href={`${API}/cases/${caseId}/completions/${comp.id}/certificate/file`}
            target="_blank"
            rel="noreferrer"
          >
            Bescheinigung ansehen ({f.mime === "application/pdf" ? "PDF" : "Bild"}, {formatBytes(f.size)})
          </a>
          <span className="muted">
            hochgeladen {formatDateTime(f.uploaded_at)} durch{" "}
            {f.uploaded_via === "betriebsarzt" ? "Betriebsarzt" : "Personalabteilung"}
          </span>
          <button className="link-btn" onClick={onRemove}>
            Als Fehlablage entfernen
          </button>
        </div>
      ) : (
        <label className="btn small file-btn">
          {upload.isPending ? "Wird hochgeladen …" : "Bescheinigung hochladen (PDF, JPEG, PNG)"}
          <input
            type="file"
            accept="application/pdf,image/jpeg,image/png"
            disabled={upload.isPending}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) upload.mutate(file);
              e.target.value = "";
            }}
          />
        </label>
      )}
    </div>
  );
}

function CompletionDialog({
  caseId,
  correcting,
  onClose,
}: {
  caseId: string;
  correcting?: Completion;
  onClose: () => void;
}) {
  const [performed, setPerformed] = useState(correcting?.performed_on ?? todayBerlin());
  const [evidence, setEvidence] = useState(correcting?.evidence_basis ?? "vorsorgebescheinigung");
  const [reference, setReference] = useState(correcting?.evidence_reference ?? "");
  const [mode, setMode] = useState(correcting?.next_date_mode ?? "keine_angabe");
  const [next, setNext] = useState(correcting?.next_date ?? "");
  const [reason, setReason] = useState("");
  const [withdraw, setWithdraw] = useState(false);
  const save = useAction(
    (body: object) =>
      correcting
        ? api.post(`/cases/${caseId}/completions/${correcting.id}/correct`, body)
        : api.post(`/cases/${caseId}/completions`, body),
    INVALIDATE,
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const data = {
      performed_on: performed,
      next_date_mode: mode,
      next_date: mode === "datum" ? orNull(next) : null,
      evidence_basis: evidence,
      evidence_reference: orNull(reference),
    };
    const body = correcting ? { reason, withdraw, data: withdraw ? null : data } : data;
    if (
      await save.mutateAsync(body).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  const err = (k: string) => fieldError(save.error, k);
  return (
    <Dialog open title={correcting ? "Quittierung berichtigen" : "Durchführung quittieren"} onClose={onClose}>
      <form onSubmit={submit}>
        <p className="muted small">
          Die Personalabteilung quittiert auf Grundlage eines Nachweises. Die bisherige Angabe bleibt bei
          einer Berichtigung nachvollziehbar erhalten.
        </p>
        <ErrorAlert error={save.error} />
        {correcting && (
          <>
            <Field
              label="Grund der Berichtigung"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              required
              minLength={5}
              error={err("reason")}
            />
            <label className="check">
              <input type="checkbox" checked={withdraw} onChange={(e) => setWithdraw(e.target.checked)} />
              <span>Quittierung vollständig zurücknehmen</span>
            </label>
          </>
        )}
        {!withdraw && (
          <>
            <Field
              label="Durchgeführt am"
              type="date"
              value={performed}
              max={todayBerlin()}
              onChange={(e) => setPerformed(e.target.value)}
              required
              error={err("performed_on")}
            />
            <SelectField
              label="Nachweis"
              value={evidence}
              onChange={setEvidence}
              options={Object.entries(EVIDENCE).map(([value, label]) => ({ value, label }))}
              error={err("evidence_basis")}
            />
            <Field
              label="Bezeichnung des Nachweises (optional)"
              value={reference}
              maxLength={200}
              onChange={(e) => setReference(e.target.value)}
              hint="z. B. Ablageort oder Datum der Bescheinigung – keine medizinischen Inhalte"
            />
            <SelectField
              label="Nächster Termin laut Betriebsarzt"
              value={mode}
              onChange={(v) => setMode(v as "datum" | "keine_angabe")}
              options={[
                { value: "keine_angabe", label: "Keine Angabe – regelhafte Frist gilt" },
                { value: "datum", label: "Datum angegeben" },
              ]}
            />
            {mode === "datum" && (
              <Field
                label="Nächster Termin"
                type="date"
                value={next}
                onChange={(e) => setNext(e.target.value)}
                required
                error={err("next_date")}
              />
            )}
          </>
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

function EditCaseDialog({ c, onClose }: { c: CaseDetail; onClose: () => void }) {
  const providers = useProviders();
  const [start, setStart] = useState(c.activity_start ?? "");
  const [target, setTarget] = useState(c.target_date ?? "");
  const [provider, setProvider] = useState(c.provider_id ?? "");
  const save = useAction((body: object) => api.put(`/cases/${c.id}`, body), INVALIDATE);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      version: c.version,
      activity_start: orNull(start),
      target_date: orNull(target),
      provider_id: orNull(provider),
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
    <Dialog open title="Falldaten bearbeiten" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field
          label="Beginn der Tätigkeit"
          type="date"
          value={start}
          onChange={(e) => setStart(e.target.value)}
        />
        <Field
          label="Wunschtermin bzw. früherer Zieltermin"
          type="date"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          hint="Ein früherer Termin hat Vorrang; ein späterer verlängert keine Frist."
        />
        <SelectField
          label="Betriebsarztdienst"
          value={provider}
          onChange={setProvider}
          options={[
            { value: "", label: "Nicht zugeordnet" },
            ...(providers.data ?? []).map((p) => ({ value: p.id, label: p.name })),
          ]}
        />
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

function EndCaseDialog({ id, open, onClose }: { id: string; open: boolean; onClose: () => void }) {
  if (!open) return null;
  return (
    <ReasonDialog
      title="Fall beenden"
      path={`/cases/${id}/end`}
      onClose={onClose}
      hint="z. B. Tätigkeit beendet oder Anlass entfallen"
    />
  );
}

function ReasonDialog({
  title,
  path,
  onClose,
  hint,
}: {
  title: string;
  path: string;
  onClose: () => void;
  hint?: string;
}) {
  const [reason, setReason] = useState("");
  const run = useAction((body: object) => api.post(path, body), INVALIDATE);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await run.mutateAsync({ reason }).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title={title} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={run.error} />
        <Field
          label="Begründung"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          required
          minLength={5}
          maxLength={300}
          hint={hint ?? "Organisatorischer Grund, keine medizinischen Angaben"}
        />
        <div className="row end">
          <button className="btn" type="button" onClick={onClose}>
            Abbrechen
          </button>
          <button className="btn primary" type="submit" disabled={run.isPending}>
            Bestätigen
          </button>
        </div>
      </form>
    </Dialog>
  );
}
