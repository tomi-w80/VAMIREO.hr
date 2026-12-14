import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ApiError, api } from "../../../api/client";
import type {
  PhysicianAppointment,
  PhysicianCase,
  PhysicianConfirmResult,
  PhysicianLetterView,
} from "../../../api/types";
import { MEASURE_TYPES, formatDate, formatTime, todayBerlin } from "../../../components/format";
import { Alert, ErrorAlert, Field, Loading } from "../../../components/ui";
import { normalizeReference, parseQr } from "./qr";
import { Scanner } from "./Scanner";

type Tab = "scan" | "referenz" | "termine";
const TABS: { key: Tab; label: string }[] = [
  { key: "scan", label: "QR-Code scannen" },
  { key: "referenz", label: "Referenz" },
  { key: "termine", label: "Meine Termine" },
];

/** Mobile Quittierung (§7.2): Scan, autorisierte Suche über die Referenz und eigene Terminliste. */
export function MobilePage() {
  const [params, setParams] = useSearchParams();
  const tab = (params.get("ansicht") as Tab) || "scan";
  return (
    <>
      <div className="page-head">
        <div>
          <p className="muted">
            <Link to="/betriebsarzt">Betriebsarzt</Link> ›
          </p>
          <h1>Mobil quittieren</h1>
          <p className="muted">
            Durchführung bestätigen – ohne Diagnosen, Befunde oder Freitexte. Der Scan allein bestätigt
            nichts.
          </p>
        </div>
      </div>
      <nav className="tabs" aria-label="Art der Suche">
        {TABS.map((t) => (
          <a
            key={t.key}
            href={`?ansicht=${t.key}`}
            className={tab === t.key ? "active" : undefined}
            aria-current={tab === t.key ? "page" : undefined}
            onClick={(e) => {
              e.preventDefault();
              setParams({ ansicht: t.key }, { replace: true });
            }}
          >
            {t.label}
          </a>
        ))}
      </nav>
      {tab === "scan" && <ScanTab />}
      {tab === "referenz" && <ReferenceTab />}
      {tab === "termine" && <AppointmentsTab />}
    </>
  );
}

function ScanTab() {
  const navigate = useNavigate();
  const [message, setMessage] = useState<string | null>(null);
  const [round, setRound] = useState(0);
  function handle(text: string) {
    const r = parseQr(text);
    if (r.kind === "token") {
      navigate(`/q/${r.token}`);
      return;
    }
    setMessage(
      r.kind === "preview"
        ? "Das ist der Code einer Testvorschau. Er kann nichts quittieren."
        : "Das ist kein QR-Code eines VAMIREO-Schreibens.",
    );
  }
  return (
    <section className="card" aria-label="QR-Code scannen">
      {message ? (
        <>
          <Alert kind="warn">{message}</Alert>
          <button
            className="btn primary"
            onClick={() => {
              setMessage(null);
              setRound((n) => n + 1);
            }}
          >
            Erneut scannen
          </button>
        </>
      ) : (
        <Scanner key={round} onResult={handle} />
      )}
    </section>
  );
}

function ReferenceTab() {
  const navigate = useNavigate();
  const [ref, setRef] = useState("");
  function submit(e: FormEvent) {
    e.preventDefault();
    const value = normalizeReference(ref);
    if (value) navigate(`/betriebsarzt/schreiben/${encodeURIComponent(value)}`);
  }
  return (
    <section className="card" aria-label="Suche über die Referenz">
      <form onSubmit={submit}>
        <Field
          label="Referenz des Schreibens"
          value={ref}
          onChange={(e) => setRef(e.target.value)}
          placeholder="z. B. K7QF-2MXA"
          autoCapitalize="characters"
          autoComplete="off"
          hint="Steht unter dem QR-Code. Auch bei abgelaufenem oder gesperrtem Code möglich."
          required
        />
        <button className="btn primary" type="submit">
          Schreiben suchen
        </button>
      </form>
    </section>
  );
}

function AppointmentsTab() {
  const [day, setDay] = useState(todayBerlin());
  const q = useQuery({
    queryKey: ["physician-appointments", day],
    queryFn: () => api.get<PhysicianAppointment[]>(`/physician/appointments?day=${day}`),
  });
  return (
    <section className="card" aria-label="Meine Termine">
      <Field label="Tag" type="date" value={day} onChange={(e) => setDay(e.target.value || todayBerlin())} />
      <ErrorAlert error={q.error} />
      {q.isLoading && <Loading />}
      {q.data?.length === 0 && <p className="muted">An diesem Tag gibt es keine Termine Ihrer Dienste.</p>}
      {q.data?.map((a) => (
        <div key={a.id} className="mobile-appt">
          <h2>
            {formatTime(a.start_time) || "ohne Uhrzeit"}
            {a.end_time ? ` – ${formatTime(a.end_time)}` : ""} · {a.place}
          </h2>
          <p className="small muted">{a.provider_name}</p>
          {a.people.length === 0 && <p className="muted">Keine Personen eingeplant.</p>}
          <ul className="mobile-list">
            {a.people.map((p) => (
              <li key={p.personnel_number}>
                {p.letter_reference ? (
                  <Link to={`/betriebsarzt/schreiben/${encodeURIComponent(p.letter_reference)}`}>
                    {p.employee_name}
                  </Link>
                ) : (
                  <strong>{p.employee_name}</strong>
                )}
                <span className="small muted">
                  {" "}
                  · Personalnummer {p.personnel_number} · {p.cases.map((c) => c.measure_title).join(", ")}
                </span>
                {!p.letter_reference &&
                  p.cases.map((c) => (
                    <div key={c.id} className="small">
                      <Link to={`/betriebsarzt/${c.id}`}>{c.measure_title} quittieren</Link>
                    </div>
                  ))}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}

// --- Schreiben aufgerufen per QR-Code oder Referenz -----------------------------------------------------------

function notFoundText(err: unknown): string | null {
  if (err instanceof ApiError && (err.status === 404 || err.status === 403))
    return "Kein Schreiben gefunden, für das Sie zuständig sind. Bitte prüfen Sie den Code bzw. die Referenz.";
  return null;
}

/** Aufruf über den QR-Code (Link /app/q/…): nur nach Anmeldung; Server prüft Zuständigkeit und Gültigkeit. */
export function QrLetterPage() {
  const { token = "" } = useParams();
  const q = useQuery({
    queryKey: ["physician-qr", token],
    queryFn: () => api.get<PhysicianLetterView>(`/physician/qr/${encodeURIComponent(token)}`),
    retry: false,
  });
  return <LetterShell query={q} confirmPath={`/physician/qr/${encodeURIComponent(token)}/confirm`} viaQr />;
}

export function ReferenceLetterPage() {
  const { reference = "" } = useParams();
  const q = useQuery({
    queryKey: ["physician-ref", reference],
    queryFn: () => api.get<PhysicianLetterView>(`/physician/letters/${encodeURIComponent(reference)}`),
    retry: false,
  });
  return (
    <LetterShell
      query={q}
      confirmPath={`/physician/letters/${encodeURIComponent(reference)}/confirm`}
      viaQr={false}
    />
  );
}

function LetterShell({
  query,
  confirmPath,
  viaQr,
}: {
  query: { data?: PhysicianLetterView; error: unknown; isLoading: boolean };
  confirmPath: string;
  viaQr: boolean;
}) {
  const back = (
    <p className="muted">
      <Link to="/betriebsarzt/mobil">Mobil quittieren</Link> ›
    </p>
  );
  if (query.isLoading) return <Loading />;
  if (!query.data) {
    const err = query.error;
    const gone = err instanceof ApiError && err.status === 410;
    return (
      <>
        <div className="page-head">
          <div>
            {back}
            <h1>{gone ? "QR-Code nicht mehr gültig" : "Schreiben nicht gefunden"}</h1>
          </div>
        </div>
        <section className="card">
          {gone ? (
            <Alert kind="warn">{(err as ApiError).message}</Alert>
          ) : (
            <Alert kind="error">{notFoundText(err) ?? (err as Error)?.message}</Alert>
          )}
          <div className="row">
            <Link className="btn" to="/betriebsarzt/mobil?ansicht=referenz">
              Über die Referenz suchen
            </Link>
            <Link className="btn" to="/betriebsarzt/mobil?ansicht=termine">
              Meine Termine
            </Link>
          </div>
        </section>
      </>
    );
  }
  return (
    <>
      <div className="page-head">
        <div>
          {back}
          <h1>{query.data.employee_name}</h1>
          <p className="muted">
            Personalnummer {query.data.personnel_number} · Referenz {query.data.reference}
          </p>
        </div>
      </div>
      <LetterConfirm view={query.data} confirmPath={confirmPath} viaQr={viaQr} />
    </>
  );
}

interface Choice {
  selected: boolean;
  performed: string;
  mode: "keine_angabe" | "datum";
  next: string;
  key: string;
}

function LetterConfirm({
  view,
  confirmPath,
  viaQr,
}: {
  view: PhysicianLetterView;
  confirmPath: string;
  viaQr: boolean;
}) {
  const qc = useQueryClient();
  const [choices, setChoices] = useState<Record<string, Choice>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [result, setResult] = useState<PhysicianConfirmResult | null>(null);
  const inFlight = useRef(false);
  const choice = (id: string): Choice =>
    choices[id] ?? {
      selected: false,
      performed: todayBerlin(),
      mode: "keine_angabe",
      next: "",
      // Ein Schlüssel je Anlass und Aufruf: Wiederholen nach Verbindungsabbruch erzeugt keinen Doppelabschluss (A20)
      key: crypto.randomUUID(),
    };
  const set = (id: string, patch: Partial<Choice>) =>
    setChoices((all) => ({ ...all, [id]: { ...choice(id), ...patch } }));

  const current = result?.view ?? view;
  const open = current.cases.filter((c) => !isDone(c, current.reference));
  const selected = open.filter((c) => choice(c.id).selected);
  const blocked = viaQr && current.qr_status !== "gueltig";

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (inFlight.current || selected.length === 0) return;
    inFlight.current = true;
    setBusy(true);
    setError(null);
    try {
      const items = selected.map((c) => {
        const x = choice(c.id);
        return {
          case_id: c.id,
          performed_on: x.performed,
          next_date_mode: x.mode,
          next_date: x.mode === "datum" ? x.next || null : null,
          idempotency_key: x.key,
        };
      });
      // Erfolgsmeldung nur nach bestätigter Speicherung durch den Server (§7.2 Nr. 7)
      const res = await api.post<PhysicianConfirmResult>(confirmPath, { items });
      setResult(res);
      setChoices({});
      qc.invalidateQueries({ queryKey: ["physician-cases"] });
      qc.invalidateQueries({ queryKey: ["physician-appointments"] });
    } catch (err) {
      setError(err);
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  const networkError = error instanceof ApiError && error.status === 0;
  return (
    <>
      {current.appointment && (
        <p>
          Termin {formatDate(current.appointment.day)} {formatTime(current.appointment.start_time)} ·{" "}
          {current.appointment.place}
        </p>
      )}
      {current.qr_status && current.qr_status !== "gueltig" && (
        <Alert kind="warn">
          Der QR-Code dieses Schreibens ist {current.qr_status === "gesperrt" ? "gesperrt" : "abgelaufen"}.
          {viaQr
            ? " Bitte über die Referenz suchen, um zu quittieren."
            : " Die Quittierung über die Referenz ist weiterhin möglich."}
        </Alert>
      )}
      {result && (
        <Alert kind="ok">
          Gespeichert: {result.created.length} Anlass/Anlässe quittiert
          {result.already.length ? `, ${result.already.length} war(en) bereits quittiert` : ""}. Die
          Personalabteilung sieht den Eintrag sofort.
        </Alert>
      )}
      {networkError ? (
        <Alert kind="error">
          Keine Verbindung – die Quittierung wurde <strong>nicht</strong> bestätigt. Bitte erneut senden; ein
          doppelter Eintrag entsteht dabei nicht.
        </Alert>
      ) : (
        <ErrorAlert error={error} />
      )}
      <form onSubmit={submit} className="card">
        <h2>Anlässe dieses Schreibens</h2>
        <p className="small muted">
          Bitte jeden durchgeführten Anlass einzeln auswählen. Nicht ausgewählte Anlässe bleiben offen.
        </p>
        <ul className="mobile-list">
          {current.cases.map((c) => {
            const x = choice(c.id);
            const done = isDone(c, current.reference);
            return (
              <li key={c.id}>
                {done ? (
                  <p>
                    <strong>{c.measure_title}</strong> ({MEASURE_TYPES[c.type]}) –{" "}
                    <span className="badge ok">quittiert</span>
                  </p>
                ) : (
                  <label className="check">
                    <input
                      type="checkbox"
                      checked={x.selected}
                      disabled={blocked}
                      onChange={(e) => set(c.id, { selected: e.target.checked })}
                    />
                    <span>
                      <strong>{c.measure_title}</strong> ({MEASURE_TYPES[c.type]}) durchgeführt
                    </span>
                  </label>
                )}
                {!done && x.selected && (
                  <div className="mobile-choice">
                    <Field
                      label="Durchgeführt am"
                      type="date"
                      value={x.performed}
                      max={todayBerlin()}
                      onChange={(e) => set(c.id, { performed: e.target.value })}
                      required
                    />
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={x.mode === "datum"}
                        onChange={(e) => set(c.id, { mode: e.target.checked ? "datum" : "keine_angabe" })}
                      />
                      <span>Früheren nächsten Termin festlegen</span>
                    </label>
                    {x.mode === "datum" && (
                      <Field
                        label="Nächster Termin"
                        type="date"
                        value={x.next}
                        min={todayBerlin()}
                        onChange={(e) => set(c.id, { next: e.target.value })}
                        required
                      />
                    )}
                  </div>
                )}
                {done && <CertificateUpload c={c} />}
              </li>
            );
          })}
        </ul>
        {open.length > 0 && (
          <button className="btn primary" type="submit" disabled={busy || blocked || selected.length === 0}>
            {busy
              ? "Wird gespeichert …"
              : networkError
                ? "Erneut senden"
                : `${selected.length || ""} ausgewählte${selected.length === 1 ? "n Anlass" : " Anlässe"} bestätigen`}
          </button>
        )}
      </form>
    </>
  );
}

function isDone(c: PhysicianCase, reference: string): boolean {
  // Zu diesem Schreiben oder heute bereits quittiert: nicht erneut anbieten (der Server verhindert Doppelungen ohnehin)
  return c.completions.some(
    (x) => !x.superseded_at && (x.letter_reference === reference || x.performed_on === todayBerlin()),
  );
}

/** Foto oder PDF der arbeitgeberseitigen Bescheinigung zur eigenen Quittierung (optional). */
function CertificateUpload({ c }: { c: PhysicianCase }) {
  const comp = c.completions.find((x) => !x.superseded_at && x.own);
  const [state, setState] = useState<"idle" | "busy" | "done">(comp?.has_certificate ? "done" : "idle");
  const [error, setError] = useState<unknown>(null);
  if (!comp) return null;
  if (state === "done") return <p className="small muted">Bescheinigung hinterlegt.</p>;
  async function upload(file: File | undefined) {
    if (!file || !comp) return;
    const body = new FormData();
    body.append("file", file);
    setState("busy");
    setError(null);
    try {
      await api.post(`/physician/cases/${c.id}/completions/${comp.id}/certificate`, body);
      setState("done");
    } catch (err) {
      setError(err);
      setState("idle");
    }
  }
  return (
    <div className="mobile-choice">
      <ErrorAlert error={error} />
      <label className="btn small file-btn">
        {state === "busy" ? "Wird hochgeladen …" : "Bescheinigung fotografieren oder hochladen"}
        <input
          type="file"
          accept="image/jpeg,image/png,application/pdf"
          capture="environment"
          disabled={state === "busy"}
          onChange={(e) => upload(e.target.files?.[0])}
        />
      </label>
      <p className="small muted">
        Nur die arbeitgeberseitige Vorsorgebescheinigung – keine Befunde. Angaben zur Aufnahme (z. B. Ort)
        werden entfernt.
      </p>
    </div>
  );
}
