import { useId } from "react";
import type { ReportDocument } from "../../../api/types";

/** Vorschau eines Berichts bzw. einer Kartei – dieselben Tabellen wie im CSV-, XLSX- und PDF-Export. */
export function DocumentView({ doc, headingLevel = 2 }: { doc: ReportDocument; headingLevel?: 2 | 3 }) {
  const base = useId();
  const H = headingLevel === 2 ? "h2" : "h3";
  const Sub = headingLevel === 2 ? "h3" : "h4";
  return (
    <div className="report-doc">
      <H>{doc.title}</H>
      {doc.lines.length > 0 && (
        <ul className="muted small">
          {doc.lines.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}
      {doc.tables.map((t, i) => (
        <section key={i} aria-labelledby={`${base}-${i}`}>
          <Sub id={`${base}-${i}`}>{t.title}</Sub>
          {t.rows.length === 0 ? (
            <p className="muted">{t.empty_text}</p>
          ) : (
            <div className="table-wrap" role="region" aria-labelledby={`${base}-${i}`} tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    {t.columns.map((c) => (
                      <th key={c} scope="col">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {t.rows.map((r, j) => (
                    <tr key={j}>
                      {r.map((v, k) => (
                        <td key={k} className={typeof v === "number" ? "num" : undefined}>
                          {v ?? ""}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ))}
    </div>
  );
}

export const FORMATS = [
  { key: "pdf", label: "PDF" },
  { key: "xlsx", label: "Excel (XLSX)" },
  { key: "csv", label: "CSV" },
] as const;
