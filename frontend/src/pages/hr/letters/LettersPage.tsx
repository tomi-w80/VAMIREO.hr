import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, openPdf } from "../../../api/client";
import { useAction, useUnitOptions } from "../../../api/hooks";
import type {
  AppointmentListItem,
  BatchItem,
  DraftsResult,
  LetterListItem,
  Suggestion,
} from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import {
  LETTER_CHANNELS,
  LETTER_KINDS,
  LETTER_STATUS,
  MEASURE_TYPES,
  formatDate,
  formatTime,
  unitLabel,
} from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField } from "../../../components/ui";
import { Badge, Light } from "../common";

const LISTS: { key: string; label: string }[] = [
  { key: "vorschlaege", label: "Vorschlagsliste" },
  { key: "offen", label: "Offen" },
  { key: "entwurf", label: "Entwürfe" },
  { key: "freigegeben", label: "Freigegeben" },
  { key: "versandklaerung", label: "Versandklärung" },
  { key: "uebermittelt", label: "Übermittelt" },
  { key: "storniert", label: "Storniert" },
];

export function LetterStatus({ status }: { status: string }) {
  const s = LETTER_STATUS[status] ?? { label: status, kind: "" as const };
  return <Badge kind={s.kind}>{s.label}</Badge>;
}

export function LettersPage() {
  const [params, setParams] = useSearchParams();
  const list = params.get("liste") ?? "vorschlaege";
  const select = (key: string) => {
    const next = new URLSearchParams();
    next.set("liste", key);
    setParams(next, { replace: true });
  };
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Schreiben</h1>
          <p className="muted">
            Personalisierte Einladungen und Angebote als PDF. Versendet wird nur, was Sie ausdrücklich
            freigeben; jedes Schreiben wird vorher einzeln geprüft.
          </p>
        </div>
      </div>
      <nav className="worklists" aria-label="Arbeitslisten">
        {LISTS.map((w) => (
          <button
            key={w.key}
            type="button"
            className={`btn${list === w.key ? " primary" : ""}`}
            aria-pressed={list === w.key}
            onClick={() => select(w.key)}
          >
            {w.label}
          </button>
        ))}
      </nav>
      {list === "vorschlaege" ? <Suggestions /> : <LetterList worklist={list} />}
    </>
  );
}

function Suggestions() {
  const [days, setDays] = useState("90");
  const [unit, setUnit] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [open, setOpen] = useState(false);
  const units = useUnitOptions();
  const query = new URLSearchParams({ days });
  if (unit) query.set("org_unit_id", unit);
  const data = useQuery({
    queryKey: ["letters", "suggestions", query.toString()],
    queryFn: () => api.get<Suggestion[]>(`/letters/suggestions?${query}`),
  });
  const rows = data.data ?? [];
  const toggle = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };
  const allSelected = rows.length > 0 && rows.every((r) => selected.has(r.case_id));
  return (
    <div className="card">
      <p className="muted">
        Fälle mit Fälligkeit im gewählten Zeitraum, für die noch kein Angebot bzw. keine Einladung vorliegt.
        Mehrere Anlässe derselben Person und Art werden in einem Schreiben gebündelt.
      </p>
      <div className="filter-bar">
        <SelectField
          label="Fällig innerhalb von"
          value={days}
          onChange={setDays}
          options={[30, 60, 90, 180, 365].map((d) => ({ value: String(d), label: `${d} Tagen` }))}
        />
        <SelectField
          label="Organisationseinheit"
          value={unit}
          onChange={setUnit}
          options={[
            { value: "", label: "Alle" },
            ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
          ]}
        />
      </div>
      {selected.size > 0 && (
        <div className="row" style={{ marginTop: 12 }}>
          <span>{selected.size} ausgewählt</span>
          <button className="btn primary" type="button" onClick={() => setOpen(true)}>
            Entwürfe anlegen
          </button>
        </div>
      )}
      <ErrorAlert error={data.error} />
      {data.isLoading ? (
        <Loading />
      ) : (
        <div
          className="table-wrap"
          role="region"
          aria-label="Vorschlagsliste"
          tabIndex={0}
          style={{ marginTop: 12 }}
        >
          <table>
            <thead>
              <tr>
                <th>
                  <input
                    type="checkbox"
                    aria-label="Alle auswählen"
                    checked={allSelected}
                    onChange={() =>
                      setSelected(allSelected ? new Set() : new Set(rows.map((r) => r.case_id)))
                    }
                  />
                </th>
                <th>Person</th>
                <th>Maßnahme</th>
                <th>Art</th>
                <th>Fällig</th>
                <th>Ampel</th>
                <th>Zustellweg</th>
                <th>Termin</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.case_id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`${s.employee_name}, ${s.measure_title} auswählen`}
                      checked={selected.has(s.case_id)}
                      onChange={() => toggle(s.case_id)}
                    />
                  </td>
                  <td>
                    <Link to={`/faelle/${s.case_id}`}>{s.employee_name}</Link>
                    <div className="small muted">
                      {s.personnel_number}
                      {s.org_unit_name ? ` · ${s.org_unit_name}` : ""}
                    </div>
                  </td>
                  <td>{s.measure_title}</td>
                  <td>{MEASURE_TYPES[s.type]}</td>
                  <td>{formatDate(s.due_date)}</td>
                  <td>
                    <Light value={s.light} short />
                  </td>
                  <td className="small">
                    {s.has_email ? (
                      "E-Mail"
                    ) : s.has_address ? (
                      "Papier (keine E-Mail)"
                    ) : (
                      <Badge kind="warn">Adresse fehlt</Badge>
                    )}
                  </td>
                  <td className="small">{s.appointment_text ?? "–"}</td>
                </tr>
              ))}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={8} className="muted">
                    Keine Vorschläge im gewählten Zeitraum.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      <DraftDialog
        open={open}
        caseIds={[...selected]}
        onClose={(done) => {
          setOpen(false);
          if (done) setSelected(new Set());
        }}
      />
    </div>
  );
}

export function DraftDialog({
  open,
  caseIds,
  onClose,
  appointmentId,
}: {
  open: boolean;
  caseIds: string[];
  onClose: (done: boolean) => void;
  appointmentId?: string;
}) {
  const { can } = useAuth();
  const navigate = useNavigate();
  const [channel, setChannel] = useState("");
  const [kind, setKind] = useState("");
  const [appointment, setAppointment] = useState(appointmentId ?? "");
  const [responseBy, setResponseBy] = useState("");
  const [result, setResult] = useState<DraftsResult | null>(null);
  const canAppointments = can("appointment.manage");
  const appointments = useQuery({
    queryKey: ["appointments", "open"],
    queryFn: () => api.get<AppointmentListItem[]>("/appointments?status=geplant"),
    enabled: open && canAppointments && !appointmentId,
  });
  const run = useAction(
    (body: object) => api.post<DraftsResult>("/letters/drafts", body),
    [["letters"], ["appointments"], ["dashboard"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await run
      .mutateAsync({
        case_ids: caseIds,
        channel: channel || null,
        kind: kind || null,
        appointment_id: appointment || null,
        response_by: responseBy || null,
      })
      .catch(() => null);
    if (r) setResult(r);
  }
  const close = () => {
    const done = result !== null;
    setResult(null);
    run.reset();
    onClose(done);
  };
  return (
    <Dialog open={open} title="Entwürfe anlegen" onClose={close}>
      {result ? (
        <>
          <Alert kind={result.skipped.length || result.warnings.length ? "warn" : "ok"}>
            {result.letters.length} Entwürfe angelegt
            {result.skipped.length ? `, ${result.skipped.length} Fälle übersprungen` : ""}.
          </Alert>
          {(result.skipped.length > 0 || result.warnings.length > 0) && (
            <ul>
              {result.skipped.map((s) => (
                <li key={s.case_id}>{s.reason}</li>
              ))}
              {result.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          )}
          <div className="row end">
            <button className="btn" type="button" onClick={close}>
              Schließen
            </button>
            {result.letters.length > 0 && (
              <button
                className="btn primary"
                type="button"
                onClick={() => {
                  close();
                  navigate("/schreiben?liste=entwurf");
                }}
              >
                Zu den Entwürfen
              </button>
            )}
          </div>
        </>
      ) : (
        <form onSubmit={submit}>
          <p>
            Für {caseIds.length} Fälle werden Entwürfe angelegt – je Person und Art ein Schreiben. Es wird
            noch nichts versendet.
          </p>
          <ErrorAlert error={run.error} />
          <SelectField
            label="Zustellweg"
            value={channel}
            onChange={setChannel}
            hint="Automatisch: E-Mail, wenn eine gültige Adresse hinterlegt ist, sonst Papier."
            options={[
              { value: "", label: "Automatisch" },
              ...Object.entries(LETTER_CHANNELS).map(([value, label]) => ({ value, label })),
            ]}
          />
          <SelectField
            label="Art des Schreibens"
            value={kind}
            onChange={setKind}
            hint="Automatisch: nach Art der Maßnahme (Pflicht, Angebot, Wunsch, freiwillig)."
            options={[
              { value: "", label: "Automatisch" },
              { value: "erinnerung", label: "Erinnerung" },
            ]}
          />
          {canAppointments && !appointmentId && (
            <SelectField
              label="Termin"
              value={appointment}
              onChange={setAppointment}
              hint="Ohne Termin enthält das Schreiben den Weg zur Terminvereinbarung."
              options={[
                { value: "", label: "Ohne festen Termin" },
                ...(appointments.data ?? []).map((a) => ({
                  value: a.id,
                  label: `${formatDate(a.day)} ${formatTime(a.start_time)} · ${a.place} (${a.provider_name})`,
                })),
              ]}
            />
          )}
          <Field
            label="Rückmeldung bis"
            type="date"
            value={responseBy}
            hint="Leer: nach der eingestellten Frist."
            onChange={(e) => setResponseBy(e.target.value)}
          />
          <div className="row end">
            <button className="btn" type="button" onClick={close}>
              Abbrechen
            </button>
            <button className="btn primary" type="submit" disabled={run.isPending}>
              Entwürfe anlegen
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

function LetterList({ worklist }: { worklist: string }) {
  const { can } = useAuth();
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [batch, setBatch] = useState<BatchItem[] | null>(null);
  const [printError, setPrintError] = useState<unknown>(null);
  const query = new URLSearchParams({ worklist });
  if (q) query.set("q", q);
  const data = useQuery({
    queryKey: ["letters", query.toString()],
    queryFn: () => api.get<LetterListItem[]>(`/letters?${query}`),
  });
  const run = useAction(
    (ids: string[]) => api.post<{ items: BatchItem[] }>("/letters/batch/release-send", { letter_ids: ids }),
    [["letters"], ["dashboard"]],
  );
  const rows = data.data ?? [];
  const canSend = can("letter.send");
  const selectable = (l: LetterListItem) => ["entwurf", "freigegeben"].includes(l.status);
  const toggle = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };
  const chosen = rows.filter((r) => selected.has(r.id));
  const printable = chosen.filter((r) => r.channel === "papier" && r.status === "freigegeben");
  return (
    <div className="card">
      <div className="filter-bar">
        <Field
          label="Suche"
          type="search"
          placeholder="Name, Personalnummer oder Referenz"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      {canSend && chosen.length > 0 && (
        <div className="row" style={{ marginTop: 12 }}>
          <span>{chosen.length} ausgewählt</span>
          <button
            className="btn primary"
            type="button"
            disabled={run.isPending}
            onClick={async () => {
              const r = await run.mutateAsync(chosen.map((c) => c.id)).catch(() => null);
              if (r) {
                setBatch(r.items);
                setSelected(new Set());
              }
            }}
          >
            Prüfen, freigeben und versenden
          </button>
          {printable.length > 0 && (
            <button
              className="btn"
              type="button"
              onClick={() =>
                openPdf("/letters/print", { letter_ids: printable.map((p) => p.id) }).catch(setPrintError)
              }
            >
              {printable.length} Papier-Schreiben drucken
            </button>
          )}
        </div>
      )}
      <ErrorAlert error={data.error ?? run.error ?? printError} />
      {data.isLoading ? (
        <Loading />
      ) : (
        <div
          className="table-wrap"
          role="region"
          aria-label="Schreiben"
          tabIndex={0}
          style={{ marginTop: 12 }}
        >
          <table>
            <thead>
              <tr>
                {canSend && (
                  <th>
                    <span className="sr-only">Auswahl</span>
                  </th>
                )}
                <th>Referenz</th>
                <th>Person</th>
                <th>Art</th>
                <th>Anlässe</th>
                <th>Weg</th>
                <th>Termin</th>
                <th>Status</th>
                <th>Stand</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((l) => (
                <tr key={l.id}>
                  {canSend && (
                    <td>
                      {selectable(l) && (
                        <input
                          type="checkbox"
                          aria-label={`Schreiben ${l.reference} an ${l.employee_name} auswählen`}
                          checked={selected.has(l.id)}
                          onChange={() => toggle(l.id)}
                        />
                      )}
                    </td>
                  )}
                  <td>
                    <Link to={`/schreiben/${l.id}`}>{l.reference}</Link>
                  </td>
                  <td>
                    {l.employee_name}
                    <div className="small muted">{l.personnel_number}</div>
                  </td>
                  <td>{LETTER_KINDS[l.kind] ?? l.kind}</td>
                  <td className="small">{l.measures.join(", ")}</td>
                  <td>{LETTER_CHANNELS[l.channel]}</td>
                  <td className="small">{l.appointment_text ?? "–"}</td>
                  <td>
                    <LetterStatus status={l.status} />
                    {l.failure_note && <div className="small">{l.failure_note}</div>}
                  </td>
                  <td className="small">
                    {l.sent_at
                      ? `versandt ${formatDate(l.sent_at)}`
                      : l.handed_over_on
                        ? `übergeben ${formatDate(l.handed_over_on)}`
                        : l.released_at
                          ? `freigegeben ${formatDate(l.released_at)}`
                          : `angelegt ${formatDate(l.created_at)}`}
                  </td>
                </tr>
              ))}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={canSend ? 9 : 8} className="muted">
                    Keine Schreiben in dieser Liste.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      <Dialog open={batch !== null} title="Ergebnis des Serienversands" onClose={() => setBatch(null)}>
        {batch && (
          <>
            <Alert kind={batch.every((b) => b.ok) ? "ok" : "warn"}>
              {batch.filter((b) => b.ok).length} von {batch.length} Schreiben bearbeitet. Blockierte Schreiben
              bleiben als Entwurf stehen.
            </Alert>
            <ul>
              {batch.map((b) => (
                <li key={b.letter_id}>
                  <Link to={`/schreiben/${b.letter_id}`}>{b.reference}</Link> ({b.employee_name}):{" "}
                  {b.ok ? b.message : <strong>{b.message}</strong>}
                </li>
              ))}
            </ul>
            <div className="row end">
              <button className="btn primary" type="button" onClick={() => setBatch(null)}>
                Schließen
              </button>
            </div>
          </>
        )}
      </Dialog>
    </div>
  );
}
