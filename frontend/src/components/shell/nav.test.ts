import { describe, expect, it } from "vitest";
import { isActive, visibleEntries, WORK_NAV } from "./nav";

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
