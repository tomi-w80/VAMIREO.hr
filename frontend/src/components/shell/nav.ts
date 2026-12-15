import type { IconName } from "./Icon";

export interface NavItem {
  to: string;
  label: string;
  /** Erforderliches Recht; bei einer Liste genügt eines davon. */
  perm?: string | string[];
  /** Pfade, bei denen der Eintrag zusätzlich als aktiv gilt (z. B. Detailseiten). */
  match?: (path: string) => boolean;
}
export interface NavGroup {
  id: string;
  label: string;
  icon: IconName;
  items: NavItem[];
}
export interface NavLeaf extends NavItem {
  icon: IconName;
}
export type NavEntry = NavLeaf | NavGroup;

/** Rechte einer Liste: eines genügt. */
export const REPORT_PERMS = ["report.read", "report.area", "appointment.read", "planning.aggregate"];
export const RETENTION_PERMS = ["retention.manage", "retention.release", "privacy.inspect"];

export const isGroup = (e: NavEntry): e is NavGroup => "items" in e;

/** Fachlicher Bereich „hr“ (Arbeitsmedizinische Vorsorge). Einträge erscheinen nur mit passendem Recht. */
export const WORK_NAV: NavEntry[] = [
  { to: "/", label: "Übersicht", icon: "home" },
  {
    id: "vorsorge",
    label: "Vorsorge",
    icon: "care",
    items: [
      {
        to: "/faelle",
        label: "Vorsorgefälle",
        perm: "case.read",
        match: (p) => p.startsWith("/faelle/"),
      },
      { to: "/bereichsstatus", label: "Status meines Bereichs", perm: "case.read_status" },
      {
        to: "/beschaeftigte",
        label: "Beschäftigte",
        perm: "employee.read",
        match: (p) => p.startsWith("/beschaeftigte/") && p !== "/beschaeftigte/import",
      },
      { to: "/beschaeftigte/import", label: "Import", perm: "employee.import" },
    ],
  },
  {
    id: "schreiben",
    label: "Termine und Schreiben",
    icon: "print",
    items: [
      {
        to: "/schreiben",
        label: "Schreiben",
        perm: "letter.manage",
        match: (p) => p.startsWith("/schreiben/"),
      },
      {
        to: "/termine",
        label: "Termine",
        perm: "appointment.read",
        match: (p) => p.startsWith("/termine/"),
      },
      {
        to: "/textvorlagen",
        label: "Textvorlagen",
        perm: "lettertemplate.manage",
        match: (p) => p.startsWith("/textvorlagen/"),
      },
      { to: "/briefpapier", label: "Briefpapier", perm: "lettertemplate.manage" },
    ],
  },
  {
    id: "katalog",
    label: "Katalog",
    icon: "catalog",
    items: [
      { to: "/katalog/massnahmen", label: "Maßnahmen", perm: "catalog.read" },
      { to: "/katalog/profile", label: "Tätigkeitsprofile", perm: "catalog.read" },
      { to: "/katalog/dienste", label: "Betriebsarztdienste", perm: "catalog.read" },
      { to: "/katalog/standorte", label: "Standorte", perm: "catalog.read" },
    ],
  },
  {
    to: "/betriebsarzt",
    label: "Betriebsarzt",
    icon: "doctor",
    perm: "completion.confirm_physician",
    match: (p) => p.startsWith("/betriebsarzt/") || p.startsWith("/q/"),
  },
  {
    id: "planung",
    label: "Planung",
    icon: "calendar",
    items: [
      {
        to: "/jahresplanung",
        label: "Jahresplanung",
        perm: "plan.read",
        match: (p) => p.startsWith("/jahresplanung/"),
      },
      { to: "/planung", label: "Jahresvorschau", perm: "planning.aggregate" },
    ],
  },
  {
    id: "datenschutz",
    label: "Auswertung und Datenschutz",
    icon: "shield",
    items: [
      { to: "/auswertungen", label: "Auswertungen", perm: REPORT_PERMS },
      {
        to: "/loeschpruefung",
        label: "Löschprüfung",
        perm: "deletion.execute",
        match: (p) => p.startsWith("/loeschpruefung/"),
      },
      { to: "/aufbewahrung", label: "Aufbewahrung und Löschung", perm: RETENTION_PERMS },
      { to: "/pruefeinsicht", label: "Prüfeinsicht", perm: RETENTION_PERMS },
    ],
  },
];

/** Systembereich „sys“: Verwaltung und Konfiguration (keine fachlichen Rechte, CLAUDE.md Regel 5). */
export const SYS_NAV: NavGroup[] = [
  // Pflichtgliederung nach „Technische Anforderungen VAMIREO“ §5.1 – Reihenfolge und Bezeichnungen fest.
  {
    id: "zugang",
    label: "Benutzer und Rechte",
    icon: "users",
    items: [
      {
        to: "/admin/benutzer",
        label: "Benutzer",
        perm: "system.users.manage",
        match: (p) => p.startsWith("/admin/benutzer/"),
      },
      { to: "/admin/rollen", label: "Rollen und Rechte", perm: "system.roles.manage" },
    ],
  },
  {
    id: "organisation",
    label: "Organisation",
    icon: "hr",
    items: [{ to: "/admin/organisation", label: "Organisation", perm: "system.org.manage" }],
  },
  {
    id: "anbindungen",
    label: "Anbindungen",
    icon: "link",
    items: [
      { to: "/admin/ldap", label: "Verzeichnisdienst (LDAP)", perm: "system.ldap.manage" },
      { to: "/admin/e-mail", label: "E-Mail-Versand", perm: "system.smtp.manage" },
    ],
  },
  {
    // Anwendungseigene Verwaltung zwischen „Anbindungen“ und „System“ (§5.1)
    id: "vorlagen",
    label: "Vorlagen",
    icon: "intake",
    items: [{ to: "/admin/vorlagen", label: "E-Mail-Vorlagen", perm: "config.templates.manage" }],
  },
  {
    id: "system",
    label: "System",
    icon: "system",
    items: [
      { to: "/admin/einstellungen", label: "Einstellungen", perm: "system.settings.manage" },
      { to: "/admin/protokoll", label: "Audit-Protokoll", perm: "audit.read" },
      { to: "/admin/system", label: "Systeminformationen", perm: "system.info.read" },
    ],
  },
];

/** Info-Gruppe im Systembereich: für alle angemeldeten Personen sichtbar (keine Rechte nötig). */
export const INFO_NAV: NavGroup = {
  id: "info",
  label: "Info",
  icon: "info",
  items: [
    { to: "/admin/software-info", label: "Software-Info" },
    { to: "/admin/handbuch", label: "Handbuch", match: (p) => p.startsWith("/admin/handbuch/") },
  ],
};
SYS_NAV.push(INFO_NAV);

/** Verwaltungseinträge des Systembereichs als flache Liste (Startseite; ohne die Info-Gruppe). */
export const ADMIN_NAV: NavItem[] = SYS_NAV.filter((g) => g !== INFO_NAV).flatMap((g) => g.items);

export function allowed(perm: string | string[] | undefined, can: (perm: string) => boolean): boolean {
  if (!perm) return true;
  return Array.isArray(perm) ? perm.some(can) : can(perm);
}

export function visibleEntries(entries: NavEntry[], can: (perm: string) => boolean): NavEntry[] {
  return entries
    .map((e) => (isGroup(e) ? { ...e, items: e.items.filter((i) => allowed(i.perm, can)) } : e))
    .filter((e) => (isGroup(e) ? e.items.length > 0 : allowed(e.perm, can)));
}

/** `path` enthält ggf. die Suchparameter; Einträge mit Parametern gelten nur bei genau diesen. */
export function isActive(item: NavItem, path: string): boolean {
  const [pathname = ""] = path.split("?");
  if (item.to.includes("?")) return path === item.to;
  return pathname === item.to || (item.match?.(pathname) ?? false);
}

/**
 * Sys-Rechte: mindestens ein Recht eines Verwaltungseintrags im Systembereich.
 * Nur damit ist das Administrationshandbuch sichtbar (TA-H09).
 */
export function hasSysRights(can: (perm: string) => boolean): boolean {
  return ADMIN_NAV.some((item) => allowed(item.perm, can));
}
