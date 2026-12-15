/**
 * Hilfe im Kontext (TA-H07): Jede Seite verweist über das „?“ in der Kopfzeile auf ihren Handbuchabschnitt.
 * Verweise nennen die Überschrift wörtlich; `help.test.ts` prüft, dass jede Überschrift im Handbuch existiert
 * und dass jede Route der Anwendung einen Verweis hat.
 */
import { slug } from "./slug";

export type Book = "user" | "admin";

export interface HelpTopic {
  book: Book;
  /** Überschrift im Handbuch, wörtlich (ohne „##“). */
  heading: string;
}

const U = (heading: string): HelpTopic => ({ book: "user", heading });
const A = (heading: string): HelpTopic => ({ book: "admin", heading });

/** Reihenfolge wichtig: der erste passende Eintrag gilt (genauere Pfade zuerst). */
export const HELP_ROUTES: [RegExp, HelpTopic][] = [
  // Systembereich (Administrationshandbuch)
  [/^\/admin\/benutzer(\/|$)/, A("2. Benutzer")],
  [/^\/admin\/rollen$/, A("3. Rollen und Rechte")],
  [/^\/admin\/organisation$/, A("4. Organisation")],
  [/^\/admin\/ldap$/, A("5. Verzeichnisdienst (LDAP/Active Directory)")],
  [/^\/admin\/e-mail$/, A("9. E-Mail-Versand (SMTP)")],
  [/^\/admin\/vorlagen$/, A("10. E-Mail-Vorlagen")],
  [/^\/admin\/einstellungen$/, A("6. Einstellungen")],
  [/^\/admin\/protokoll$/, A("7. Audit-Protokoll")],
  [/^\/admin\/system$/, A("8. Systeminformationen")],
  [/^\/admin\/software-info$/, U("1.3 Software-Info und Handbuch")],
  [/^\/admin\/handbuch(\/|$)/, U("1.3 Software-Info und Handbuch")],
  // Fachbereich (Benutzerhandbuch)
  [/^\/$/, U("3. Übersicht (Personalabteilung)")],
  [/^\/konto$/, U("1.2 Benutzereinstellungen")],
  [/^\/faelle\/[^/]+$/, U("4.1 Die Fallakte")],
  [/^\/faelle$/, U("4. Vorsorgefälle")],
  [/^\/bereichsstatus$/, U("8. Status meines Bereichs (Bereichsleitung)")],
  [/^\/beschaeftigte\/import$/, U("5.1 CSV-Import")],
  [/^\/beschaeftigte(\/|$)/, U("5. Beschäftigte")],
  [/^\/katalog\//, U("6. Katalog")],
  [/^\/betriebsarzt\/mobil$/, U("7.1 Mobil quittieren (Smartphone oder Tablet)")],
  [/^\/betriebsarzt\/schreiben\//, U("7.1 Mobil quittieren (Smartphone oder Tablet)")],
  [/^\/q\//, U("7.1 Mobil quittieren (Smartphone oder Tablet)")],
  [/^\/betriebsarzt(\/|$)/, U("7. Betriebsarzt")],
  [/^\/planung$/, U("9.1 Jahresvorschau")],
  [/^\/jahresplanung(\/|$)/, U("9.2 Jahresplanung – Überblick")],
  [/^\/termine(\/|$)/, U("10.1 Termine")],
  [/^\/schreiben\/[^/]+$/, U("10.3 Prüfen, freigeben, versenden")],
  [/^\/schreiben$/, U("10.2 Schreiben erstellen (Vorschlagsliste)")],
  [/^\/textvorlagen(\/|$)/, U("10.5 Textvorlagen")],
  [/^\/briefpapier$/, U("10.6 Briefpapier")],
  [/^\/auswertungen$/, U("12. Auswertungen und Exporte")],
  [/^\/aufbewahrung$/, U("13.2 Aufbewahrungsfristen")],
  [/^\/loeschpruefung(\/|$)/, U("13.3 Löschprüfung (Personalabteilung)")],
  [/^\/pruefeinsicht$/, U("14. Prüfeinsicht (Datenschutz)")],
];

export function helpFor(pathname: string): HelpTopic | null {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  return HELP_ROUTES.find(([re]) => re.test(path))?.[1] ?? null;
}

/** Ziel im Handbuch, z. B. `/admin/handbuch#4-1-die-fallakte`. */
export function helpHref(topic: HelpTopic): { pathname: string; hash: string } {
  return {
    pathname: topic.book === "admin" ? "/admin/handbuch/administration" : "/admin/handbuch",
    hash: `#${slug(topic.heading)}`,
  };
}
