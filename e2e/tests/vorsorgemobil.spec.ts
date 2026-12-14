import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Browser, type Page } from "@playwright/test";

// Phase 3 im Browser (Pflichtenheft §7.2, A18, A19, A29): Personalabteilung gibt ein Angebotsschreiben mit
// QR-Code frei; der Betriebsarzt scannt mit der (simulierten) Kamera, sucht über die Referenz, quittiert
// am Smartphone-Format und lädt die Bescheinigung hoch; die Personalabteilung sperrt den QR-Code.
// Läuft nach vorsorge.spec.ts (Konten „e2e.personal“ und „e2e.arzt“). Alle Daten sind fiktiv; die
// Kamera ist eine Simulation (Testbild mit dem Vorschau-Code).

const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480")
  .origin;
const API = "/api/internal/v1";
const OWN_PW = "Eigenes-Passwort-Vorsorge-2026";
// 1 × 1 Pixel PNG (fiktives „Foto“ der Bescheinigung)
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC",
  "base64",
);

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

async function login(browser: Browser, user: string, mobile = false) {
  const ctx = await browser.newContext(
    mobile
      ? {
          viewport: { width: 390, height: 844 },
          isMobile: true,
          hasTouch: true,
        }
      : {},
  );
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
  return page;
}

type Created = { id: string };
type Template = { id: string; kind: string; released_number: number | null };
type TemplateDetail = {
  versions: { id: string; status: string; version: number }[];
};
type Letter = { id: string; reference: string; qr: { status: string } | null };

test("Mobile Quittierung: Scan, Referenz, Bescheinigung, Sperren (A18, A19, A29)", async ({
  browser,
}) => {
  test.setTimeout(150_000);
  const hr = await login(browser, "e2e.personal");
  const problems = watchProblems(hr);

  // --- Vorbereitung über die API: Angebotsvorlage, Praxis mit Arztkonto, Person, Termin heute
  await call(hr, "PUT", "/lettertemplates/settings", {
    sender_name: "Personalabteilung Beispiel",
    sender_contact: "personal@example.org",
    response_contact: "Personalabteilung, 00000 000001",
    response_days: 14,
  });
  const templates = await call<Template[]>(hr, "GET", "/lettertemplates");
  const angebot = templates.find((t) => t.kind === "angebot")!;
  if (angebot.released_number === null) {
    const detail = await call<TemplateDetail>(
      hr,
      "GET",
      `/lettertemplates/${angebot.id}`,
    );
    const draft = detail.versions.find((v) => v.status === "entwurf")!;
    await call(
      hr,
      "POST",
      `/lettertemplates/${angebot.id}/versions/${draft.id}/release`,
      {
        version: draft.version,
        // Fachliche Bestätigung der Inhalte nach AMR 5.1 (im Betrieb durch die Personalabteilung)
        checklist: Object.fromEntries(
          [
            "angebotsgrund",
            "gefaehrdung",
            "nachteilsfreiheit",
            "kostenfreiheit",
            "arbeitszeit",
            "bescheinigung",
            "terminweg",
          ].map((k) => [k, true]),
        ),
      },
    );
  }
  const provider = await call<Created>(hr, "POST", "/catalog/providers", {
    name: "Arbeitsmedizin Mobiltest",
    phone: "00000 000002",
  });
  const accounts = await call<{ user_id: string; user_name: string }[]>(
    hr,
    "GET",
    "/catalog/physician-accounts",
  );
  const doctor = accounts.find((a) => a.user_name.includes("Arzttest"))!;
  await call(hr, "POST", `/catalog/providers/${provider.id}/members`, {
    user_id: doctor.user_id,
  });
  const measure = await call<Created>(hr, "POST", "/catalog/measures", {
    code: "E2E-P3",
    title: "Beispielangebot Bildschirmarbeit",
    hazard: "Bildschirmarbeit (fiktives Beispiel)",
    type: "angebot",
    provider_id: provider.id,
  });
  await call(hr, "POST", `/catalog/measures/${measure.id}/status`, {
    status: "freigegeben",
  });
  const profile = await call<Created>(hr, "POST", "/catalog/profiles", {
    name: "Beispielbüro",
  });
  await call(hr, "PUT", `/catalog/profiles/${profile.id}/measures`, {
    measure_id: measure.id,
  });
  await call(hr, "POST", `/catalog/profiles/${profile.id}/release`, {
    released: true,
  });
  const start = new Date(Date.now() + 30 * 86_400_000)
    .toISOString()
    .slice(0, 10);
  const person = await call<Created>(hr, "POST", "/employees", {
    personnel_number: "E2E-4713",
    salutation: "Frau",
    first_name: "Mia",
    last_name: "Mobilbeispiel",
    street: "Musterweg 3",
    postal_code: "00000",
    city: "Beispielstadt",
    employment_start: start,
  });
  await call(hr, "POST", `/employees/${person.id}/profiles`, {
    profile_id: profile.id,
    valid_from: start,
    is_primary: true,
  });
  const cases = await call<{ id: string }[]>(
    hr,
    "GET",
    `/cases?employee_id=${person.id}`,
  );
  const today = await hr.evaluate(() =>
    new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Berlin" }).format(
      new Date(),
    ),
  );
  const appt = await call<Created>(hr, "POST", "/appointments", {
    provider_id: provider.id,
    day: today,
    start_time: "08:00",
    end_time: "12:00",
    place: "Gebäude B, Raum 4 (Beispiel)",
    capacity: 5,
  });
  const drafts = await call<{ letters: string[] }>(
    hr,
    "POST",
    "/letters/drafts",
    {
      case_ids: cases.map((c) => c.id),
      appointment_id: appt.id,
    },
  );
  const letter = await call<Letter>(
    hr,
    "POST",
    `/letters/${drafts.letters[0]}/release`,
  );
  expect(letter.qr?.status).toBe("gueltig");

  // --- Personalabteilung sieht den QR-Status im Schreiben
  await hr.goto(`/app/schreiben/${letter.id}`);
  await expect(hr.getByText("gültig bis")).toBeVisible();
  await axe(hr, "Schreiben mit QR-Code");

  // --- Betriebsarzt im Smartphone-Format
  const dr = await login(browser, "e2e.arzt", true);
  const drProblems = watchProblems(dr);
  await dr.goto("/app/betriebsarzt");
  await dr.getByRole("link", { name: "QR-Code scannen" }).click();
  await expect(
    dr.getByRole("heading", { name: "Mobil quittieren", level: 1 }),
  ).toBeVisible();
  // Simulierte Kamera zeigt den Vorschau-Code: wird erkannt, quittiert aber nichts (§7.2 Nr. 8)
  await expect(
    dr.getByText(
      "Das ist der Code einer Testvorschau. Er kann nichts quittieren.",
    ),
  ).toBeVisible({
    timeout: 20_000,
  });
  await axe(dr, "Mobil – Scan");

  // Unbekannter oder fremder Code: keine Offenlegung (A19)
  await dr.goto("/app/q/AAAAAAAAAAAAAAAAAAAAAAAAAA");
  await expect(
    dr.getByRole("heading", { name: "Schreiben nicht gefunden" }),
  ).toBeVisible();
  await axe(dr, "Mobil – Code unbekannt");

  // Suche über die Referenz (Kleinschreibung, ohne Bindestrich)
  await dr.goto("/app/betriebsarzt/mobil?ansicht=referenz");
  await dr
    .getByLabel("Referenz des Schreibens")
    .fill(letter.reference.replace("-", "").toLowerCase());
  await dr.getByRole("button", { name: "Schreiben suchen" }).click();
  await expect(
    dr.getByRole("heading", { name: /Mobilbeispiel/, level: 1 }),
  ).toBeVisible();
  await expect(dr.getByText(`Referenz ${letter.reference}`)).toBeVisible();
  await axe(dr, "Mobil – Schreiben");
  // Keine Felder für Diagnosen, Befunde oder Freitext (§7.2 Nr. 4)
  await expect(dr.getByLabel(/Befund|Diagnose|Bemerkung/)).toHaveCount(0);
  // Ohne Auswahl keine Bestätigung
  await expect(dr.getByRole("button", { name: /bestätigen/ })).toBeDisabled();
  await dr.getByLabel(/Beispielangebot Bildschirmarbeit.*durchgeführt/).check();
  await axe(dr, "Mobil – Anlass gewählt");
  await dr
    .getByRole("button", { name: "1 ausgewählten Anlass bestätigen" })
    .click();
  await expect(dr.getByText(/Gespeichert: 1 Anlass/)).toBeVisible();
  await expect(dr.getByText("quittiert", { exact: true })).toBeVisible();

  // Foto der Bescheinigung hochladen (Virenprüfung, Metadaten entfernt)
  await dr
    .getByLabel("Bescheinigung fotografieren oder hochladen")
    .setInputFiles({
      name: "bescheinigung.png",
      mimeType: "image/png",
      buffer: PNG,
    });
  await expect(dr.getByText("Bescheinigung hinterlegt.")).toBeVisible();
  await axe(dr, "Mobil – quittiert");

  // Eigene Terminliste
  await dr.goto("/app/betriebsarzt/mobil?ansicht=termine");
  await expect(dr.getByRole("link", { name: /Mobilbeispiel/ })).toBeVisible();
  await axe(dr, "Mobil – Termine");

  // --- Personalabteilung: Quittierung mit Herkunft und Bescheinigung, QR-Code sperren (A29)
  await hr.goto(`/app/faelle/${cases[0]!.id}`);
  const durchfuehrung = hr.getByRole("region", {
    name: "Durchführung (Vorsorgekartei)",
  });
  await expect(durchfuehrung.getByText(/Betriebsarzt \(mobil\)/)).toBeVisible();
  await expect(
    durchfuehrung.getByText(`Schreiben ${letter.reference}`),
  ).toBeVisible();
  await expect(
    durchfuehrung.getByRole("link", { name: /Bescheinigung ansehen/ }),
  ).toBeVisible();
  await axe(hr, "Fall mit Bescheinigung");

  await hr.goto(`/app/schreiben/${letter.id}`);
  await hr.getByRole("button", { name: "QR-Code sperren" }).click();
  const qd = hr.getByRole("dialog", { name: "QR-Code sperren" });
  await qd
    .getByLabel("Organisatorischer Grund")
    .fill("Schreiben verloren (Test)");
  await axe(hr, "QR-Code sperren");
  await qd.getByRole("button", { name: "Speichern" }).click();
  await expect(qd).toHaveCount(0);
  await expect(hr.getByText("gesperrt", { exact: true })).toBeVisible();

  // Betriebsarzt: Referenzsuche zeigt den Sperrhinweis, Quittierung bleibt über die Referenz möglich
  await dr.goto(`/app/betriebsarzt/schreiben/${letter.reference}`);
  await expect(
    dr.getByText(/QR-Code dieses Schreibens ist gesperrt/),
  ).toBeVisible();

  // --- Dunkler Modus (TA-G08)
  await dr.emulateMedia({ colorScheme: "dark" });
  await dr.reload();
  await expect(dr.locator("html")).toHaveAttribute("data-theme", "dark");
  await axe(dr, "Mobil – Schreiben (dunkel)");

  expect(problems).toEqual([]);
  expect(drProblems).toEqual([]);
});
