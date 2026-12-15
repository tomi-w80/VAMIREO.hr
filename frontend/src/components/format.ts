// Anzeige immer in Europe/Berlin (Pflichtenheft: fachliche Zeitzone).
const dt = new Intl.DateTimeFormat("de-DE", {
  timeZone: "Europe/Berlin",
  dateStyle: "medium",
  timeStyle: "short",
});
const d = new Intl.DateTimeFormat("de-DE", { timeZone: "Europe/Berlin", dateStyle: "medium" });

export const formatDateTime = (v: string | null | undefined) => (v ? dt.format(new Date(v)) : "–");
export const formatDate = (v: string | null | undefined) =>
  v ? d.format(new Date(v.length === 10 ? `${v}T12:00:00Z` : v)) : "–";

export const SCOPE_LABELS: Record<string, string> = {
  global: "Gesamte Organisation",
  org_unit: "Organisationseinheit (inkl. untergeordneter)",
  assigned: "Nur zugeordnete Fälle",
};
export const UNIT_TYPES: Record<string, string> = {
  gesellschaft: "Gesellschaft",
  standort: "Standort",
  einrichtung: "Einrichtung",
  fachbereich: "Fachbereich",
  abteilung: "Abteilung",
};
export const MEMBER_FUNCTIONS: Record<string, string> = {
  verantwortlich: "Verantwortlich",
  stellvertretung: "Stellvertretung",
  zustaendig: "Zuständig",
  mitarbeiter: "Mitarbeiter/in",
};

export const MAIL_STATUS: Record<string, { label: string; kind: "ok" | "warn" | "err" | "" }> = {
  ausstehend: { label: "Ausstehend", kind: "warn" },
  wird_gesendet: { label: "Wird gesendet", kind: "warn" },
  an_smtp_uebergeben: { label: "An Mailserver übergeben", kind: "ok" },
  fehlgeschlagen: { label: "Fehlgeschlagen", kind: "err" },
  abgebrochen: { label: "Abgebrochen", kind: "" },
};
export const formatBytes = (bytes: number) =>
  bytes >= 1024 * 1024
    ? `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`
    : `${Math.ceil(bytes / 1024)} KB`;
/** Einheitenname mit Einrückung nach Tiefe für Auswahllisten. */
export const unitLabel = (u: { name: string; path: string }) =>
  `${" ".repeat(Math.max(0, u.path.split("/").filter(Boolean).length - 1))}${u.name}`;

// --------------------------------------------------------------------------- Vorsorge

export const MEASURE_TYPES: Record<string, string> = {
  pflicht: "Pflichtvorsorge",
  angebot: "Angebotsvorsorge",
  wunsch: "Wunschvorsorge",
  freiwillig: "Freiwilliges Gesundheitsangebot",
};
type Kind = "ok" | "warn" | "err" | "";
export const LIGHTS: Record<"gruen" | "gelb" | "rot" | "grau", { label: string; kind: Kind }> = {
  gruen: { label: "Grün – Frist in Ordnung", kind: "ok" },
  gelb: { label: "Gelb – demnächst fällig", kind: "warn" },
  rot: { label: "Rot – überfällig", kind: "err" },
  grau: { label: "Grau – Klärung nötig", kind: "" },
};
export const LIGHT_SHORT: Record<string, string> = { gruen: "Grün", gelb: "Gelb", rot: "Rot", grau: "Grau" };
export const CASE_STATUS: Record<string, string> = {
  aktiv: "Aktiv",
  nachgehend: "Nachgehende Vorsorge",
  beendet: "Beendet",
};
export const PHASES: Record<string, string> = {
  erstvorsorge: "Erstvorsorge",
  zweite: "Zweite Vorsorge",
  weitere: "Weitere Vorsorge",
  keine_frist: "Ohne feste Frist",
  beendet: "Beendet",
};
export const CHANNELS: Record<string, string> = {
  email: "E-Mail",
  papier: "Papier",
  persoenlich: "Persönlich",
  sonstig: "Sonstiger Weg",
};
export const RESPONSES: Record<string, string> = {
  offen: "Rückmeldung offen",
  angenommen: "Angenommen",
  abgelehnt: "Abgelehnt bzw. nicht wahrgenommen",
};
export const COMPLETION_SOURCES: Record<string, string> = {
  betriebsarzt_mobil: "Betriebsarzt (mobil)",
  betriebsarzt_desktop: "Betriebsarzt",
  hr_nachweis: "Personalabteilung (Nachweis)",
};
export const EVIDENCE: Record<string, string> = {
  vorsorgebescheinigung: "Vorsorgebescheinigung",
  sonstiger_nachweis: "Sonstiger Nachweis",
};
export const CERTIFICATE: Record<"ausstehend" | "vorhanden" | "geprueft", { label: string; kind: Kind }> = {
  ausstehend: { label: "Bescheinigung ausstehend", kind: "warn" },
  vorhanden: { label: "Bescheinigung vorhanden", kind: "ok" },
  geprueft: { label: "Bescheinigung geprüft", kind: "ok" },
};
export const EMPLOYEE_STATUS: Record<string, string> = {
  geplant: "Geplant",
  aktiv: "Aktiv",
  ausgeschieden: "Ausgeschieden",
};
export const MEASURE_STATUS: Record<
  "entwurf" | "freigegeben" | "deaktiviert",
  { label: string; kind: Kind }
> = {
  entwurf: { label: "Entwurf", kind: "warn" },
  freigegeben: { label: "Freigegeben", kind: "ok" },
  deaktiviert: { label: "Deaktiviert", kind: "" },
};

/** Heutiges Datum in Europe/Berlin als JJJJ-MM-TT (für Datumsfelder). */
export function todayBerlin(): string {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Berlin" }).format(new Date());
}

export const monthLabel = (ym: string) =>
  new Intl.DateTimeFormat("de-DE", { month: "short", year: "numeric", timeZone: "UTC" }).format(
    new Date(`${ym}-15T12:00:00Z`),
  );

// --------------------------------------------------------------------------- Termine und Schreiben

export const LETTER_KINDS: Record<string, string> = {
  angebot: "Angebotsvorsorge",
  pflicht: "Pflichtvorsorge",
  freiwillig: "Freiwilliges Angebot",
  wunsch: "Wunschvorsorge",
  erinnerung: "Erinnerung",
  terminaenderung: "Terminänderung",
  absage: "Terminabsage",
};
export const LETTER_STATUS: Record<string, { label: string; kind: Kind }> = {
  entwurf: { label: "Entwurf", kind: "" },
  freigegeben: { label: "Freigegeben", kind: "warn" },
  versandt: { label: "Versandt", kind: "ok" },
  anders_uebermittelt: { label: "Übergeben", kind: "ok" },
  versandfehler: { label: "Versandklärung", kind: "err" },
  storniert: { label: "Storniert", kind: "" },
};
export const LETTER_CHANNELS: Record<string, string> = { email: "E-Mail mit PDF", papier: "Papier" };
export const APPOINTMENT_STATUS: Record<string, { label: string; kind: Kind }> = {
  geplant: { label: "Geplant", kind: "ok" },
  verschoben: { label: "Geändert", kind: "warn" },
  abgesagt: { label: "Abgesagt", kind: "err" },
};
export const ASSIGNMENT_STATUS: Record<string, string> = {
  geplant: "Geplant",
  verschoben: "Termin geändert",
  abgesagt: "Abgesagt",
  nicht_wahrgenommen: "Nicht wahrgenommen",
  wahrgenommen: "Wahrgenommen",
};
export const formatTime = (v: string | null | undefined) => (v ? `${v.slice(0, 5)} Uhr` : "");

// --------------------------------------------------------------------------- Jahresplanung
export const PLAN_STATUS: Record<string, { label: string; kind: Kind }> = {
  entwurf: { label: "Entwurf", kind: "" },
  in_abstimmung: { label: "In Abstimmung", kind: "warn" },
  abgestimmt: { label: "Abgestimmt", kind: "ok" },
  freigegeben: { label: "Freigegeben", kind: "ok" },
  geaendert: { label: "Geändert", kind: "warn" },
};
export const PLAN_ITEM_KINDS: Record<string, string> = {
  praxistag: "Praxistag",
  zeitfenster: "Zeitfenster",
  ersatztermin: "Ersatztermin",
};
export const PLAN_PARTIES: Record<string, string> = {
  betriebsarzt: "Betriebsarzt",
  arbeitsschutz: "Arbeitsschutz",
  bereichsleitung: "Bereichsleitung",
};
export const PROPOSAL_KINDS: Record<string, string> = {
  neu: "Neuer Eintrag",
  aenderung: "Änderung",
  entfall: "Entfall",
};
export const PROPOSAL_STATUS: Record<string, { label: string; kind: Kind }> = {
  offen: { label: "Offen", kind: "warn" },
  uebernommen: { label: "Übernommen", kind: "ok" },
  abgelehnt: { label: "Nicht übernommen", kind: "" },
};
export const PLAN_GAP_REASONS: Record<string, string> = {
  nicht_geplant: "Kein passender Planeintrag vor der Fälligkeit",
  kapazitaet: "Kapazität der passenden Planeinträge reicht nicht",
  termin_nach_faelligkeit: "Termin liegt nach der Fälligkeit",
  ohne_dienst: "Kein Betriebsarztdienst zugeordnet",
};
export const PLAN_ACTIONS: Record<string, string> = {
  angelegt: "Plan angelegt",
  eintrag_angelegt: "Eintrag angelegt",
  eintrag_geaendert: "Eintrag geändert",
  eintrag_entfallen: "Eintrag entfallen",
  eintrag_aufgeteilt: "Eintrag aufgeteilt",
  eintraege_zusammengefasst: "Einträge zusammengefasst",
  termin_angelegt: "Termin angelegt",
  abstimmung_begonnen: "Abstimmung begonnen",
  abstimmung: "Abstimmung",
  freigegeben: "Freigabe",
  vorschlag_entschieden: "Vorschlag entschieden",
};

export const RETENTION_STATUS: Record<string, { label: string; kind: Kind }> = {
  entwurf: { label: "Entwurf – nicht wirksam", kind: "warn" },
  freigegeben: { label: "Freigegeben", kind: "ok" },
};
export const EXTRACT_KINDS: Record<string, string> = {
  auszug: "Auszug für die beschäftigte Person",
  behoerde: "Export für eine Behörde",
  verzicht: "Verzicht auf den Auszug",
};
export const DELETION_KINDS: Record<string, string> = {
  kartei: "Vorsorgekartei",
  schreiben: "Inhalt von Schreiben",
  versandnachweise: "Schreiben und Versandnachweise",
  bescheinigungen: "Bescheinigungsdateien",
  importprotokolle: "Importprotokolle",
  journal: "Wiederholung nach Rücksicherung",
};
export const DELETION_ITEMS: Record<string, string> = {
  anlaesse: "Anlässe",
  quittierungen: "Quittierungen",
  angebote: "Angebote",
  bescheinigungen: "Bescheinigungen",
  schreiben: "Schreiben",
  emails: "E-Mails",
  anzahl: "Anzahl",
};
