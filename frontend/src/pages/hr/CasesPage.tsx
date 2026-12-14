import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../../api/client";
import { useAction, useUnitOptions } from "../../api/hooks";
import type { BulkResult, CaseListItem } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import {
  CHANNELS,
  LIGHT_SHORT,
  MEASURE_TYPES,
  formatDate,
  todayBerlin,
  unitLabel,
} from "../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, SelectField } from "../../components/ui";
import { Light, useMeasures } from "./common";

export const WORKLISTS: { key: string; label: string }[] = [
  { key: "alle", label: "Alle offenen" },
  { key: "ueberfaellig", label: "Überfällig" },
  { key: "demnaechst", label: "Demnächst fällig" },
  { key: "erstvorsorge", label: "Erstvorsorge" },
  { key: "klaerfaelle", label: "Klärfälle" },
  { key: "offene_rueckmeldung", label: "Rückmeldung offen" },
  { key: "bescheinigung_fehlt", label: "Bescheinigung ausstehend" },
  { key: "konflikte", label: "Regelkonflikte" },
  { key: "nachgehend", label: "Nachgehend" },
  { key: "termin_erforderlich", label: "Termin erforderlich" },
  { key: "beendet", label: "Beendet" },
];

export function CasesPage() {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const worklist = params.get("worklist") ?? "alle";
  const [q, setQ] = useState(params.get("q") ?? "");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [bulkOpen, setBulkOpen] = useState(false);
  const units = useUnitOptions();
  const measures = useMeasures();
  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
    setSelected(new Set());
  };
  const query = new URLSearchParams(params);
  if (q) query.set("q", q);
  else query.delete("q");
  const cases = useQuery({
    queryKey: ["cases", query.toString()],
    queryFn: () => api.get<CaseListItem[]>(`/cases?${query}`),
  });
  const toggle = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };
  const canOffer = can("offer.manage");

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Vorsorgefälle</h1>
          <p className="muted">
            Ein Fall je Person und Anlass. Fristen werden aus Profil, Maßnahme und Historie berechnet.
          </p>
        </div>
      </div>
      <nav className="worklists" aria-label="Arbeitslisten">
        {WORKLISTS.map((w) => (
          <button
            key={w.key}
            type="button"
            className={`btn${worklist === w.key ? " primary" : ""}`}
            aria-pressed={worklist === w.key}
            onClick={() => set("worklist", w.key === "alle" ? "" : w.key)}
          >
            {w.label}
          </button>
        ))}
      </nav>
      <div className="card">
        <div className="filter-bar">
          <Field
            label="Suche"
            type="search"
            placeholder="Name, Personalnummer oder Maßnahme"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <SelectField
            label="Organisationseinheit"
            value={params.get("org_unit_id") ?? ""}
            onChange={(v) => set("org_unit_id", v)}
            options={[
              { value: "", label: "Alle" },
              ...(units.data ?? []).map((u) => ({ value: u.id, label: unitLabel(u) })),
            ]}
          />
          <SelectField
            label="Maßnahme"
            value={params.get("measure_id") ?? ""}
            onChange={(v) => set("measure_id", v)}
            options={[
              { value: "", label: "Alle" },
              ...(measures.data ?? []).map((m) => ({ value: m.id, label: `${m.code} – ${m.title}` })),
            ]}
          />
          <SelectField
            label="Art"
            value={params.get("type") ?? ""}
            onChange={(v) => set("type", v)}
            options={[
              { value: "", label: "Alle" },
              ...Object.entries(MEASURE_TYPES).map(([value, label]) => ({ value, label })),
            ]}
          />
          <SelectField
            label="Ampel"
            value={params.get("light") ?? ""}
            onChange={(v) => set("light", v)}
            options={[
              { value: "", label: "Alle" },
              ...Object.entries(LIGHT_SHORT).map(([value, label]) => ({ value, label })),
            ]}
          />
        </div>
        {canOffer && selected.size > 0 && (
          <div className="row" style={{ marginTop: 12 }}>
            <span>{selected.size} ausgewählt</span>
            <button className="btn" type="button" onClick={() => setBulkOpen(true)}>
              Angebot bzw. Veranlassung dokumentieren
            </button>
          </div>
        )}
        <ErrorAlert error={cases.error} />
        {cases.isLoading ? (
          <Loading />
        ) : (
          <div
            className="table-wrap"
            role="region"
            aria-label="Vorsorgefälle"
            tabIndex={0}
            style={{ marginTop: 12 }}
          >
            <table>
              <thead>
                <tr>
                  {canOffer && (
                    <th>
                      <span className="sr-only">Auswahl</span>
                    </th>
                  )}
                  <th>Person</th>
                  <th>Maßnahme</th>
                  <th>Art</th>
                  <th>Fällig</th>
                  <th>Ampel</th>
                  <th>Letztes Angebot</th>
                  <th>Letzte Teilnahme</th>
                  <th>Hinweise</th>
                </tr>
              </thead>
              <tbody>
                {cases.data?.map((c) => (
                  <tr key={c.id}>
                    {canOffer && (
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`${c.employee_name}, ${c.measure_title} auswählen`}
                          checked={selected.has(c.id)}
                          onChange={() => toggle(c.id)}
                        />
                      </td>
                    )}
                    <td>
                      <Link to={`/faelle/${c.id}`}>{c.employee_name}</Link>
                      <div className="small muted">
                        {c.personnel_number}
                        {c.org_unit_name ? ` · ${c.org_unit_name}` : ""}
                      </div>
                    </td>
                    <td>
                      {c.measure_title}
                      <div className="small muted">{c.measure_code}</div>
                    </td>
                    <td>{MEASURE_TYPES[c.type]}</td>
                    <td>{formatDate(c.due_date)}</td>
                    <td>
                      <Light value={c.light} short />
                    </td>
                    <td>{formatDate(c.last_offer_on)}</td>
                    <td>{formatDate(c.last_participation_on)}</td>
                    <td className="small">
                      {c.clarifications.join(" · ")}
                      {c.open_response && <div>Rückmeldung offen</div>}
                      {c.certificate_missing && <div>Bescheinigung ausstehend</div>}
                    </td>
                  </tr>
                ))}
                {cases.data?.length === 0 && (
                  <tr>
                    <td colSpan={canOffer ? 9 : 8} className="muted">
                      Keine Fälle in dieser Arbeitsliste.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <BulkOfferDialog
        open={bulkOpen}
        ids={[...selected]}
        onClose={(done) => {
          setBulkOpen(false);
          if (done) setSelected(new Set());
        }}
      />
    </>
  );
}

function BulkOfferDialog({
  open,
  ids,
  onClose,
}: {
  open: boolean;
  ids: string[];
  onClose: (done: boolean) => void;
}) {
  const [day, setDay] = useState(todayBerlin());
  const [channel, setChannel] = useState("email");
  const [result, setResult] = useState<BulkResult | null>(null);
  const run = useAction(
    (body: object) => api.post<BulkResult>("/cases/bulk/offers", body),
    [["cases"], ["dashboard"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await run.mutateAsync({ case_ids: ids, offered_on: day, channel }).catch(() => null);
    if (r) setResult(r);
  }
  const close = () => {
    const done = result !== null;
    setResult(null);
    run.reset();
    onClose(done);
  };
  return (
    <Dialog open={open} title="Angebot bzw. Veranlassung dokumentieren" onClose={close}>
      {result ? (
        <>
          <Alert kind={result.errors.length ? "warn" : "ok"}>
            {result.done} Fälle dokumentiert, {result.skipped} übersprungen.
          </Alert>
          {result.errors.length > 0 && (
            <ul>
              {result.errors.map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
          )}
          <button className="btn primary" type="button" onClick={close}>
            Schließen
          </button>
        </>
      ) : (
        <form onSubmit={submit}>
          <p>
            Für {ids.length} Fälle wird dokumentiert, dass das Angebot unterbreitet bzw. die Pflichtvorsorge
            veranlasst wurde. Bei Pflichtvorsorge ersetzt das keine Teilnahme.
          </p>
          <ErrorAlert error={run.error} />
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
          <div className="row end">
            <button className="btn" type="button" onClick={close}>
              Abbrechen
            </button>
            <button className="btn primary" type="submit" disabled={run.isPending}>
              Dokumentieren
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}
