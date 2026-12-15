import { describe, expect, it } from "vitest";
import { isActive, SYS_NAV, visibleEntries, WORK_NAV } from "./nav";

describe("isActive", () => {
  const list = { to: "/faelle", label: "Vorsorgefälle", match: (p: string) => p.startsWith("/faelle/") };
  it("erkennt Liste und Detailseiten", () => {
    expect(isActive(list, "/faelle")).toBe(true);
    expect(isActive(list, "/faelle?worklist=ueberfaellig")).toBe(true);
    expect(isActive(list, "/faelle/abc")).toBe(true);
    expect(isActive(list, "/beschaeftigte")).toBe(false);
  });
});

describe("visibleEntries", () => {
  it("zeigt ohne fachliche Rechte nur die Übersicht", () => {
    const entries = visibleEntries(WORK_NAV, () => false);
    expect(entries.map((e) => e.label)).toEqual(["Übersicht"]);
  });
  it("zeigt Betriebsärztinnen und Betriebsärzten nur ihren Bereich", () => {
    const entries = visibleEntries(
      WORK_NAV,
      (p) => p === "completion.confirm_physician" || p === "catalog.read",
    );
    expect(entries.map((e) => e.label)).toEqual(["Übersicht", "Katalog", "Betriebsarzt"]);
  });
});

describe("Termine und Schreiben", () => {
  it("erscheinen nur mit den passenden Rechten", () => {
    const hr = visibleEntries(WORK_NAV, (p) => ["letter.manage", "appointment.read"].includes(p));
    const group = hr.find((e) => e.label === "Termine und Schreiben");
    expect(group && "items" in group ? group.items.map((i) => i.label) : []).toEqual([
      "Schreiben",
      "Termine",
    ]);
  });
});

describe("SYS_NAV", () => {
  it("folgt der Pflichtgliederung (Technische Anforderungen VAMIREO §5.1)", () => {
    expect(SYS_NAV.map((g) => g.label)).toEqual([
      "Benutzer und Rechte",
      "Organisation",
      "Anbindungen",
      "Vorlagen",
      "System",
      "Info",
    ]);
  });
});
