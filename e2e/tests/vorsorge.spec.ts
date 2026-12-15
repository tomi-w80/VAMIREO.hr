import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// Fachlicher Ablauf Phase 1 (Pflichtenheft §3–§7.2, Abnahmetests A04, A16, A18, A22, A27) im Browser:
// Personalabteilung legt eine Person an, ordnet ein Tätigkeitsprofil zu, dokumentiert die Veranlassung
// und sieht, dass die Pflichtvorsorge dadurch nicht erledigt ist; der Betriebsarzt quittiert die
// Durchführung, die Personalabteilung sieht die Quittierung und den getrennten Bescheinigungsstatus.
// Katalogdaten und Konten werden über die API vorbereitet. Alle Daten sind fiktiv.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8481")
  .origin;
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const API = "/api/internal/v1";
const START_PW = "Start-Passwort-Vorsorge-2026";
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
        `${label}: ${v.id} – ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`,
    ),
  ).toEqual([]);
}

/** API-Aufruf im Browser mit Sitzungs-Cookie und CSRF-Token der angemeldeten Person. */
async function call<T = unknown>(
  page: Page,
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const res = await page.evaluate(
    async ({ method, path, body }) => {
      const me = await (
        await fetch("/api/internal/v1/auth/me", { credentials: "same-origin" })
      ).json();
      const r = await fetch(path, {
        method,
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": me.csrf_token,
        },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      return { status: r.status, json: await r.json().catch(() => null) };
    },
    { method, path: API + path, body },
  );
  expect(
    res.status,
    `${method} ${path}: ${JSON.stringify(res.json)}`,
  ).toBeLessThan(300);
  return res.json as T;
}

async function submitLogin(page: Page, user: string, password: string) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(user);
  // Anmeldebremse von nginx (10/min je IP): bei 429 kurz warten und erneut anmelden
  for (let attempt = 0; attempt < 4; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(password);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) break;
    await page.waitForTimeout(7_000);
  }
}

async function adminLogin(page: Page) {
  if (!existsSync(STATE_FILE))
    throw new Error("phase1.spec.ts muss vorher laufen.");
  const state = JSON.parse(readFileSync(STATE_FILE, "utf8")) as {
    recovery: string[];
  };
  await submitLogin(page, ADMIN, ADMIN_PW);
  await page.getByLabel("Code").fill(state.recovery[6]!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

/** Erstanmeldung mit Startpasswort und Pflicht zum Passwortwechsel. */
async function firstLogin(browser: Browser, user: string) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await submitLogin(page, user, START_PW);
  await expect(
    page.getByRole("heading", { name: "Passwort ändern" }),
  ).toBeVisible();
  await page.getByLabel("Aktuelles Passwort").fill(START_PW);
  await page.getByLabel("Neues Passwort", { exact: true }).fill(OWN_PW);
  await page.getByLabel("Neues Passwort wiederholen").fill(OWN_PW);
  await page.getByRole("button", { name: "Passwort ändern" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
  return { ctx, page };
}

type Role = { id: string; key: string };
type Created = { id: string };

test("Vorsorgeablauf: Person, Profil, Veranlassung, ärztliche Quittierung (A04, A16, A18, A22, A27)", async ({
  page,
  browser,
}) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);

  // --- Vorbereitung durch die Administration: zwei fiktive Konten mit Fachrollen
  await adminLogin(page);
  const roles = await call<Role[]>(page, "GET", "/admin/roles");
  const roleId = (key: string) => roles.find((r) => r.key === key)!.id;
  const hrUser = await call<Created>(page, "POST", "/admin/users", {
    username: "e2e.personal",
    first_name: "Paula",
    last_name: "Personaltest",
    password: START_PW,
  });
  const doctor = await call<Created>(page, "POST", "/admin/users", {
    username: "e2e.arzt",
    first_name: "Armin",
    last_name: "Arzttest",
    password: START_PW,
  });
  for (const [user, role] of [
    [hrUser, "personalabteilung"],
    [doctor, "betriebsarzt"],
  ] as const)
    await call(page, "POST", `/admin/users/${user.id}/roles`, {
      role_id: roleId(role),
      scope_type: "global",
      reason: "E2E-Test mit fiktiven Daten",
    });
  // A16/A22: Administration sieht keine Vorsorgedaten und kann nicht quittieren
  for (const path of ["/cases", "/employees", "/physician/cases"])
    expect(
      await page.evaluate(async (p) => (await fetch(p)).status, API + path),
    ).toBe(403);

  // --- Personalabteilung: Katalog über die API vorbereiten
  const hr = await firstLogin(browser, "e2e.personal");
  const hrProblems = watchProblems(hr.page);
  const provider = await call<Created>(hr.page, "POST", "/catalog/providers", {
    name: "Arbeitsmedizin Beispiel-Praxis",
  });
  await call(hr.page, "POST", `/catalog/providers/${provider.id}/members`, {
    user_id: doctor.id,
  });
  const measure = await call<Created>(hr.page, "POST", "/catalog/measures", {
    code: "E2E-P1",
    title: "Beispielvorsorge Lärm",
    hazard: "Lärm (fiktives Beispiel)",
    type: "pflicht",
    provider_id: provider.id,
  });
  await call(hr.page, "POST", `/catalog/measures/${measure.id}/status`, {
    status: "freigegeben",
  });
  const profile = await call<Created>(hr.page, "POST", "/catalog/profiles", {
    name: "Beispielwerkstatt Lärm",
  });
  await call(hr.page, "PUT", `/catalog/profiles/${profile.id}/measures`, {
    measure_id: measure.id,
  });
  await call(hr.page, "POST", `/catalog/profiles/${profile.id}/release`, {
    released: true,
  });

  // Katalogseiten in der Oberfläche
  await hr.page.goto("/app/katalog/massnahmen");
  await expect(
    hr.page.getByText("Beispielvorsorge Lärm").first(),
  ).toBeVisible();
  await axe(hr.page, "Maßnahmenkatalog");
  await hr.page.goto("/app/katalog/profile");
  await expect(
    hr.page.getByRole("heading", { name: "Beispielwerkstatt Lärm" }),
  ).toBeVisible();
  await axe(hr.page, "Tätigkeitsprofile");

  // --- Person anlegen und Profil zuordnen (Oberfläche)
  await hr.page.goto("/app/beschaeftigte");
  await hr.page.getByRole("button", { name: "Person anlegen" }).click();
  const dlg = hr.page.getByRole("dialog", { name: "Person anlegen" });
  await dlg.getByLabel("Personalnummer").fill("E2E-4711");
  await dlg.getByLabel("Vorname").fill("Erika");
  await dlg.getByLabel("Nachname").fill("Endzuendbeispiel");
  await dlg
    .getByLabel("Dienstliche E-Mail")
    .fill("erika.endzuend@example.invalid");
  const start = new Date(Date.now() + 40 * 86_400_000)
    .toISOString()
    .slice(0, 10);
  await dlg.getByLabel("Beschäftigungsbeginn").fill(start);
  await axe(hr.page, "Person anlegen");
  await dlg.getByRole("button", { name: "Anlegen" }).click();
  await expect(
    hr.page.getByRole("heading", { name: /Endzuendbeispiel/ }),
  ).toBeVisible();
  await hr.page.getByRole("button", { name: "Profil zuordnen" }).click();
  const pd = hr.page.getByRole("dialog", { name: "Tätigkeitsprofil zuordnen" });
  await pd
    .getByLabel("Tätigkeitsprofil")
    .selectOption({ label: "Beispielwerkstatt Lärm" });
  await pd.getByLabel("Beginn der Tätigkeit").fill(start);
  await pd.getByRole("button", { name: "Zuordnen" }).click();
  await expect(
    hr.page.getByRole("link", { name: /Beispielvorsorge Lärm/ }).first(),
  ).toBeVisible();
  await axe(hr.page, "Personenakte");

  // --- Fall: Veranlassung dokumentieren; Pflichtvorsorge bleibt offen (A04)
  await hr.page.goto("/app/faelle");
  await expect(
    hr.page.getByRole("heading", { name: "Vorsorgefälle", level: 1 }),
  ).toBeVisible();
  await axe(hr.page, "Vorsorgefälle");
  await hr.page
    .getByRole("link", { name: /Endzuendbeispiel/ })
    .first()
    .click();
  await expect(hr.page.getByRole("heading", { name: "Frist" })).toBeVisible();
  await hr.page
    .getByRole("button", { name: "Veranlassung dokumentieren" })
    .click();
  await expect(
    hr.page.getByRole("heading", { name: "Veranlassungen" }),
  ).toBeVisible();
  const caseUrl = hr.page.url();
  const durchfuehrung = hr.page.getByRole("region", {
    name: "Durchführung (Vorsorgekartei)",
  });
  await expect(durchfuehrung).toBeVisible();
  await expect(
    durchfuehrung.getByText("Keine Durchführung quittiert."),
  ).toBeVisible();
  await axe(hr.page, "Vorsorgefall");

  // --- Betriebsarzt quittiert die Durchführung (A18, A27)
  const dr = await firstLogin(browser, "e2e.arzt");
  const drProblems = watchProblems(dr.page);
  await dr.page.goto("/app/betriebsarzt");
  await axe(dr.page, "Betriebsarzt – Fallliste");
  await dr.page.getByRole("link", { name: /Endzuendbeispiel/ }).click();
  await expect(
    dr.page.getByRole("heading", { name: "Durchführung quittieren" }),
  ).toBeVisible();
  await axe(dr.page, "Betriebsarzt – Quittierung");
  // Keine Felder für Diagnosen, Befunde oder Freitext (A27)
  await expect(dr.page.getByLabel(/Befund|Diagnose|Bemerkung/)).toHaveCount(0);
  await dr.page
    .getByRole("button", { name: "Durchführung bestätigen" })
    .click();
  await expect(
    dr.page.getByText("Die Durchführung ist quittiert."),
  ).toBeVisible();
  // Der Betriebsarzt hat keinen Zugriff auf die HR-Vorsorgekartei
  expect(
    await dr.page.evaluate(
      async (p) => (await fetch(p)).status,
      API + "/cases",
    ),
  ).toBe(403);

  // --- Hilfe im Kontext (TA-H07): „?“ führt zum Abschnitt der aktuellen Seite
  await dr.page.goto("/app/betriebsarzt");
  await dr.page
    .getByRole("link", { name: "Hilfe zu dieser Seite: 7. Betriebsarzt" })
    .click();
  await expect(dr.page).toHaveURL(/\/admin\/handbuch#7-betriebsarzt$/);
  await expect(
    dr.page.getByRole("heading", { name: "7. Betriebsarzt", level: 2 }),
  ).toBeInViewport();
  // Administrationshandbuch nur mit Sys-Rechten (TA-H09): kein Reiter, keine Treffer, kein Direktaufruf
  await expect(
    dr.page.getByRole("link", { name: "Administrationshandbuch" }),
  ).toHaveCount(0);
  await dr.page
    .getByRole("searchbox", { name: "Im Handbuch suchen" })
    .fill("Windows-Anmeldung keytab");
  await expect(dr.page.getByText("Keine Treffer.")).toBeVisible();
  await dr.page.goto("/app/admin/handbuch/administration");
  await expect(
    dr.page.getByRole("heading", { name: "Benutzerhandbuch", level: 1 }),
  ).toBeVisible();
  await axe(dr.page, "Handbuch ohne Sys-Rechte");

  // --- Personalabteilung sieht Quittierung und getrennten Bescheinigungsstatus
  await hr.page.goto(caseUrl);
  await expect(durchfuehrung.getByText(/Betriebsarzt/).first()).toBeVisible();
  await expect(
    durchfuehrung.getByText("Bescheinigung ausstehend"),
  ).toBeVisible();

  // Planung ohne Personenbezug
  await hr.page.goto("/app/planung");
  await expect(
    hr.page.getByRole("heading", { name: "Jahresvorschau", level: 1 }),
  ).toBeVisible();
  await expect(hr.page.getByText("Endzuendbeispiel")).toHaveCount(0);
  await axe(hr.page, "Jahresvorschau");

  // Barrierefreiheit auch im dunklen Modus (TA-G08, TA-T01): Darstellung „wie das Gerät“
  await hr.page.emulateMedia({ colorScheme: "dark" });
  for (const [url, label] of [
    ["/app", "Übersicht (dunkel)"],
    [caseUrl, "Fallakte (dunkel)"],
    ["/app/planung", "Jahresvorschau (dunkel)"],
  ]) {
    await hr.page.goto(url);
    await expect(hr.page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(hr.page.getByRole("heading", { level: 1 })).toBeVisible();
    await axe(hr.page, label);
  }

  expect([...problems, ...hrProblems, ...drProblems]).toEqual([]);
  await hr.ctx.close();
  await dr.ctx.close();
});
