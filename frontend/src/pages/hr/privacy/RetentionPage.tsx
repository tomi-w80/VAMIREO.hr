import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { api } from "../../../api/client";
import { useAction } from "../../../api/hooks";
import type { DeletionLogEntry, RetentionOverview, RetentionRule } from "../../../api/types";
import { useAuth } from "../../../auth/AuthContext";
import { DELETION_ITEMS, DELETION_KINDS, RETENTION_STATUS, formatDateTime } from "../../../components/format";
import { Alert, Dialog, ErrorAlert, Field, Loading, TextArea, useConfirm } from "../../../components/ui";
import { Badge } from "../common";

const INVALIDATE = [["retention"], ["deletions"]];

export function monthsLabel(m: number): string {
  if (m === 0) return "sofort";
  if (m % 12 === 0) return m === 12 ? "1 Jahr" : `${m / 12} Jahre`;
  return m === 1 ? "1 Monat" : `${m} Monate`;
}

export function itemsLabel(items: Record<string, number>): string {
  return (
    Object.entries(items)
      .filter(([, v]) => v)
      .map(([k, v]) => `${DELETION_ITEMS[k] ?? k}: ${v}`)
      .join(", ") || "–"
  );
}

/** Lösch- und Aufbewahrungskonzept (§9): Fristen je Kategorie, Freigabe im Vier-Augen-Prinzip. */
export function RetentionPage() {
  const { can } = useAuth();
  const q = useQuery({
    queryKey: ["retention"],
    queryFn: () => api.get<RetentionOverview>("/privacy/retention"),
  });
  const canLog = can("retention.manage") || can("retention.release") || can("privacy.inspect");
  const log = useQuery({
    queryKey: ["deletion-log"],
    queryFn: () => api.get<DeletionLogEntry[]>("/privacy/deletion-log"),
    enabled: canLog,
  });
  const [editing, setEditing] = useState<RetentionRule | null>(null);
  const { confirm, element } = useConfirm();
  const release = useAction(
    (r: RetentionRule) => api.post(`/privacy/retention/${r.category}/release`, { version: r.version }),
    INVALIDATE,
  );
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Aufbewahrung und Löschung</h1>
          <p className="muted">
            Fristen je Datenkategorie. Eine Frist wirkt erst nach Freigabe durch eine zweite Person
            (Datenschutz). Die Vorsorgekartei wird nie automatisch gelöscht, sondern nach Prüfung durch die
            Personalabteilung.
          </p>
        </div>
      </div>
      {element}
      <ErrorAlert error={q.error ?? release.error} />
      {q.isLoading ? (
        <Loading />
      ) : (
        q.data && (
          <>
            <section className="card" aria-labelledby="fristen">
              <h2 id="fristen">Fristen</h2>
              {q.data.rules.some((r) => r.status !== "freigegeben") && (
                <Alert kind="warn">
                  Nicht freigegebene Fristen sind Vorschläge und werden nicht angewendet. Bitte mit dem
                  Datenschutz abstimmen (siehe Offene Entscheidung OE-05).
                </Alert>
              )}
              <div className="table-wrap" role="region" aria-labelledby="fristen" tabIndex={0}>
                <table>
                  <thead>
                    <tr>
                      <th>Kategorie</th>
                      <th>Frist</th>
                      <th>Grundlage</th>
                      <th>Status</th>
                      <th>Zuletzt geändert</th>
                      <th>
                        <span className="sr-only">Aktionen</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {q.data.rules.map((r) => {
                      const s = RETENTION_STATUS[r.status] ?? { label: r.status, kind: "" as const };
                      return (
                        <tr key={r.category}>
                          <td>{r.label}</td>
                          <td>
                            {monthsLabel(r.months)} {r.start}
                          </td>
                          <td className="small">{r.basis || "–"}</td>
                          <td>
                            <Badge kind={s.kind}>{s.label}</Badge>
                            {r.released_at && (
                              <div className="muted small">
                                {formatDateTime(r.released_at)}
                                {r.released_by_name ? `, ${r.released_by_name}` : ""}
                              </div>
                            )}
                          </td>
                          <td className="small">
                            {formatDateTime(r.updated_at)}
                            {r.updated_by_name ? `, ${r.updated_by_name}` : ""}
                          </td>
                          <td>
                            <div className="row">
                              {q.data.can_manage && (
                                <button
                                  className="btn small"
                                  type="button"
                                  aria-label={`Ändern: ${r.label}`}
                                  onClick={() => setEditing(r)}
                                >
                                  Ändern
                                </button>
                              )}
                              {q.data.can_release && r.status === "entwurf" && (
                                <button
                                  className="btn small primary"
                                  type="button"
                                  aria-label={`Freigeben: ${r.label}`}
                                  disabled={release.isPending}
                                  onClick={async () => {
                                    if (
                                      await confirm(
                                        `Frist „${r.label}“ mit ${monthsLabel(r.months)} ${r.start} freigeben? Danach wird sie täglich angewendet.`,
                                      )
                                    )
                                      release.mutate(r);
                                  }}
                                >
                                  Freigeben
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="card" aria-labelledby="weitere">
              <h2 id="weitere">Weitere Speicherorte</h2>
              <dl className="facts">
                {q.data.info.map((i) => (
                  <div key={i.label}>
                    <dt>{i.label}</dt>
                    <dd>
                      {i.value} <span className="muted small">({i.where})</span>
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          </>
        )
      )}
      {canLog && (
        <section className="card" aria-labelledby="loeschprotokoll">
          <h2 id="loeschprotokoll">Löschprotokoll</h2>
          <p className="muted small">
            Ohne Namen: Gelöschte Personen erscheinen nur mit ihrer internen Kennung.
          </p>
          <ErrorAlert error={log.error} />
          <div className="table-wrap" role="region" aria-labelledby="loeschprotokoll" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Zeitpunkt</th>
                  <th>Art</th>
                  <th>Regel</th>
                  <th>Umfang</th>
                  <th>Ausgeführt von</th>
                </tr>
              </thead>
              <tbody>
                {log.data?.map((l) => (
                  <tr key={l.id}>
                    <td>{formatDateTime(l.deleted_at)}</td>
                    <td>{DELETION_KINDS[l.kind] ?? l.kind}</td>
                    <td className="small">{l.rule}</td>
                    <td className="small">{itemsLabel(l.items)}</td>
                    <td>{l.executed_by_name ?? "automatisch"}</td>
                  </tr>
                ))}
                {log.data?.length === 0 && (
                  <tr>
                    <td colSpan={5} className="muted">
                      Noch keine Löschungen.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {editing && <RuleDialog rule={editing} onClose={() => setEditing(null)} />}
    </>
  );
}

function RuleDialog({ rule, onClose }: { rule: RetentionRule; onClose: () => void }) {
  const [months, setMonths] = useState(String(rule.months));
  const [basis, setBasis] = useState(rule.basis);
  const save = useAction((body: object) => api.put(`/privacy/retention/${rule.category}`, body), INVALIDATE);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (
      await save.mutateAsync({ months: Number(months), basis, version: rule.version }).then(
        () => true,
        () => false,
      )
    )
      onClose();
  }
  return (
    <Dialog open title={`Frist ändern: ${rule.label}`} onClose={onClose}>
      <form onSubmit={submit}>
        <ErrorAlert error={save.error} />
        <Field
          label="Frist in Monaten"
          type="number"
          min={rule.min_months}
          max={600}
          value={months}
          hint={`${rule.start}; 12 = 1 Jahr`}
          onChange={(e) => setMonths(e.target.value)}
          required
        />
        <TextArea label="Grundlage und Begründung" value={basis} onChange={setBasis} maxLength={500} />
        <p className="muted small">
          Nach dem Speichern ist die Frist wieder ein Entwurf und muss neu freigegeben werden.
        </p>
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
