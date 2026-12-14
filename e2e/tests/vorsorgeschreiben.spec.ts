import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Phase 2 im Browser (Pflichtenheft §8, Abnahmetests A07, A08, A11): Personalabteilung gibt eine
// Textvorlage frei, legt einen Termin an, erzeugt aus der Vorschlagsliste ein Schreiben, gibt es frei
// und erfasst die Papierübergabe. Läuft nach vorsorge.spec.ts (Konto „e2e.personal“ existiert dort).
// Alle Personen und Adressen sind fiktiv.

const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480")
  .origin;
const API = "/api/internal/v1";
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

async function login(page: Page) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill("e2e.personal");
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
}

type Created = { id: string };
type Template = { id: string; kind: string };
type TemplateDetail = {
  versions: { id: string; status: string; version: number }[];
};

test("Schreiben: Vorlage, Termin, Vorschlagsliste, Freigabe, Papierübergabe (A07, A08, A11)", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await login(page);

  // --- Vorbereitung über die API: Absender, Pflichtvorsorge-Maßnahme, Person ohne E-Mail
  await call(page, "PUT", "/lettertemplates/settings", {
    sender_name: "Personalabteilung Beispiel",
    sender_contact: "personal@example.org",
    response_contact: "Personalabteilung, 00000 000001",
    response_days: 14,
  });
  const provider = await call<Created>(page, "POST", "/catalog/providers", {
    name: "Arbeitsmedizin Schreibtest",
    phone: "00000 000000",
    booking_instructions: "Bitte rufen Sie die Praxis an (Beispiel).",
  });
  const measure = await call<Created>(page, "POST", "/catalog/measures", {
    code: "E2E-P2",
    title: "Beispielvorsorge Atemschutz",
    hazard: "Atemschutz (fiktives Beispiel)",
    type: "pflicht",
    provider_id: provider.id,
  });
  await call(page, "POST", `/catalog/measures/${measure.id}/status`, {
    status: "freigegeben",
  });
  const profile = await call<Created>(page, "POST", "/catalog/profiles", {
    name: "Beispiellabor Atemschutz",
  });
  await call(page, "PUT", `/catalog/profiles/${profile.id}/measures`, {
    measure_id: measure.id,
  });
  await call(page, "POST", `/catalog/profiles/${profile.id}/release`, {
    released: true,
  });
  const start = new Date(Date.now() + 30 * 86_400_000)
    .toISOString()
    .slice(0, 10);
  const person = await call<Created>(page, "POST", "/employees", {
    personnel_number: "E2E-4712",
    salutation: "Herr",
    first_name: "Max",
    last_name: "Briefbeispiel",
    street: "Musterweg 1",
    postal_code: "00000",
    city: "Beispielstadt",
    employment_start: start,
  });
  await call(page, "POST", `/employees/${person.id}/profiles`, {
    profile_id: profile.id,
    valid_from: start,
    is_primary: true,
  });

  // --- Textvorlagen: Liste, Detail, Freigabe der Pflichtvorsorge-Vorlage in der Oberfläche
  await page.goto("/app/textvorlagen");
  await expect(
    page.getByRole("heading", { name: "Textvorlagen", level: 1 }),
  ).toBeVisible();
  await axe(page, "Textvorlagen");
  const templates = await call<Template[]>(page, "GET", "/lettertemplates");
  const pflicht = templates.find((t) => t.kind === "pflicht")!;
  await page.goto(`/app/textvorlagen/${pflicht.id}`);
  await expect(page.getByLabel("E-Mail-Betreff")).toBeVisible();
  await axe(page, "Textvorlage – Entwurf");
  const detail = await call<TemplateDetail>(
    page,
    "GET",
    `/lettertemplates/${pflicht.id}`,
  );
  const draft = detail.versions.find((v) => v.status === "entwurf")!;
  await call(
    page,
    "POST",
    `/lettertemplates/${pflicht.id}/versions/${draft.id}/release`,
    { version: draft.version, checklist: {} },
  );
  await page.reload();
  await expect(page.getByText("Fassung 1").first()).toBeVisible();

  await page.goto("/app/briefpapier");
  await expect(
    page.getByRole("heading", { name: "Briefpapier", level: 1 }),
  ).toBeVisible();
  await axe(page, "Briefpapier");

  // --- Termin in der Oberfläche anlegen
  await page.goto("/app/termine");
  await axe(page, "Termine");
  await page.getByRole("button", { name: "Termin anlegen" }).click();
  const dlg = page.getByRole("dialog", { name: "Termin anlegen" });
  await dlg
    .getByLabel("Betriebsarztdienst")
    .selectOption({ label: "Arbeitsmedizin Schreibtest" });
  const day = new Date(Date.now() + 20 * 86_400_000).toISOString().slice(0, 10);
  await dlg.getByLabel("Datum").fill(day);
  await dlg.getByLabel("Beginn").fill("09:00");
  await dlg.getByLabel("Ende").fill("09:30");
  await dlg
    .getByLabel("Ort", { exact: true })
    .fill("Gebäude A, Raum 1 (Beispiel)");
  await axe(page, "Termin anlegen");
  await dlg.getByRole("button", { name: "Speichern" }).click();
  await expect(page).toHaveURL(/\/app\/termine\/[0-9a-f-]+$/);
  await expect(
    page.getByRole("heading", { name: "Zugeordnete Anlässe" }),
  ).toBeVisible();
  await axe(page, "Termin");

  // --- Vorschlagsliste: Entwurf anlegen (A07), Papierweg, weil keine E-Mail-Adresse hinterlegt ist
  await page.goto("/app/schreiben");
  await expect(
    page.getByRole("heading", { name: "Schreiben", level: 1 }),
  ).toBeVisible();
  const row = page.getByLabel(/Briefbeispiel.*Atemschutz auswählen/);
  await expect(row).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Vorschlagsliste" })
      .getByText("Papier (keine E-Mail)"),
  ).toBeVisible();
  await axe(page, "Schreiben – Vorschlagsliste");
  await row.check();
  await page.getByRole("button", { name: "Entwürfe anlegen" }).click();
  const dd = page.getByRole("dialog", { name: "Entwürfe anlegen" });
  await axe(page, "Entwürfe anlegen");
  await dd.getByRole("button", { name: "Entwürfe anlegen" }).click();
  await dd.getByRole("button", { name: "Zu den Entwürfen" }).click();
  await expect(page).toHaveURL(/liste=entwurf/);
  const draftRow = page.getByRole("row", { name: /Briefbeispiel/ });
  await expect(draftRow).toBeVisible();
  await axe(page, "Schreiben – Entwürfe");
  await draftRow.getByRole("link").click();

  // --- Detail: Freigabe und Papierübergabe (A08, A11)
  await expect(page.getByRole("heading", { name: "Aktionen" })).toBeVisible();
  await axe(page, "Schreiben – Entwurf");
  await page.getByRole("button", { name: "Freigeben" }).click();
  await expect(
    page.getByRole("button", { name: "Übergabe erfassen" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Übergabe erfassen" }).click();
  const hd = page.getByRole("dialog", { name: "Übergabe erfassen" });
  await axe(page, "Übergabe erfassen");
  await hd.getByRole("button", { name: "Übergabe speichern" }).click();
  await expect(hd).toHaveCount(0);
  await expect(page.getByText("Übergeben").first()).toBeVisible();
  const letterUrl = page.url();
  // Das eingefrorene PDF ist abrufbar (A08)
  const pdfStatus = await page.evaluate(
    async (p) => (await fetch(p)).headers.get("content-type"),
    `${API}/letters/${letterUrl.split("/").pop()}/pdf`,
  );
  expect(pdfStatus).toContain("application/pdf");

  // --- Dunkler Modus (TA-G08)
  await page.emulateMedia({ colorScheme: "dark" });
  for (const [url, label] of [
    [letterUrl, "Schreiben (dunkel)"],
    ["/app/schreiben", "Schreiben – Liste (dunkel)"],
    ["/app/termine", "Termine (dunkel)"],
    ["/app/textvorlagen", "Textvorlagen (dunkel)"],
  ] as const) {
    await page.goto(url);
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await axe(page, label);
  }

  expect(problems).toEqual([]);
});
