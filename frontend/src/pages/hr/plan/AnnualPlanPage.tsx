import { useQuery } from "@tanstack/react-query";
import { Fragment, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { API, api } from "../../../api/client";
import { useAction, useUnitOptions } from "../../../api/hooks";
import type {
  PlanAnalysis,
  PlanChangeResult,
  PlanDetail,
  PlanGap,
  PlanItem,
  PlanParty,
  PlanProposal,
} from "../../../api/types";
import {
  APPOINTMENT_STATUS,
  PLAN_ACTIONS,
  PLAN_GAP_REASONS,
  PLAN_ITEM_KINDS,
  PLAN_PARTIES,
  PROPOSAL_KINDS,
  PROPOSAL_STATUS,
  formatDate,
  formatDateTime,
  formatTime,
  monthLabel,
  todayBerlin,
} from "../../../components/format";
import {
  Alert,
  Dialog,
  ErrorAlert,
  Field,
  Loading,
  SelectField,
  TextArea,
  useConfirm,
} from "../../../components/ui";
import { Badge, orNull, useLocationOptions, useMeasures, useProviders } from "../common";
import { PlanStatusBadge } from "./AnnualPlansPage";

type View = "liste" | "monate" | "quartale";
type ItemMode =
  | { type: "new"; prefill?: Partial<ItemForm> }
  | { type: "edit"; item: PlanItem }
  | { type: "replace"; item: PlanItem };
type ItemForm = {
  kind: string;
  provider_id: string;
  day_from: string;
  day_to: string;
  start_time: string;
  end_time: string;
  place: string;
  location_id: string;
  org_unit_id: string;
  measure_id: string;
  capacity: string;
  note: string;
};

const period = (i: { day_from: string; day_to: string }) =>
  i.day_from === i.day_to ? formatDate(i.day_from) : `${formatDate(i.day_from)} – ${formatDate(i.day_to)}`;
const times = (i: PlanItem) =>
  [formatTime(i.start_time), i.end_time ? `bis ${formatTime(i.end_time)}` : ""].filter(Boolean).join(" ");
const quarterOf = (day: string) => `Q${Math.floor((Number(day.slice(5, 7)) - 1) / 3) + 1} ${day.slice(0, 4)}`;

/** Jahresplan bearbeiten, abstimmen, freigeben; Auswertung nur als Anzahlen (§7.1, A24–A26). */
export function AnnualPlanPage() {
  const { id = "" } = useParams();
  const plan = useQuery({ queryKey: ["plans", id], queryFn: () => api.get<PlanDetail>(`/plans/${id}`) });
  const analysis = useQuery({
    queryKey: ["plans", id, "analysis"],
    queryFn: () => api.get<PlanAnalysis>(`/plans/${id}/analysis`),
    enabled: !!plan.data?.can.analysis,
  });
  const [itemMode, setItemMode] = useState<ItemMode | null>(null);
  const [drop, setDrop] = useState<PlanItem | null>(null);
  const [split, setSplit] = useState<PlanItem | null>(null);
  const [merge, setMerge] = useState<PlanItem | null>(null);
  const [review, setReview] = useState<{ party: PlanParty; channel: "konto" | "extern" } | null>(null);
  const [proposal, setProposal] = useState<{ prefill?: PlanGap; item?: PlanItem } | null>(null);
  const [decide, setDecide] = useState<PlanProposal | null>(null);
  const [view, setView] = useState<View>("liste");
  const [showDropped, setShowDropped] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const { confirm, element: confirmDialog } = useConfirm();
  const inv = [["plans"], ["appointments"]];
  const startReview = useAction(() => api.post(`/plans/${id}/review/start`, {}), inv);
  const release = useAction(() => api.post(`/plans/${id}/release`, {}), inv);
  const makeAppt = useAction(
    (itemId: string) => api.post<PlanChangeResult>(`/plans/${id}/items/${itemId}/appointment`, {}),
    inv,
  );

  if (plan.isLoading) return <Loading />;
  if (!plan.data) return <ErrorAlert error={plan.error} />;
  const p = plan.data;
  const load = analysis.data?.load ?? {};
  const overlapIds = new Set((analysis.data?.overlaps ?? []).flat());
  const items = p.items.filter((i) => showDropped || i.status === "aktiv");
  const groups = new Map<string, PlanItem[]>();
  for (const i of items) {
    const key =
      view === "monate"
        ? monthLabel(i.day_from.slice(0, 7))
        : view === "quartale"
          ? quarterOf(i.day_from)
          : "";
    groups.set(key, [...(groups.get(key) ?? []), i]);
  }
  const reviewParties: PlanParty[] = [
    ...(p.can.review_physician ? (["betriebsarzt"] as const) : []),
    ...(p.can.review_safety ? (["arbeitsschutz"] as const) : []),
  ];
  const actionError = startReview.error ?? release.error ?? makeAppt.error;

  return (
    <>
      {confirmDialog}
      <div className="page-head">
        <div>
          <p className="small">
            <Link to="/jahresplanung">Jahresplanung</Link>
          </p>
          <h1>
            {p.title} <PlanStatusBadge status={p.status} />
          </h1>
          <p className="muted">
            Stand {p.revision}
            {p.released_revision
              ? ` · zuletzt freigegeben: Stand ${p.released_revision} am ${formatDateTime(p.released_at)} durch ${p.released_by ?? "–"}`
              : " · noch nicht freigegeben"}
          </p>
        </div>
        <div className="row">
          {p.can.manage && p.status === "entwurf" && (
            <button
              className="btn"
              type="button"
              disabled={startReview.isPending}
              onClick={() => startReview.mutate(undefined)}
            >
              Abstimmung beginnen
            </button>
          )}
          {p.can.release && p.status !== "entwurf" && p.released_revision !== p.revision && (
            <button
              className="btn primary"
              type="button"
              disabled={p.release_blockers.length > 0 || release.isPending}
              onClick={async () => {
                if (await confirm(`Stand ${p.revision} des Jahresplans betrieblich freigeben?`))
                  release.mutate(undefined);
              }}
            >
              Freigeben
            </button>
          )}
        </div>
      </div>
      <ErrorAlert error={actionError} />
      {notice && <Alert kind="ok">{notice}</Alert>}
      {(p.can.export || p.can.export_current) && <PlanExport plan={p} />}

      <section className="card" aria-labelledby="h-abstimmung">
        <h2 id="h-abstimmung">Abstimmung</h2>
        {p.review_started_at ? (
          <p className="muted small">
            Zustimmungen gelten ab Stand {p.substantial_revision} (letzte wesentliche Änderung). Die Freigabe
            ist erst nach dokumentierter Zustimmung beider Beteiligten möglich; dringende Einzeltermine können
            jederzeit unter „Termine“ angelegt werden.
          </p>
        ) : (
          <p className="muted small">
            Die Abstimmung mit Betriebsarzt und Arbeitsschutz beginnt, sobald die Personalabteilung den
            Entwurf dafür öffnet.
          </p>
        )}
        <div className="grid-2">
          {p.approvals.map((a) => (
            <div key={a.party} className="card inset">
              <h3>{PLAN_PARTIES[a.party]}</h3>
              {a.review ? (
                <p>
                  <Badge kind={a.review.result === "zugestimmt" ? "ok" : "warn"}>
                    {a.review.result === "zugestimmt" ? "Zugestimmt" : "Rückmeldung"}
                  </Badge>{" "}
                  Stand {a.review.revision}, {formatDate(a.review.reviewed_on)}
                  <br />
                  <span className="small">
                    {a.review.channel === "konto"
                      ? `über eigenes Konto (${a.review.recorded_by ?? "–"})`
                      : `extern: ${a.review.participant}, ${a.review.method} – erfasst von ${a.review.recorded_by ?? "–"}`}
                  </span>
                  {a.review.comment && <span className="small block">„{a.review.comment}“</span>}
                </p>
              ) : (
                <p className="muted">Keine Zustimmung zum aktuellen Stand.</p>
              )}
              {p.review_started_at && (
                <div className="row">
                  {reviewParties.includes(a.party) && (
                    <button
                      className="btn"
                      type="button"
                      onClick={() => setReview({ party: a.party, channel: "konto" })}
                    >
                      Abstimmung erklären
                    </button>
                  )}
                  {p.can.manage && (
                    <button
                      className="btn"
                      type="button"
                      onClick={() => setReview({ party: a.party, channel: "extern" })}
                    >
                      Externe Abstimmung erfassen
                    </button>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
        {p.can.release && p.status !== "entwurf" && p.release_blockers.length > 0 && (
          <Alert kind="info">Freigabe noch nicht möglich: {p.release_blockers.join(" ")}</Alert>
        )}
      </section>

      <section className="card" aria-labelledby="h-eintraege">
        <div className="row space-between">
          <h2 id="h-eintraege">Planeinträge</h2>
          <div className="row">
            {p.can.propose && (
              <button className="btn" type="button" onClick={() => setProposal({})}>
                Vorschlag einreichen
              </button>
            )}
            {p.can.manage && (
              <button className="btn primary" type="button" onClick={() => setItemMode({ type: "new" })}>
                Eintrag anlegen
              </button>
            )}
          </div>
        </div>
        <div className="filter-bar">
          <SelectField
            label="Ansicht"
            value={view}
            onChange={(v) => setView(v as View)}
            options={[
              { value: "liste", label: "Liste" },
              { value: "monate", label: "Nach Monaten" },
              { value: "quartale", label: "Nach Quartalen" },
            ]}
          />
          <label className="check">
            <input type="checkbox" checked={showDropped} onChange={(e) => setShowDropped(e.target.checked)} />
            <span>Entfallene Einträge zeigen</span>
          </label>
        </div>
        <div className="table-wrap" role="region" aria-label="Tabelle der Planeinträge" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Art</th>
                <th>Datum / Zeitraum</th>
                <th>Dienst</th>
                <th>Standort / Bereich</th>
                <th>Maßnahme</th>
                <th className="num">Kapazität</th>
                <th>Termin</th>
                {(p.can.manage || p.can.propose) && <th>Aktionen</th>}
              </tr>
            </thead>
            <tbody>
              {[...groups.entries()].map(([group, rows]) => (
                <Fragment key={group || "alle"}>
                  {group && (
                    <tr className="group-row">
                      <th colSpan={p.can.manage || p.can.propose ? 8 : 7} scope="rowgroup">
                        {group}
                      </th>
                    </tr>
                  )}
                  {rows.map((i) => (
                    <tr key={i.id} className={i.status === "entfallen" ? "muted" : undefined}>
                      <td>
                        {PLAN_ITEM_KINDS[i.kind]}
                        {i.series_id && <div className="small muted">Serie</div>}
                        {i.status === "entfallen" && <Badge kind="">entfallen</Badge>}
                      </td>
                      <td>
                        {period(i)}
                        {times(i) && <div className="small">{times(i)}</div>}
                        {overlapIds.has(i.id) && <Badge kind="warn">Überschneidung</Badge>}
                      </td>
                      <td>{i.provider_name}</td>
                      <td>
                        {i.location_name ?? i.place ?? "–"}
                        {i.org_unit_name && <div className="small muted">{i.org_unit_name}</div>}
                      </td>
                      <td>{i.measure_label ?? "alle"}</td>
                      <td className="num">
                        {i.kind !== "zeitfenster" && load[i.id] !== undefined ? `${load[i.id]} / ` : ""}
                        {i.capacity ?? "–"}
                      </td>
                      <td>
                        {i.appointment_id ? (
                          <Link to={`/termine/${i.appointment_id}`}>
                            {APPOINTMENT_STATUS[i.appointment_status ?? ""]?.label ?? "Termin"}
                          </Link>
                        ) : (
                          "–"
                        )}
                      </td>
                      {!p.can.manage && p.can.propose && (
                        <td>
                          {i.status === "aktiv" && (
                            <button
                              className="btn small"
                              type="button"
                              onClick={() => setProposal({ item: i })}
                            >
                              Vorschlag
                            </button>
                          )}
                        </td>
                      )}
                      {p.can.manage && (
                        <td>
                          {i.status === "aktiv" && (
                            <div className="row">
                              <button
                                className="btn small"
                                type="button"
                                onClick={() => setItemMode({ type: "edit", item: i })}
                              >
                                Ändern
                              </button>
                              <button className="btn small" type="button" onClick={() => setSplit(i)}>
                                Aufteilen
                              </button>
                              <button className="btn small" type="button" onClick={() => setMerge(i)}>
                                Zusammenfassen
                              </button>
                              {i.kind !== "zeitfenster" && (
                                <button
                                  className="btn small"
                                  type="button"
                                  onClick={() => setItemMode({ type: "replace", item: i })}
                                >
                                  Ersatztermin
                                </button>
                              )}
                              {i.kind !== "zeitfenster" &&
                                !i.appointment_id &&
                                p.can.appointments &&
                                p.released_revision !== null && (
                                  <button
                                    className="btn small"
                                    type="button"
                                    disabled={makeAppt.isPending}
                                    onClick={async () => {
                                      await makeAppt.mutateAsync(i.id).catch(() => null);
                                      setNotice("Termin angelegt. Personen ordnen Sie unter „Termine“ zu.");
                                    }}
                                  >
                                    Termin anlegen
                                  </button>
                                )}
                              <button className="btn small danger" type="button" onClick={() => setDrop(i)}>
                                Entfällt
                              </button>
                            </div>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </Fragment>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={8} className="muted">
                    Noch keine Planeinträge.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {p.can.analysis && (
        <AnalysisSection
          analysis={analysis.data}
          error={analysis.error}
          canManage={p.can.manage}
          canPropose={p.can.propose}
          onPlan={(g) =>
            setItemMode({
              type: "new",
              prefill: {
                kind: "zeitfenster",
                provider_id: g.provider_id ?? "",
                location_id: g.location_id ?? "",
                measure_id: g.measure_id,
                day_from: g.suggested_from ?? "",
                day_to: g.suggested_to ?? "",
              },
            })
          }
          onPropose={(g) => setProposal({ prefill: g })}
        />
      )}

      <ProposalsSection plan={p} onDecide={setDecide} />

      <section className="card" aria-labelledby="h-historie">
        <h2 id="h-historie">Änderungshistorie</h2>
        <div className="table-wrap" role="region" aria-label="Tabelle der Änderungshistorie" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Zeitpunkt</th>
                <th className="num">Stand</th>
                <th>Vorgang</th>
                <th>Beschreibung</th>
                <th>Wesentlich</th>
                <th>Grund</th>
                <th>durch</th>
              </tr>
            </thead>
            <tbody>
              {p.changes.map((c) => (
                <tr key={c.id}>
                  <td>{formatDateTime(c.created_at)}</td>
                  <td className="num">{c.revision}</td>
                  <td>{PLAN_ACTIONS[c.action] ?? c.action}</td>
                  <td>{c.summary}</td>
                  <td>{c.substantial ? "ja" : "–"}</td>
                  <td>{c.reason ?? "–"}</td>
                  <td>{c.actor ?? "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {itemMode && (
        <ItemDialog plan={p} mode={itemMode} onClose={() => setItemMode(null)} onNotice={setNotice} />
      )}
      {drop && <DropDialog plan={p} item={drop} onClose={() => setDrop(null)} onNotice={setNotice} />}
      {split && <SplitDialog plan={p} item={split} onClose={() => setSplit(null)} />}
      {merge && <MergeDialog plan={p} item={merge} onClose={() => setMerge(null)} />}
      {review && <ReviewDialog plan={p} {...review} onClose={() => setReview(null)} />}
      {proposal && <ProposalDialog plan={p} {...proposal} onClose={() => setProposal(null)} />}
      {decide && <DecideDialog plan={p} proposal={decide} onClose={() => setDecide(null)} />}
    </>
  );
}

function AnalysisSection({
  analysis,
  error,
  canManage,
  canPropose,
  onPlan,
  onPropose,
}: {
  analysis: PlanAnalysis | undefined;
  error: unknown;
  canManage: boolean;
  canPropose: boolean;
  onPlan: (g: PlanGap) => void;
  onPropose: (g: PlanGap) => void;
}) {
  return (
    <section className="card" aria-labelledby="h-auswertung">
      <h2 id="h-auswertung">Fälligkeit, Planung und Durchführung</h2>
      <p className="muted small">
        Nur Anzahlen, keine Personen. „Rechtzeitig abgedeckt“ heißt: Termin oder passender Planeintrag mit
        freier Kapazität vor der Fälligkeit. Die Fälligkeiten selbst ändern sich durch den Plan nicht.
      </p>
      <ErrorAlert error={error} />
      {!analysis ? (
        <Loading />
      ) : (
        <>
          {analysis.overdue > 0 && (
            <Alert kind="warn">
              {analysis.overdue} Vorsorgefälle sind bereits überfällig. Bitte direkt unter „Termine“ einplanen
              – nicht auf den Jahresplan warten.
            </Alert>
          )}
          <div className="table-wrap" role="region" aria-label="Monatsübersicht" tabIndex={0}>
            <table className="plan-table">
              <thead>
                <tr>
                  <th scope="col">Monat</th>
                  <th scope="col" className="num">
                    Fällig
                  </th>
                  <th scope="col" className="num">
                    Rechtzeitig abgedeckt
                  </th>
                  <th scope="col" className="num">
                    davon terminiert
                  </th>
                  <th scope="col" className="num">
                    Nicht abgedeckt
                  </th>
                  <th scope="col" className="num">
                    Praxistage
                  </th>
                  <th scope="col" className="num">
                    Plankapazität
                  </th>
                  <th scope="col" className="num">
                    Durchgeführt
                  </th>
                </tr>
              </thead>
              <tbody>
                {analysis.months.map((m) => (
                  <tr key={m.month}>
                    <th scope="row">{monthLabel(m.month)}</th>
                    <td className="num">{m.due || ""}</td>
                    <td className="num">{m.covered || ""}</td>
                    <td className="num">{m.scheduled || ""}</td>
                    <td className="num">{m.uncovered ? <strong>{m.uncovered}</strong> : ""}</td>
                    <td className="num">{m.items || ""}</td>
                    <td className="num">
                      {m.capacity || ""}
                      {m.items_without_capacity ? ` (+${m.items_without_capacity} ohne Angabe)` : ""}
                    </td>
                    <td className="num">{m.performed || ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Konflikte und Lücken</h3>
          {analysis.gaps.length === 0 ? (
            <p className="muted">Alle Fälligkeiten des Jahres sind rechtzeitig abgedeckt.</p>
          ) : (
            <ul className="plain-list">
              {analysis.gaps.map((g, idx) => (
                <li key={idx} className="row space-between">
                  <span>
                    <Badge kind={g.reason === "kapazitaet" ? "warn" : "err"}>{g.count}</Badge>{" "}
                    {monthLabel(g.month)} – {g.measure_label}
                    {g.provider_name ? `, ${g.provider_name}` : ""}
                    {g.location_name ? `, ${g.location_name}` : ""}: {PLAN_GAP_REASONS[g.reason]} (früheste
                    Fälligkeit {formatDate(g.earliest_due)})
                  </span>
                  {g.suggested_from && g.provider_id && (
                    <span className="row">
                      {canManage && (
                        <button className="btn small" type="button" onClick={() => onPlan(g)}>
                          Einplanen
                        </button>
                      )}
                      {canPropose && !canManage && (
                        <button className="btn small" type="button" onClick={() => onPropose(g)}>
                          Vorschlagen
                        </button>
                      )}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}

function ProposalsSection({ plan, onDecide }: { plan: PlanDetail; onDecide: (p: PlanProposal) => void }) {
  const items = new Map(plan.items.map((i) => [i.id, i]));
  if (plan.proposals.length === 0 && !plan.can.propose && !plan.can.manage) return null;
  return (
    <section className="card" aria-labelledby="h-vorschlaege">
      <h2 id="h-vorschlaege">Vorschläge</h2>
      {plan.proposals.length === 0 ? (
        <p className="muted">Keine Vorschläge.</p>
      ) : (
        <div className="table-wrap" role="region" aria-label="Tabelle der Vorschläge" tabIndex={0}>
          <table>
            <thead>
              <tr>
                <th>Eingereicht</th>
                <th>Von</th>
                <th>Art</th>
                <th>Betrifft</th>
                <th>Begründung</th>
                <th>Status</th>
                {plan.can.manage && <th>Aktion</th>}
              </tr>
            </thead>
            <tbody>
              {plan.proposals.map((pr) => {
                const target = pr.item_id ? items.get(pr.item_id) : undefined;
                const s = PROPOSAL_STATUS[pr.status] ?? { label: pr.status, kind: "" as const };
                return (
                  <tr key={pr.id}>
                    <td>
                      {formatDateTime(pr.created_at)}
                      <div className="small muted">Stand {pr.revision}</div>
                    </td>
                    <td>
                      {PLAN_PARTIES[pr.party]}
                      <div className="small muted">
                        {pr.author ?? "–"}
                        {pr.org_unit_name ? ` · ${pr.org_unit_name}` : ""}
                      </div>
                    </td>
                    <td>{PROPOSAL_KINDS[pr.kind]}</td>
                    <td>
                      {target ? `${PLAN_ITEM_KINDS[target.kind]} ${period(target)}` : ""}
                      <ProposedSummary proposed={pr.proposed} />
                    </td>
                    <td>{pr.comment}</td>
                    <td>
                      <Badge kind={s.kind}>{s.label}</Badge>
                      {pr.decision_note && <div className="small">{pr.decision_note}</div>}
                    </td>
                    {plan.can.manage && (
                      <td>
                        {pr.status === "offen" && (
                          <button className="btn small" type="button" onClick={() => onDecide(pr)}>
                            Entscheiden
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function ProposedSummary({ proposed }: { proposed: PlanProposal["proposed"] }) {
  const parts: string[] = [];
  if (proposed.kind) parts.push(PLAN_ITEM_KINDS[String(proposed.kind)] ?? String(proposed.kind));
  if (proposed.day_from)
    parts.push(
      proposed.day_to && proposed.day_to !== proposed.day_from
        ? `${formatDate(String(proposed.day_from))} – ${formatDate(String(proposed.day_to))}`
        : formatDate(String(proposed.day_from)),
    );
  if (proposed.capacity) parts.push(`Kapazität ${proposed.capacity}`);
  if (proposed.place) parts.push(String(proposed.place));
  return parts.length ? <div className="small">Vorgeschlagen: {parts.join(", ")}</div> : null;
}

function SubstantialField({
  plan,
  value,
  onChange,
  hint,
}: {
  plan: PlanDetail;
  value: string;
  onChange: (v: string) => void;
  hint: string;
}) {
  if (!plan.review_started_at) return null;
  return (
    <SelectField
      label="Wesentliche Änderung?"
      value={value}
      onChange={onChange}
      hint={`${hint} Wesentliche Änderungen erfordern eine erneute Abstimmung vor der nächsten Freigabe.`}
      options={[
        { value: "", label: "Vorschlag des Systems übernehmen" },
        { value: "true", label: "Ja, wesentlich" },
        { value: "false", label: "Nein, unwesentlich" },
      ]}
    />
  );
}
const substantial = (v: string) => (v === "" ? null : v === "true");

function ItemDialog({
  plan,
  mode,
  onClose,
  onNotice,
}: {
  plan: PlanDetail;
  mode: ItemMode;
  onClose: () => void;
  onNotice: (s: string) => void;
}) {
  const providers = useProviders();
  const locations = useLocationOptions();
  const measures = useMeasures();
  const units = useUnitOptions();
  const base = mode.type === "new" ? undefined : mode.item;
  const [form, setForm] = useState<ItemForm>({
    kind: mode.type === "replace" ? "ersatztermin" : (base?.kind ?? "praxistag"),
    provider_id: base?.provider_id ?? "",
    day_from: mode.type === "edit" ? base!.day_from : "",
    day_to: mode.type === "edit" ? base!.day_to : "",
    start_time: base?.start_time?.slice(0, 5) ?? "",
    end_time: base?.end_time?.slice(0, 5) ?? "",
    place: base?.place ?? "",
    location_id: base?.location_id ?? "",
    org_unit_id: base?.org_unit_id ?? "",
    measure_id: base?.measure_id ?? "",
    capacity: base?.capacity ? String(base.capacity) : "",
    note: base?.note ?? "",
    ...(mode.type === "new" ? mode.prefill : {}),
  });
  const [series, setSeries] = useState({ interval: "", count: "4" });
  const [subst, setSubst] = useState("");
  const [reason, setReason] = useState("");
  const set = (k: keyof ItemForm) => (v: string) => setForm({ ...form, [k]: v });
  const save = useAction(
    (body: object) =>
      mode.type === "edit"
        ? api.put<PlanChangeResult>(`/plans/${plan.id}/items/${mode.item.id}`, body)
        : api.post<PlanChangeResult>(`/plans/${plan.id}/items`, body),
    [["plans"], ["appointments"], ["letters"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      kind: form.kind,
      provider_id: form.provider_id,
      day_from: form.day_from,
      day_to: form.kind === "zeitfenster" ? orNull(form.day_to) : null,
      start_time: orNull(form.start_time),
      end_time: orNull(form.end_time),
      place: orNull(form.place),
      location_id: orNull(form.location_id),
      org_unit_id: orNull(form.org_unit_id),
      measure_id: orNull(form.measure_id),
      capacity: form.capacity ? Number(form.capacity) : null,
      note: orNull(form.note),
      substantial: substantial(subst),
      reason: orNull(reason),
      ...(mode.type === "edit" ? { version: mode.item.version } : {}),
      ...(mode.type === "replace" ? { replaces_item_id: mode.item.id } : {}),
      ...(mode.type === "new" && form.kind === "praxistag" && series.interval
        ? { series: { interval: series.interval, count: Number(series.count) } }
        : {}),
    };
    const r = await save.mutateAsync(body).catch(() => null);
    if (!r) return;
    if (r.notices.length)
      onNotice(
        `Gespeichert. ${r.notices.length} Änderungsmitteilung(en) zu bereits übermittelten Schreiben liegen als Entwurf unter „Schreiben“ bereit.`,
      );
    onClose();
  }
  const title =
    mode.type === "edit"
      ? "Planeintrag ändern"
      : mode.type === "replace"
        ? `Ersatztermin für ${PLAN_ITEM_KINDS[mode.item.kind]} ${period(mode.item)}`
        : "Planeintrag anlegen";
  return (
    <Dialog open title={title} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        {mode.type === "new" && (
          <SelectField
            label="Art"
            value={form.kind}
            onChange={set("kind")}
            options={[
              { value: "praxistag", label: "Praxistag" },
              { value: "zeitfenster", label: "Zeitfenster" },
            ]}
          />
        )}
        {mode.type === "edit" && mode.item.kind !== "ersatztermin" && !mode.item.appointment_id && (
          <SelectField
            label="Art"
            value={form.kind}
            onChange={set("kind")}
            options={[
              { value: "praxistag", label: "Praxistag" },
              { value: "zeitfenster", label: "Zeitfenster" },
            ]}
          />
        )}
        <SelectField
          label="Betriebsarztdienst"
          value={form.provider_id}
          onChange={set("provider_id")}
          required
          options={[
            { value: "", label: "Bitte wählen" },
            ...(providers.data ?? []).filter((x) => x.active).map((x) => ({ value: x.id, label: x.name })),
          ]}
        />
        <div className="grid-2">
          <Field
            label={form.kind === "zeitfenster" ? "Von" : "Datum"}
            type="date"
            min={`${plan.year}-01-01`}
            max={`${plan.year}-12-31`}
            value={form.day_from}
            onChange={(e) => set("day_from")(e.target.value)}
            required
          />
          {form.kind === "zeitfenster" ? (
            <Field
              label="Bis"
              type="date"
              min={form.day_from || `${plan.year}-01-01`}
              max={`${plan.year}-12-31`}
              value={form.day_to}
              onChange={(e) => set("day_to")(e.target.value)}
              required
            />
          ) : (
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
          )}
        </div>
        {mode.type === "new" && form.kind === "praxistag" && (
          <div className="grid-2">
            <SelectField
              label="Serie"
              value={series.interval}
              onChange={(v) => setSeries({ ...series, interval: v })}
              options={[
                { value: "", label: "Einzelner Praxistag" },
                { value: "woechentlich", label: "Wöchentlich" },
                { value: "zweiwoechentlich", label: "Alle zwei Wochen" },
                { value: "monatlich", label: "Monatlich" },
              ]}
            />
            {series.interval && (
              <Field
                label="Anzahl Praxistage"
                type="number"
                min={2}
                max={52}
                value={series.count}
                onChange={(e) => setSeries({ ...series, count: e.target.value })}
              />
            )}
          </div>
        )}
        <Field
          label="Ort (optional)"
          value={form.place}
          maxLength={300}
          hint="Für spätere Termine, z. B. „Praxis, Musterstraße 2, Raum 1“. Ohne Angabe gilt der Standort."
          onChange={(e) => set("place")(e.target.value)}
        />
        <div className="grid-2">
          <SelectField
            label="Standort (optional)"
            value={form.location_id}
            onChange={set("location_id")}
            options={[
              { value: "", label: "alle" },
              ...(locations.data ?? []).map((l) => ({ value: l.id, label: l.name })),
            ]}
          />
          <SelectField
            label="Bereich (optional)"
            value={form.org_unit_id}
            onChange={set("org_unit_id")}
            options={[
              { value: "", label: "alle" },
              ...(units.data ?? []).map((u) => ({ value: u.id, label: u.name })),
            ]}
          />
        </div>
        <div className="grid-2">
          <SelectField
            label="Maßnahme (optional)"
            value={form.measure_id}
            onChange={set("measure_id")}
            options={[
              { value: "", label: "alle" },
              ...(measures.data ?? []).map((m) => ({ value: m.id, label: `${m.code} – ${m.title}` })),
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
        </div>
        <Field
          label="Organisatorischer Hinweis (optional)"
          value={form.note}
          maxLength={300}
          hint="Keine Gesundheitsangaben."
          onChange={(e) => set("note")(e.target.value)}
        />
        <SubstantialField
          plan={plan}
          value={subst}
          onChange={setSubst}
          hint="Vorschlag: neue Einträge sowie Änderungen an Art, Datum, Dienst, Standort, Bereich oder Maßnahme gelten als wesentlich."
        />
        {(plan.review_started_at || mode.type !== "new") && (
          <TextArea
            label="Grund (organisatorisch)"
            value={reason}
            onChange={setReason}
            maxLength={300}
            hint={
              mode.type === "edit" && mode.item.appointment_id
                ? "Pflicht, wenn dem Termin bereits Personen zugeordnet sind. Bereits übermittelte Schreiben erhalten eine Änderungsmitteilung als Entwurf."
                : undefined
            }
          />
        )}
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function DropDialog({
  plan,
  item,
  onClose,
  onNotice,
}: {
  plan: PlanDetail;
  item: PlanItem;
  onClose: () => void;
  onNotice: (s: string) => void;
}) {
  const [reason, setReason] = useState("");
  const [subst, setSubst] = useState("");
  const save = useAction(
    (body: object) => api.post<PlanChangeResult>(`/plans/${plan.id}/items/${item.id}/drop`, body),
    [["plans"], ["appointments"], ["letters"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const r = await save.mutateAsync({ reason, substantial: substantial(subst) }).catch(() => null);
    if (!r) return;
    if (r.notices.length)
      onNotice(`${r.notices.length} Absage(n) liegen als Entwurf unter „Schreiben“ bereit.`);
    onClose();
  }
  return (
    <Dialog open title={`${PLAN_ITEM_KINDS[item.kind]} ${period(item)} entfällt`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        {item.appointment_id && (
          <Alert kind="warn">
            Der zugehörige Termin wird abgesagt. Zu bereits übermittelten Schreiben entstehen Absagen als
            Entwurf; die Fälligkeiten bleiben unverändert.
          </Alert>
        )}
        <TextArea
          label="Grund (organisatorisch)"
          value={reason}
          onChange={setReason}
          maxLength={300}
          required
        />
        <SubstantialField plan={plan} value={subst} onChange={setSubst} hint="Vorschlag: wesentlich." />
        <div className="row end">
          <button className="btn danger" type="submit" disabled={save.isPending}>
            Entfallen lassen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function SplitDialog({ plan, item, onClose }: { plan: PlanDetail; item: PlanItem; onClose: () => void }) {
  const [day, setDay] = useState("");
  const [capacity, setCapacity] = useState("");
  const [subst, setSubst] = useState("");
  const save = useAction(
    (body: object) => api.post(`/plans/${plan.id}/items/${item.id}/split`, body),
    [["plans"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = { day, capacity: capacity ? Number(capacity) : null, substantial: substantial(subst) };
    if (await save.mutateAsync(body).catch(() => null)) onClose();
  }
  const window = item.kind === "zeitfenster";
  return (
    <Dialog open title={`${PLAN_ITEM_KINDS[item.kind]} ${period(item)} aufteilen`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <p className="muted small">
          {window
            ? "Das Zeitfenster endet am Vortag; ab dem gewählten Tag entsteht ein zweites Zeitfenster."
            : "Es entsteht ein weiterer Praxistag am gewählten Datum. Die angegebene Kapazität wird vom bisherigen Eintrag abgezogen."}
        </p>
        <Field
          label={window ? "Neues Zeitfenster ab" : "Datum des weiteren Praxistags"}
          type="date"
          min={`${plan.year}-01-01`}
          max={`${plan.year}-12-31`}
          value={day}
          onChange={(e) => setDay(e.target.value)}
          required
        />
        <Field
          label="Kapazität des neuen Eintrags (optional)"
          type="number"
          min={1}
          max={500}
          value={capacity}
          onChange={(e) => setCapacity(e.target.value)}
        />
        <SubstantialField plan={plan} value={subst} onChange={setSubst} hint="Vorschlag: wesentlich." />
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Aufteilen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function MergeDialog({ plan, item, onClose }: { plan: PlanDetail; item: PlanItem; onClose: () => void }) {
  const candidates = plan.items.filter(
    (i) =>
      i.id !== item.id && i.status === "aktiv" && i.kind === item.kind && i.provider_id === item.provider_id,
  );
  const [selected, setSelected] = useState<string[]>([]);
  const [subst, setSubst] = useState("");
  const save = useAction(
    (body: object) => api.post(`/plans/${plan.id}/items/${item.id}/merge`, body),
    [["plans"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (await save.mutateAsync({ item_ids: selected, substantial: substantial(subst) }).catch(() => null))
      onClose();
  }
  return (
    <Dialog open title={`In ${PLAN_ITEM_KINDS[item.kind]} ${period(item)} zusammenfassen`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        {candidates.length === 0 ? (
          <p className="muted">Keine weiteren Einträge derselben Art und desselben Dienstes.</p>
        ) : (
          <fieldset>
            <legend>Diese Einträge entfallen; Kapazitäten werden addiert</legend>
            {candidates.map((c) => (
              <label key={c.id} className="check">
                <input
                  type="checkbox"
                  checked={selected.includes(c.id)}
                  onChange={(e) =>
                    setSelected(e.target.checked ? [...selected, c.id] : selected.filter((x) => x !== c.id))
                  }
                />
                <span>
                  {period(c)}
                  {c.capacity ? `, Kapazität ${c.capacity}` : ""}
                  {c.appointment_id ? " (mit Termin – nicht möglich)" : ""}
                </span>
              </label>
            ))}
          </fieldset>
        )}
        <SubstantialField plan={plan} value={subst} onChange={setSubst} hint="Vorschlag: wesentlich." />
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending || selected.length === 0}>
            Zusammenfassen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function ReviewDialog({
  plan,
  party,
  channel,
  onClose,
}: {
  plan: PlanDetail;
  party: PlanParty;
  channel: "konto" | "extern";
  onClose: () => void;
}) {
  const [form, setForm] = useState({
    result: "zugestimmt",
    reviewed_on: todayBerlin(),
    participant: "",
    method: "",
    comment: "",
  });
  const set = (k: keyof typeof form) => (v: string) => setForm({ ...form, [k]: v });
  const save = useAction((body: object) => api.post(`/plans/${plan.id}/reviews`, body), [["plans"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      party,
      channel,
      result: form.result,
      reviewed_on: form.reviewed_on,
      participant: channel === "extern" ? form.participant : null,
      method: channel === "extern" ? form.method : null,
      comment: orNull(form.comment),
    };
    if (await save.mutateAsync(body).catch(() => null)) onClose();
  }
  return (
    <Dialog
      open
      title={`${channel === "extern" ? "Externe Abstimmung erfassen" : "Abstimmung erklären"}: ${PLAN_PARTIES[party]}`}
      onClose={onClose}
    >
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <p className="muted small">Bezieht sich auf Stand {plan.revision} des Plans.</p>
        <SelectField
          label="Ergebnis"
          value={form.result}
          onChange={set("result")}
          options={[
            { value: "zugestimmt", label: "Zugestimmt" },
            { value: "rueckmeldung", label: "Organisatorische Rückmeldung (noch keine Zustimmung)" },
          ]}
        />
        <Field
          label="Datum der Abstimmung"
          type="date"
          max={todayBerlin()}
          value={form.reviewed_on}
          onChange={(e) => set("reviewed_on")(e.target.value)}
          required
        />
        {channel === "extern" && (
          <div className="grid-2">
            <Field
              label="Beteiligte Person"
              value={form.participant}
              maxLength={200}
              onChange={(e) => set("participant")(e.target.value)}
              required
            />
            <Field
              label="Art der Abstimmung"
              value={form.method}
              maxLength={100}
              hint="z. B. Besprechung, E-Mail, Telefon"
              onChange={(e) => set("method")(e.target.value)}
              required
            />
          </div>
        )}
        <TextArea
          label={form.result === "rueckmeldung" ? "Rückmeldung" : "Anmerkung (optional)"}
          value={form.comment}
          onChange={set("comment")}
          maxLength={500}
          required={form.result === "rueckmeldung"}
          hint="Nur organisatorische Angaben, keine medizinischen Inhalte."
        />
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function ProposalDialog({
  plan,
  prefill,
  item,
  onClose,
}: {
  plan: PlanDetail;
  prefill?: PlanGap;
  item?: PlanItem;
  onClose: () => void;
}) {
  const providers = useProviders();
  const units = useUnitOptions();
  const parties = [
    ...(plan.can.review_physician ? ["betriebsarzt"] : []),
    ...(plan.can.review_safety ? ["arbeitsschutz"] : []),
    "bereichsleitung",
  ];
  const [form, setForm] = useState({
    party: parties[0] ?? "bereichsleitung",
    kind: item ? "aenderung" : "neu",
    item_id: item?.id ?? "",
    org_unit_id: "",
    provider_id: prefill?.provider_id ?? "",
    day_from: prefill?.suggested_from ?? "",
    day_to: prefill?.suggested_to ?? "",
    capacity: "",
    comment: prefill
      ? `${prefill.count} Fälligkeit(en) ${monthLabel(prefill.month)} ohne rechtzeitige Planung.`
      : "",
  });
  const set = (k: keyof typeof form) => (v: string) => setForm({ ...form, [k]: v });
  const save = useAction((body: object) => api.post(`/plans/${plan.id}/proposals`, body), [["plans"]]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const proposed: Record<string, unknown> = {};
    if (form.kind !== "entfall") {
      if (form.provider_id) proposed.provider_id = form.provider_id;
      if (form.day_from) proposed.day_from = form.day_from;
      if (form.day_to && form.day_to !== form.day_from) {
        proposed.day_to = form.day_to;
        proposed.kind = "zeitfenster";
      }
      if (form.capacity) proposed.capacity = Number(form.capacity);
    }
    const body = {
      party: form.party,
      kind: form.kind,
      item_id: form.kind === "neu" ? null : orNull(form.item_id),
      org_unit_id: orNull(form.org_unit_id),
      proposed,
      comment: form.comment,
    };
    if (await save.mutateAsync(body).catch(() => null)) onClose();
  }
  return (
    <Dialog open title="Vorschlag einreichen" onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <p className="muted small">
          Die Personalabteilung entscheidet über die Übernahme. Bitte nur organisatorische Angaben, keine
          Personen oder medizinischen Inhalte.
        </p>
        <div className="grid-2">
          <SelectField
            label="Als"
            value={form.party}
            onChange={set("party")}
            options={parties.map((x) => ({ value: x, label: PLAN_PARTIES[x] ?? x }))}
          />
          <SelectField
            label="Art"
            value={form.kind}
            onChange={set("kind")}
            options={Object.entries(PROPOSAL_KINDS).map(([value, label]) => ({ value, label }))}
          />
        </div>
        {form.kind !== "neu" && (
          <SelectField
            label="Betroffener Eintrag"
            value={form.item_id}
            onChange={set("item_id")}
            required
            options={[
              { value: "", label: "Bitte wählen" },
              ...plan.items
                .filter((i) => i.status === "aktiv")
                .map((i) => ({
                  value: i.id,
                  label: `${PLAN_ITEM_KINDS[i.kind]} ${period(i)} – ${i.provider_name}`,
                })),
            ]}
          />
        )}
        <SelectField
          label={form.party === "bereichsleitung" ? "Eigener Bereich" : "Bereich (optional)"}
          value={form.org_unit_id}
          onChange={set("org_unit_id")}
          required={form.party === "bereichsleitung"}
          options={[
            { value: "", label: "–" },
            ...(units.data ?? []).map((u) => ({ value: u.id, label: u.name })),
          ]}
        />
        {form.kind !== "entfall" && (
          <>
            <SelectField
              label="Betriebsarztdienst"
              value={form.provider_id}
              onChange={set("provider_id")}
              options={[
                { value: "", label: "–" },
                ...(providers.data ?? [])
                  .filter((x) => x.active)
                  .map((x) => ({ value: x.id, label: x.name })),
              ]}
            />
            <div className="grid-2">
              <Field
                label="Datum / von"
                type="date"
                value={form.day_from}
                onChange={(e) => set("day_from")(e.target.value)}
              />
              <Field
                label="bis (bei Zeitfenster)"
                type="date"
                value={form.day_to}
                onChange={(e) => set("day_to")(e.target.value)}
              />
            </div>
            <Field
              label="Kapazität (optional)"
              type="number"
              min={1}
              max={500}
              value={form.capacity}
              onChange={(e) => set("capacity")(e.target.value)}
            />
          </>
        )}
        <TextArea
          label="Begründung"
          value={form.comment}
          onChange={set("comment")}
          maxLength={500}
          required
        />
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Einreichen
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function DecideDialog({
  plan,
  proposal,
  onClose,
}: {
  plan: PlanDetail;
  proposal: PlanProposal;
  onClose: () => void;
}) {
  const [decision, setDecision] = useState("apply");
  const [note, setNote] = useState("");
  const [subst, setSubst] = useState("");
  const save = useAction(
    (body: object) => api.post(`/plans/${plan.id}/proposals/${proposal.id}/decide`, body),
    [["plans"], ["appointments"], ["letters"]],
  );
  async function submit(e: FormEvent) {
    e.preventDefault();
    const body = {
      accept: decision !== "reject",
      apply: decision === "apply",
      note: orNull(note),
      substantial: substantial(subst),
    };
    if (await save.mutateAsync(body).catch(() => null)) onClose();
  }
  return (
    <Dialog open title={`Vorschlag ${PLAN_PARTIES[proposal.party]} entscheiden`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <p>
          <strong>{PROPOSAL_KINDS[proposal.kind]}:</strong> {proposal.comment}
        </p>
        <ProposedSummary proposed={proposal.proposed} />
        <SelectField
          label="Entscheidung"
          value={decision}
          onChange={setDecision}
          options={[
            { value: "apply", label: "Übernehmen und Plan entsprechend ändern" },
            { value: "mark", label: "Als übernommen markieren (Plan bereits selbst angepasst)" },
            { value: "reject", label: "Nicht übernehmen" },
          ]}
        />
        {decision === "apply" && (
          <SubstantialField
            plan={plan}
            value={subst}
            onChange={setSubst}
            hint="Vorschlag wie bei manuellen Änderungen."
          />
        )}
        <TextArea
          label={decision === "reject" ? "Begründung" : "Anmerkung (optional)"}
          value={note}
          onChange={setNote}
          maxLength={500}
          required={decision === "reject"}
        />
        <div className="row end">
          <button className="btn primary" type="submit" disabled={save.isPending}>
            Speichern
          </button>
        </div>
      </form>
    </Dialog>
  );
}

/** Export des Jahresplans (A28): freigegebener Stand für alle Beteiligten, aktueller Stand für die Planung. */
function PlanExport({ plan }: { plan: PlanDetail }) {
  const href = (fmt: string, stand: string) => `${API}/plans/${plan.id}/export?format=${fmt}&stand=${stand}`;
  const formats = [
    { key: "pdf", label: "PDF" },
    { key: "xlsx", label: "Excel (XLSX)" },
    { key: "csv", label: "CSV" },
  ];
  return (
    <section className="card" aria-labelledby="h-export">
      <h2 id="h-export">Export</h2>
      <p className="muted small">
        Ohne Personenbezug: Planeinträge und Zählwerte je Monat. Jeder Export wird protokolliert.
      </p>
      {plan.can.export &&
        (plan.released_revision ? (
          <div className="row" role="group" aria-label={`Freigegebener Stand ${plan.released_revision}`}>
            <span>Freigegebener Stand {plan.released_revision}:</span>
            {formats.map((f) => (
              <a key={f.key} className="btn small" href={href(f.key, "freigegeben")} download>
                {f.label}
              </a>
            ))}
          </div>
        ) : (
          <p className="muted">Noch kein freigegebener Stand vorhanden.</p>
        ))}
      {plan.can.export_current && plan.released_revision !== plan.revision && (
        <div className="row" role="group" aria-label={`Aktueller Stand ${plan.revision}`}>
          <span>Aktueller Arbeitsstand {plan.revision} (nicht freigegeben):</span>
          {formats.map((f) => (
            <a key={f.key} className="btn small" href={href(f.key, "aktuell")} download>
              {f.label}
            </a>
          ))}
        </div>
      )}
    </section>
  );
}
