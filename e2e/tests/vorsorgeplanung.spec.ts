import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// Phase 4 im Browser (Pflichtenheft §7.1, A24): Personalabteilung legt einen Jahresplan mit einer Serie von
// Praxistagen an, beginnt die Abstimmung und erfasst die externe Abstimmung mit dem Arbeitsschutz; der
// Betriebsarzt stimmt mit dem eigenen Konto zu; die Personalabteilung gibt frei. Läuft nach vorsorge.spec.ts
// (Konten „e2e.personal“ und „e2e.arzt“, Dienst „Arbeitsmedizin Beispiel-Praxis“). Alle Daten sind fiktiv.

const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8481")
  .origin;
const OWN_PW = "Eigenes-Passwort-Vorsorge-2026";
const YEAR = new Date().getFullYear() + 1;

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

const partyCard = (page: Page, name: string) =>
  page.locator(".card.inset", {
    has: page.getByRole("heading", { name, exact: true }),
  });

test("Jahresplanung: Serie, Abstimmung mit beiden Beteiligten, Freigabe (A24)", async ({
  browser,
}) => {
  test.setTimeout(120_000);
  const hr = await login(browser, "e2e.personal");
  const problems = watchProblems(hr.page);
  const page = hr.page;

  // Einstieg über die Navigation
  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  const navLink = nav.getByRole("link", { name: "Jahresplanung" });
  if (!(await navLink.isVisible()))
    await nav.getByRole("button", { name: "Planung" }).click();
  await navLink.click();
  await expect(
    page.getByRole("heading", { name: "Jahresplanung", level: 1 }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Jahresplan anlegen" }).click();
  const create = page.getByRole("dialog");
  await create.getByLabel("Kalenderjahr").fill(String(YEAR));
  await create.getByRole("button", { name: "Anlegen" }).click();
  await expect(
    page.getByRole("heading", { name: `Jahresplanung ${YEAR}` }),
  ).toBeVisible();
  await expect(page.getByText("Entwurf", { exact: true })).toBeVisible();

  // Serie von drei monatlichen Praxistagen
  await page.getByRole("button", { name: "Eintrag anlegen" }).click();
  const item = page.getByRole("dialog");
  await item
    .getByLabel("Betriebsarztdienst")
    .selectOption({ label: "Arbeitsmedizin Beispiel-Praxis" });
  await item.getByLabel("Datum", { exact: true }).fill(`${YEAR}-03-03`);
  await item.getByLabel("Beginn").fill("08:00");
  await item.getByLabel("Ende").fill("12:00");
  await item.getByLabel("Serie").selectOption("monatlich");
  await item.getByLabel("Anzahl Praxistage").fill("3");
  await item
    .getByLabel("Ort (optional)", { exact: true })
    .fill("Beispielpraxis, Raum 1");
  await item.getByLabel("Kapazität (Personen, optional)").fill("12");
  await item.getByRole("button", { name: "Speichern" }).click();
  await expect(item).toBeHidden();
  const rows = page
    .getByRole("region", { name: "Tabelle der Planeinträge" })
    .locator("tbody tr");
  await expect(rows).toHaveCount(3);
  await expect(rows.first()).toContainText(`03.03.${YEAR}`);
  await page.getByLabel("Ansicht").selectOption("quartale");
  await expect(
    page.getByRole("rowheader", { name: `Q1 ${YEAR}` }),
  ).toBeVisible();
  await axe(page, "Jahresplan (Entwurf)");

  // Abstimmung beginnen; externe Abstimmung mit dem Arbeitsschutz dokumentieren
  await page.getByRole("button", { name: "Abstimmung beginnen" }).click();
  await expect(page.getByText("In Abstimmung", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Freigeben" })).toBeDisabled();
  await partyCard(page, "Arbeitsschutz")
    .getByRole("button", { name: "Externe Abstimmung erfassen" })
    .click();
  const ext = page.getByRole("dialog");
  await ext
    .getByLabel("Beteiligte Person")
    .fill("Fachkraft für Arbeitssicherheit (fiktiv)");
  await ext.getByLabel("Art der Abstimmung").fill("Besprechung");
  await ext.getByRole("button", { name: "Speichern" }).click();
  await expect(ext).toBeHidden();
  await expect(partyCard(page, "Arbeitsschutz")).toContainText(
    "extern: Fachkraft für Arbeitssicherheit (fiktiv), Besprechung",
  );
  const planUrl = page.url();

  // Betriebsarzt stimmt mit dem eigenen Konto zu
  const dr = await login(browser, "e2e.arzt");
  const drProblems = watchProblems(dr.page);
  await dr.page.goto(planUrl);
  await expect(dr.page.getByRole("heading", { level: 1 })).toContainText(
    `Jahresplanung ${YEAR}`,
  );
  await expect(
    dr.page.getByRole("button", { name: "Eintrag anlegen" }),
  ).toHaveCount(0);
  await partyCard(dr.page, "Betriebsarzt")
    .getByRole("button", { name: "Abstimmung erklären" })
    .click();
  await dr.page
    .getByRole("dialog")
    .getByRole("button", { name: "Speichern" })
    .click();
  await expect(partyCard(dr.page, "Betriebsarzt")).toContainText(
    "über eigenes Konto",
  );
  await axe(dr.page, "Jahresplan (Betriebsarzt)");

  // Personalabteilung gibt frei; Beteiligte, Stand und Historie sind sichtbar
  await page.reload();
  await expect(page.getByText("Abgestimmt", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Freigeben" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Bestätigen" })
    .click();
  await expect(page.getByText("Freigegeben", { exact: true })).toBeVisible();
  await expect(page.getByText(/zuletzt freigegeben: Stand 1 am/)).toBeVisible();
  const history = page.getByRole("region", {
    name: "Tabelle der Änderungshistorie",
  });
  await expect(history).toContainText("Freigabe");
  await expect(history).toContainText("Abstimmung begonnen");
  await axe(page, "Jahresplan (freigegeben)");

  await page.emulateMedia({ colorScheme: "dark" });
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await axe(page, "Jahresplan (dunkel)");

  expect([...problems, ...drProblems]).toEqual([]);
  await hr.ctx.close();
  await dr.ctx.close();
});
