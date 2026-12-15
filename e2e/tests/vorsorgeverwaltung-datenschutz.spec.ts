import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// Phase 5 im Browser (Dateiname: läuft nach den anderen Vorsorge-Tests) (Pflichtenheft §7.1, §9, §10; A10, A12, A28): Auswertungen mit Download, Export des
// freigegebenen Jahresplans, Auszug der Vorsorgekartei, Aufbewahrungsfristen und Löschprüfung. Läuft nach
// vorsorge.spec.ts und vorsorgeplanung.spec.ts (Konto „e2e.personal“, Person „Endzuendbeispiel“, freigegebener
// Jahresplan). Alle Daten sind fiktiv.

const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480")
  .origin;
const OWN_PW = "Eigenes-Passwort-Vorsorge-2026";

test.describe.configure({ mode: "serial" });

function watchProblems(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource"))
      problems.push(m.text());
  });
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.protocol.startsWith("http") && url.origin !== ORIGIN)
      problems.push(`Externe Anfrage: ${r.url()}`);
  });
  return problems;
}

async function axe(page: Page, label: string) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  expect(
    result.violations.map(
      (v) =>
        `${label}: ${v.id} – ${v.nodes.map((n) => `${n.target.join(" ")} (${n.failureSummary ?? ""})`).join(", ")}`,
    ),
  ).toEqual([]);
}

async function login(browser: Browser, user: string) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(user);
  for (let attempt = 0; attempt < 4; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(OWN_PW);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) break;
    await page.waitForTimeout(7_000);
  }
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
  return { ctx, page };
}

async function openNav(page: Page, group: string, item: string) {
  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  const link = nav.getByRole("link", { name: item, exact: true });
  if (!(await link.isVisible()))
    await nav.getByRole("button", { name: group }).click();
  await link.click();
}

test("Auswertungen, Planexport, Auszug und Löschprüfung (A10, A12, A28)", async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const hr = await login(browser, "e2e.personal");
  const problems = watchProblems(hr.page);
  const page = hr.page;

  // --- Auswertungen mit Vorschau und Download (A10)
  await openNav(page, "Auswertung und Datenschutz", "Auswertungen");
  await expect(
    page.getByRole("heading", { name: "Auswertungen", level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", {
      name: "Offene und überfällige Pflichtvorsorge",
    }),
  ).toBeVisible();
  await axe(page, "Auswertungen");
  const xlsx = page.waitForEvent("download");
  await page.getByRole("link", { name: "Excel (XLSX) herunterladen" }).click();
  expect((await xlsx).suggestedFilename()).toMatch(/\.xlsx$/);
  await page
    .getByLabel("Bericht", { exact: true })
    .selectOption({ label: "Fristgerechte Angebotsunterbreitung" });
  await expect(page.getByText(/Ohne Personenbezug/).first()).toBeVisible();
  await expect(page.getByText("Endzuendbeispiel")).toHaveCount(0);

  // --- Export des freigegebenen Jahresplans (A28)
  await openNav(page, "Planung", "Jahresplanung");
  await page
    .getByRole("link", { name: /^\d{4}$/ })
    .first()
    .click();
  const exportCard = page.getByRole("region", { name: "Export" });
  await expect(exportCard).toContainText("Freigegebener Stand 1");
  const pdf = page.waitForEvent("download");
  await exportCard
    .getByRole("group", { name: "Freigegebener Stand 1" })
    .getByRole("link", { name: "PDF" })
    .click();
  expect((await pdf).suggestedFilename()).toMatch(/\.pdf$/);

  // --- Auszug der Vorsorgekartei an der Person (A12)
  await page.goto("/app/beschaeftigte");
  await page
    .getByRole("link", { name: /Endzuendbeispiel/ })
    .first()
    .click();
  const extracts = page.getByRole("region", {
    name: "Auszug der Vorsorgekartei",
  });
  await expect(extracts).toContainText("Noch kein Auszug erstellt");
  const extract = page.waitForEvent("download");
  await extracts
    .getByRole("button", { name: "Auszug erstellen (PDF)" })
    .click();
  expect((await extract).suggestedFilename()).toMatch(
    /^Auszug-Vorsorgekartei-.*\.pdf$/,
  );
  await expect(extracts).toContainText("Auszug für die beschäftigte Person");
  await axe(page, "Beschäftigte Person mit Auszug");

  // --- Aufbewahrung: Fristen als Entwurf, Freigabe nur durch den Datenschutz
  await openNav(
    page,
    "Auswertung und Datenschutz",
    "Aufbewahrung und Löschung",
  );
  await expect(
    page.getByRole("heading", { name: "Aufbewahrung und Löschung", level: 1 }),
  ).toBeVisible();
  await expect(page.getByText(/Nicht freigegebene Fristen/)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Freigeben/ })).toHaveCount(0);
  await page
    .getByRole("button", { name: "Ändern: Protokolle des CSV-Imports" })
    .click();
  const dlg = page.getByRole("dialog");
  await dlg.getByLabel("Frist in Monaten").fill("6");
  await dlg.getByRole("button", { name: "Speichern" }).click();
  await expect(dlg).toBeHidden();
  await expect(page.getByText("6 Monate ab Import")).toBeVisible();
  await axe(page, "Aufbewahrung");

  // --- Löschprüfung und Prüfeinsicht-Protokoll
  await openNav(page, "Auswertung und Datenschutz", "Löschprüfung");
  await expect(
    page.getByRole("heading", { name: "Löschprüfung", level: 1 }),
  ).toBeVisible();
  await page
    .getByLabel("Nur Personen mit abgelaufener Aufbewahrungsfrist")
    .uncheck();
  await axe(page, "Löschprüfung");
  await openNav(page, "Auswertung und Datenschutz", "Prüfeinsicht");
  await expect(
    page.getByRole("heading", { name: "Protokoll der Prüfeinsichten" }),
  ).toBeVisible();
  await expect(page.getByLabel("Personalnummer")).toHaveCount(0);

  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/app/auswertungen");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(
    page.getByRole("heading", { name: "Auswertungen", level: 1 }),
  ).toBeVisible();
  await expect(page.getByRole("table").first()).toBeVisible();
  await axe(page, "Auswertungen (dunkel)");

  expect(problems).toEqual([]);
  await hr.ctx.close();
});
