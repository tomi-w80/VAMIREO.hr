import { describe, expect, it } from "vitest";
import appSource from "../../App.tsx?raw";
import { hasSysRights } from "../../components/shell/nav";
import { DOCS } from "./docs";
import { headings, slug } from "./Markdown";
import { HELP_ROUTES, helpFor, helpHref } from "./help";

function ids(source: string): Set<string> {
  return new Set(headings(source.replace(/^# .*\n/, "")).map((h) => h.id));
}

const BOOK_IDS = { user: ids(DOCS.userHandbook), admin: ids(DOCS.adminHandbook) };

/** Alle Routen aus App.tsx, Parameter durch Beispielwerte ersetzt. */
const ROUTES = [...appSource.matchAll(/path="([^"]+)"/g)]
  .map((m) => m[1] as string)
  .filter((p) => p !== "*")
  .map((p) => `/${p.replace(/\/:[a-z]+\?$/i, "").replace(/:[a-z]+/gi, "beispiel")}`);

describe("Hilfe im Kontext (TA-H07)", () => {
  it("verweist nur auf existierende Handbuchabschnitte", () => {
    const missing = HELP_ROUTES.map(([, t]) => t).filter((t) => !BOOK_IDS[t.book].has(slug(t.heading)));
    expect(missing).toEqual([]);
  });

  it("hat für jede Seite der Anwendung einen Verweis", () => {
    expect(ROUTES.length).toBeGreaterThan(30);
    const uncovered = [...ROUTES, "/"].filter((r) => helpFor(r) === null);
    expect(uncovered).toEqual([]);
  });

  it("wählt den genauesten Abschnitt und bildet das Sprungziel", () => {
    expect(helpFor("/faelle/123")?.heading).toBe("4.1 Die Fallakte");
    expect(helpFor("/faelle/")?.heading).toBe("4. Vorsorgefälle");
    expect(helpFor("/beschaeftigte/import")?.heading).toBe("5.1 CSV-Import");
    expect(helpFor("/unbekannt")).toBeNull();
    expect(helpHref({ book: "admin", heading: "2. Benutzer" })).toEqual({
      pathname: "/admin/handbuch/administration",
      hash: "#2-benutzer",
    });
  });
});

describe("Administrationshandbuch nur mit Sys-Rechten (TA-H09)", () => {
  it("erkennt Sys-Rechte an einem Recht des Systembereichs", () => {
    expect(hasSysRights(() => false)).toBe(false);
    expect(hasSysRights((p) => p === "cases.read")).toBe(false);
    expect(hasSysRights((p) => p === "audit.read")).toBe(true);
    expect(hasSysRights((p) => p === "system.users.manage")).toBe(true);
  });
});
