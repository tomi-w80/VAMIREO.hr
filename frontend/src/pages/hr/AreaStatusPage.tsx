import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { CaseStatusItem } from "../../api/types";
import { formatDate } from "../../components/format";
import { ErrorAlert, Loading } from "../../components/ui";
import { Light } from "./common";

/** Bereichsleitung: notwendiger Handlungsstatus bei Pflichtvorsorge – ohne Angebote, Ablehnungen oder Kartei (§4). */
export function AreaStatusPage() {
  const q = useQuery({
    queryKey: ["case-status"],
    queryFn: () => api.get<CaseStatusItem[]>("/cases/status"),
  });
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Status meines Bereichs</h1>
          <p className="muted">
            Offene Pflichtvorsorge in Ihrem Bereich, soweit sie für die Organisation der Arbeit nötig ist.
            Weitere Angaben, Angebote und Rückmeldungen sind der Personalabteilung vorbehalten.
          </p>
        </div>
      </div>
      <div className="card">
        <ErrorAlert error={q.error} />
        {q.isLoading ? (
          <Loading />
        ) : (
          <div className="table-wrap" role="region" aria-label="Handlungsstatus" tabIndex={0}>
            <table>
              <thead>
                <tr>
                  <th>Person</th>
                  <th>Bereich</th>
                  <th>Pflichtvorsorge</th>
                  <th>Fällig</th>
                  <th>Termin</th>
                  <th>Status</th>
                  <th>Handlungsbedarf</th>
                </tr>
              </thead>
              <tbody>
                {q.data?.map((s) => (
                  <tr key={s.id}>
                    <td>{s.employee_name}</td>
                    <td>{s.org_unit_name ?? "–"}</td>
                    <td>{s.measure_title}</td>
                    <td>{formatDate(s.due_date)}</td>
                    <td>{s.appointment_day ? formatDate(s.appointment_day) : "–"}</td>
                    <td>
                      <Light value={s.light} short />
                    </td>
                    <td>{s.action_required ? "Ja – bitte mit der Personalabteilung abstimmen" : "Nein"}</td>
                  </tr>
                ))}
                {q.data?.length === 0 && (
                  <tr>
                    <td colSpan={7} className="muted">
                      Keine offene Pflichtvorsorge in Ihrem Bereich.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
