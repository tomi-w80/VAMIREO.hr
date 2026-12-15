import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { AppointmentDetail, AppointmentListItem, CaseListItem } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import {
  APPOINTMENT_STATUS,
  ASSIGNMENT_STATUS,
  LETTER_KINDS,
  MEASURE_TYPES,
  formatDate,
  formatDateTime,
  formatTime,
  todayBerlin,
} from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField, TextArea } from "../../../components/ui";
import { Badge, orNull, useLocationOptions, useProviders } from "../common";
import { LetterStatus } from "./LettersPage";

function StatusBadge({ status }: { status: string }) {
  const s = APPOINTMENT_STATUS[status] ?? { label: status, kind: "" as const };
  return <Badge kind={s.kind}>{s.label}</Badge>;
}

const timeRange = (a: AppointmentListItem) =>
  [formatTime(a.start_time), a.end_time ? `bis ${formatTime(a.end_time)}` : ""].filter(Boolean).join(" ");

export function AppointmentsPage() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const [from, setFrom] = useState(todayBerlin());
  const [provider, setProvider] = useState("");
  const [open, setOpen] = useState(false);
  const providers = useProviders();
  const query = new URLSearchParams({ date_from: from });
  if (provider) query.set("provider_id", provider);
  const data = useQuery({
    queryKey: ["appointments", query.toString()],
    queryFn: () => api.get<AppointmentListItem[]>(`/appointments?${query}`),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Termine</h1>
          <p className="muted">
            Vorsorgetermine je Betriebsarztdienst. Ein Termin kann mehrere Anlässe einer Person bündeln; jeder
            Anlass wird getrennt quittiert.
          </p>
        </div>
        {can("appointment.manage") && (
          <button className="btn primary" type="button" onClick={() => setOpen(true)}>
            Termin anlegen
          </button>
        )}
      </div>
      <div className="card">
        <div className="filter-bar">
          <Field label="Ab" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          <SelectField
            label="Dienst"
            value={provider}
            onChange={setProvider}
            options={[
              { value: "", label: "Alle" },
              ...(providers.data ?? []).map((p) => ({ value: p.id, label: p.name })),
            ]}
          />
        </div>
        <ErrorAlert error={data.error} />
        {data.isLoading ? (
          <Loading />
        ) : (
          <div
            className="table-wrap"
            role="region"
            aria-label="Termine"
            tabIndex={0}
            style={{ marginTop: 12 }}
          >
            <table>
              <thead>
                <tr>
                  <th>Datum</th>
                  <th>Uhrzeit</th>
                  <th>Ort</th>
                  <th>Dienst</th>
                  <th>Belegung</th>
                  <th>Status</th>
                  <th>Hinweise</th>
                </tr>
              </thead>
              <tbody>
                {data.data?.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <Link to={`/termine/${a.id}`}>{formatDate(a.day)}</Link>
                    </td>
                    <td>{timeRange(a) || "–"}</td>
                    <td>
                      {a.place}
                      {a.location_name && <div className="small muted">{a.location_name}</div>}
                    </td>
                    <td>{a.provider_name}</td>
                    <td>
                      {a.assigned}
                      {a.capacity ? ` / ${a.capacity}` : ""}
                    </td>
                    <td>
                      <StatusBadge status={a.status} />
                    </td>
                    <td className="small">{a.warnings.map((w) => w.text).join(" · ")}</td>
                  </tr>
                ))}
                {data.data?.length === 0 && (
                  <tr>
                    <td colSpan={7} className="muted">
                      Keine Termine ab diesem Datum.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <AppointmentDialog
        open={open}
        onClose={(id) => {
          setOpen(false);
          if (id) navigate(`/termine/${id}`);
        }}
      />
    </>
  );
}

function AppointmentDialog({
  open,
  onClose,
  current,
}: {
  open: boolean;
  onClose: (id?: string) => void;
  current?: AppointmentDetail;
}) {
  const providers = useProviders();
  const locations = useLocationOptions();
  const [form, setForm] = useState({
    provider_id: current?.provider_id ?? "",
    day: current?.day ?? "",
    start_time: current?.start_time?.slice(0, 5) ?? "",
    end_time: current?.end_time?.slice(0, 5) ?? "",
    place: current?.place ?? "",
    location_id: "",
    capacity: current?.capacity ? String(current.capacity) : "",
    note: current?.note ?? "",
    reason: "",
  });
  const [notice, setNotice] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (v: string) => setForm({ ...form, [k]: v });
  const save = useAction(
    (body: object): Promise<{ message?: string; id?: string }> =>
      current
        ? api.put<{ message: string; notices: string[] }>(`/appointments/${current.id}`, body)
        : api.post<AppointmentDetail>("/appointments", body),
    [["appointments"], ["letters"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      provider_id: form.provider_id,
      day: form.day,
      start_time: orNull(form.start_time),
      end_time: orNull(form.end_time),
      place: form.place,
      location_id: orNull(form.location_id),
      capacity: form.capacity ? Number(form.capacity) : null,
      note: orNull(form.note),
      ...(current ? { version: current.version, reason: orNull(form.reason) } : {}),
    };
    const r = await save.mutateAsync(body).catch(() => null);
    if (!r) return;
    if (current) setNotice(r.message ?? "Gespeichert.");
    else onClose(r.id);
  }
  const close = () => {
    setNotice(null);
    save.reset();
    onClose();
  };
  const hasAssigned = (current?.assigned ?? 0) > 0;
  return (
    <Dialog open={open} title={current ? "Termin ändern" : "Termin anlegen"} onClose={close}>
      {notice ? (
        <>
          <Alert kind="ok">{notice}</Alert>
          <div className="row end">
            <button className="btn primary" type="button" onClick={close}>
              Schließen
            </button>
          </div>
        </>
      ) : (
        <form onSubmit={submit}>
          <ErrorAlert error={save.error} />
          <SelectField
            label="Betriebsarztdienst"
            value={form.provider_id}
            onChange={set("provider_id")}
            required
            options={[
              { value: "", label: "Bitte wählen" },
              ...(providers.data ?? []).filter((p) => p.active).map((p) => ({ value: p.id, label: p.name })),
            ]}
          />
          <Field
            label="Datum"
            type="date"
            value={form.day}
            onChange={(e) => set("day")(e.target.value)}
            required
          />
          <div className="grid-2">
            <Field
              label="Beginn"
              type="time"
              value={form.start_time}
              onChange={(e) => set("start_time")(e.target.value)}
            />
            <Field
              label="Ende"
              type="time"
              value={form.end_time}
              onChange={(e) => set("end_time")(e.target.value)}
            />
          </div>
          <Field
            label="Ort"
            value={form.place}
            maxLength={300}
            hint="Wie er im Schreiben erscheinen soll, z. B. „Praxis, Musterstraße 2, Raum 1“."
            onChange={(e) => set("place")(e.target.value)}
            required
          />
          <SelectField
            label="Standort (optional)"
            value={form.location_id}
            onChange={set("location_id")}
            options={[
              { value: "", label: "–" },
              ...(locations.data ?? []).map((l) => ({ value: l.id, label: l.name })),
            ]}
          />
          <Field
            label="Kapazität (Personen, optional)"
            type="number"
            min={1}
            max={500}
            value={form.capacity}
            onChange={(e) => set("capacity")(e.target.value)}
          />
          <Field
            label="Organisatorische Notiz (optional)"
            value={form.note}
            maxLength={500}
            hint="Keine Gesundheitsangaben."
            onChange={(e) => set("note")(e.target.value)}
          />
          {current && hasAssigned && (
            <TextArea
              label="Grund der Änderung"
              hint="Pflicht, wenn sich Datum, Uhrzeit, Ort oder Dienst ändern. Bereits übermittelte Schreiben erhalten eine Änderungsmitteilung als Entwurf."
              value={form.reason}
              onChange={set("reason")}
              maxLength={300}
            />
          )}
          <div className="row end">
            <button className="btn" type="button" onClick={close}>
              Abbrechen
            </button>
            <button className="btn primary" type="submit" disabled={save.isPending}>
              Speichern
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

export function AppointmentDetailPage() {
  const { id = "" } = useParams();
  const { can } = useAuth();
  const [dialog, setDialog] = useState<"" | "edit" | "cancel" | "assign">("");
  const data = useQuery({
    queryKey: ["appointments", id],
    queryFn: () => api.get<AppointmentDetail>(`/appointments/${id}`),
  });
  const setStatus = useAction(
    ({ ac, status }: { ac: string; status: string }) =>
      api.put<AppointmentDetail>(`/appointments/${id}/cases/${ac}`, { status }),
    [["appointments"], ["cases"]],
  );
  if (data.isLoading) return <Loading />;
  if (!data.data) return <ErrorAlert error={data.error} />;
  const a = data.data;
  const manage = can("appointment.manage");
  return (
    <>
      <div className="page-head">
        <div>
          <p className="small">
            <Link to="/termine">Termine</Link>
          </p>
          <h1>
            Termin am {formatDate(a.day)} {formatTime(a.start_time)}
          </h1>
          <p className="muted">
            {a.place} · {a.provider_name} · <StatusBadge status={a.status} />
          </p>
        </div>
        {manage && a.status !== "abgesagt" && (
          <div className="row">
            <button className="btn" type="button" onClick={() => setDialog("edit")}>
              Ändern
            </button>
            <button className="btn danger" type="button" onClick={() => setDialog("cancel")}>
              Absagen
            </button>
          </div>
        )}
      </div>
      {a.warnings.map((w, i) => (
        <Alert key={i} kind="warn">
          {w.text}
        </Alert>
      ))}
      <ErrorAlert error={setStatus.error} />
      <section className="card">
        <div className="row spread">
          <h2>Zugeordnete Anlässe</h2>
          {manage && can("case.manage") && a.status !== "abgesagt" && (
            <button className="btn" type="button" onClick={() => setDialog("assign")}>
              Fälle zuordnen
            </button>
          )}
        </div>
        <p className="small muted">
          Belegung {a.assigned}
          {a.capacity ? ` von ${a.capacity}` : ""}. Der Terminstatus ersetzt keine Quittierung; die Fälligkeit
          ändert sich dadurch nicht.
          {a.hidden_assignments > 0 &&
            ` ${a.hidden_assignments} weitere Zuordnungen liegen außerhalb Ihres Bereichs.`}
        </p>
        <div className="table-wrap" role="region" aria-label="Zugeordnete Anlässe" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Person</th>
                <th>Anlass</th>
                <th>Fällig</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {a.assignments.map((x) => (
                <tr key={x.id}>
                  <td>
                    {x.employee_name}
                    <div className="small muted">{x.personnel_number}</div>
                  </td>
                  <td>
                    <Link to={`/faelle/${x.case_id}`}>{x.measure_title}</Link>
                    <div className="small muted">{MEASURE_TYPES[x.type]}</div>
                  </td>
                  <td>
                    {formatDate(x.due_date)}
                    {x.due_date && x.due_date < a.day && <div className="small">Termin nach Fälligkeit</div>}
                  </td>
                  <td>
                    {manage ? (
                      <select
                        aria-label={`Status für ${x.employee_name}, ${x.measure_title}`}
                        value={x.status}
                        onChange={(e) => setStatus.mutate({ ac: x.id, status: e.target.value })}
                      >
                        {Object.entries(ASSIGNMENT_STATUS)
                          .filter(([k]) => k !== "verschoben" || x.status === "verschoben")
                          .map(([value, label]) => (
                            <option key={value} value={value}>
                              {label}
                            </option>
                          ))}
                      </select>
                    ) : (
                      ASSIGNMENT_STATUS[x.status]
                    )}
                  </td>
                </tr>
              ))}
              {a.assignments.length === 0 && (
                <tr>
                  <td colSpan={4} className="muted">
                    Noch keine Anlässe zugeordnet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
      {a.letters.length > 0 && (
        <section className="card">
          <h2>Schreiben zu diesem Termin</h2>
          <ul className="plain">
            {a.letters.map((l) => (
              <li key={l.id}>
                <Link to={`/schreiben/${l.id}`}>{l.reference}</Link> · {LETTER_KINDS[l.kind]} an{" "}
                {l.employee_name} <LetterStatus status={l.status} />
              </li>
            ))}
          </ul>
        </section>
      )}
      {a.changes.length > 0 && (
        <section className="card">
          <h2>Änderungsverlauf</h2>
          <ul className="plain">
            {a.changes.map((c, i) => (
              <li key={i}>
                {formatDateTime(c.changed_at)} · {c.kind === "abgesagt" ? "abgesagt" : "geändert"}
                {c.changed_by_name ? ` von ${c.changed_by_name}` : ""}
                {c.reason ? ` – ${c.reason}` : ""}
              </li>
            ))}
          </ul>
        </section>
      )}
      {dialog === "edit" && <AppointmentDialog open current={a} onClose={() => setDialog("")} />}
      <CancelDialog open={dialog === "cancel"} id={a.id} onClose={() => setDialog("")} />
      <AssignDialog open={dialog === "assign"} appointment={a} onClose={() => setDialog("")} />
    </>
  );
}

function CancelDialog({ open, id, onClose }: { open: boolean; id: string; onClose: () => void }) {
  const [reason, setReason] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const run = useAction(
    (body: object) => api.post<{ message: string }>(`/appointments/${id}/cancel`, body),
    [["appointments"], ["letters"], ["cases"]],
  );
  const close = () => {
    setMessage(null);
    setReason("");
    run.reset();
    onClose();
  };
  return (
    <Dialog open={open} title="Termin absagen" onClose={close}>
      {message ? (
        <>
          <Alert kind="ok">{message}</Alert>
          <div className="row end">
            <button className="btn primary" type="button" onClick={close}>
              Schließen
            </button>
          </div>
        </>
      ) : (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const r = await run.mutateAsync({ reason }).catch(() => null);
            if (r) setMessage(r.message);
          }}
        >
          <p>
            Die zugeordneten Fälle bleiben offen und erscheinen in der Arbeitsliste „Termin erforderlich“. Wer
            bereits ein Schreiben erhalten hat, bekommt eine Absage als Entwurf.
          </p>
          <ErrorAlert error={run.error} />
          <TextArea
            label="Grund"
            hint="Organisatorisch, keine Gesundheitsangaben."
            value={reason}
            onChange={setReason}
            required
            maxLength={300}
          />
          <div className="row end">
            <button className="btn" type="button" onClick={close}>
              Abbrechen
            </button>
            <button className="btn danger" type="submit" disabled={run.isPending || reason.trim().length < 5}>
              Termin absagen
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

function AssignDialog({
  open,
  appointment,
  onClose,
}: {
  open: boolean;
  appointment: AppointmentDetail;
  onClose: () => void;
}) {
  const [q, setQ] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [warnings, setWarnings] = useState<string[] | null>(null);
  const cases = useQuery({
    queryKey: ["cases", "assign", q],
    queryFn: () => api.get<CaseListItem[]>(`/cases?q=${encodeURIComponent(q)}`),
    enabled: open && q.trim().length >= 2,
  });
  const run = useAction(
    (ids: string[]) =>
      api.post<{ assigned: string[]; warnings: { text: string }[] }>(
        `/appointments/${appointment.id}/cases`,
        {
          case_ids: ids,
        },
      ),
    [["appointments"]],
  );
  const close = () => {
    setSelected(new Set());
    setWarnings(null);
    setQ("");
    run.reset();
    onClose();
  };
  const toggle = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };
  return (
    <Dialog open={open} title="Fälle zuordnen" onClose={close}>
      {warnings ? (
        <>
          <Alert kind={warnings.length ? "warn" : "ok"}>
            Zugeordnet.{warnings.length ? " Bitte beachten:" : ""}
          </Alert>
          <ul>
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
          <p className="small muted">Schreiben mit diesem Termin legen Sie über „Schreiben“ an.</p>
          <div className="row end">
            <button className="btn primary" type="button" onClick={close}>
              Schließen
            </button>
          </div>
        </>
      ) : (
        <>
          <ErrorAlert error={run.error ?? cases.error} />
          <Field
            label="Person oder Maßnahme suchen"
            type="search"
            value={q}
            hint="Mindestens zwei Zeichen."
            onChange={(e) => setQ(e.target.value)}
          />
          <ul className="plain">
            {(cases.data ?? []).slice(0, 50).map((c) => (
              <li key={c.id}>
                <label>
                  <input type="checkbox" checked={selected.has(c.id)} onChange={() => toggle(c.id)} />{" "}
                  {c.employee_name} – {c.measure_title} (fällig {formatDate(c.due_date)})
                </label>
              </li>
            ))}
          </ul>
          <div className="row end">
            <button className="btn" type="button" onClick={close}>
              Abbrechen
            </button>
            <button
              className="btn primary"
              type="button"
              disabled={selected.size === 0 || run.isPending}
              onClick={async () => {
                const r = await run.mutateAsync([...selected]).catch(() => null);
                if (r) setWarnings(r.warnings.map((w) => w.text));
              }}
            >
              {selected.size} zuordnen
            </button>
          </div>
        </>
      )}
    </Dialog>
  );
}
