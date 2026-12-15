"""Berechtigungskatalog und Standardrollen (docs/ROLLEN_RECHTE.md §4 und §5).

Der Katalog ist die einzige Quelle für Rechte. Er wird bei jeder Migration in die Tabelle
`permissions` synchronisiert. Standardrollen werden nur angelegt, wenn sie fehlen; ihre Rechte
können danach in der Administration angepasst werden und werden nicht überschrieben.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionDef:
    key: str
    category: str
    description: str
    kind: str  # "system" (objektunabhängig) | "object" (gegen Geltungsbereich geprüft)


def _p(key: str, category: str, description: str, kind: str = "object") -> PermissionDef:
    return PermissionDef(key, category, description, kind)


_SYS = "system"
CATALOG: tuple[PermissionDef, ...] = (
    _p(
        "system.users.manage",
        "System",
        "Benutzer anlegen, freischalten, intern deaktivieren, MFA zurücksetzen",
        _SYS,
    ),
    _p(
        "system.roles.manage",
        "System",
        "Rollen und Einzelrechte konfigurieren, Rollen zuweisen und entziehen",
        _SYS,
    ),
    _p("system.ldap.manage", "System", "LDAP-/AD-Konfiguration inklusive Verbindungstests", _SYS),
    _p("system.smtp.manage", "System", "SMTP-Konfiguration und Testversand", _SYS),
    _p("system.org.manage", "System", "Organisationsstruktur, Verantwortliche, Stellvertreter", _SYS),
    _p(
        "system.settings.manage",
        "System",
        "Systemeinstellungen, Sitzungen, MFA-Richtlinie, Corporate Design",
        _SYS,
    ),
    _p("system.info.read", "System", "System- und Versionsinformationen", _SYS),
    _p("system.logs.read", "System", "Technische Systemprotokolle (ohne Personaldaten)", _SYS),
    _p("system.api_docs.read", "System", "Interne API-Dokumentation", _SYS),
    _p("config.templates.manage", "Konfiguration", "E-Mail-Vorlagen der Grundausstattung", _SYS),
    _p("catalog.read", "Katalog", "Tätigkeitsprofile, Maßnahmenkatalog und Dienste lesen", _SYS),
    _p("catalog.manage", "Katalog", "Tätigkeitsprofile, Maßnahmen und Dienste pflegen und freigeben", _SYS),
    _p("employee.read", "Beschäftigte", "Beschäftigte und Profilzuordnungen lesen"),
    _p("employee.manage", "Beschäftigte", "Beschäftigte anlegen, ändern, Profile zuordnen"),
    _p("employee.import", "Beschäftigte", "CSV-Import von Beschäftigten", _SYS),
    _p("case.read", "Vorsorgekartei", "Personenbezogene Fristen und Vorsorgekartei lesen"),
    _p(
        "case.read_status",
        "Vorsorgekartei",
        "Nur notwendiger Handlungsstatus bei Pflichtvorsorge, ohne Ablehnungen und Nachweise",
    ),
    _p("case.manage", "Vorsorgekartei", "Individuelle Anlässe, Klärfälle, Konflikte und Fallende bearbeiten"),
    _p("offer.manage", "Vorsorgekartei", "Angebotsnachweis und Rückmeldung pflegen"),
    _p("completion.confirm_hr", "Quittierung", "Durchführung auf Nachweisgrundlage quittieren und berichtigen"),
    _p(
        "completion.confirm_physician",
        "Quittierung",
        "Betriebsarzt: Durchführung zugewiesener Fälle quittieren, Folgedatum erfassen",
    ),
    _p(
        "certificate.manage",
        "Quittierung",
        "Vorsorgebescheinigungen (arbeitgeberseitig) hochladen, ansehen und als Fehlablage entfernen",
    ),
    _p("appointment.read", "Termine", "Termine und Terminlisten einsehen", _SYS),
    _p("appointment.manage", "Termine", "Termine anlegen, ändern, absagen und Vorsorgefälle zuordnen", _SYS),
    _p("letter.manage", "Schreiben", "Einladungen und Angebotsschreiben erstellen, Vorschau, Papierübergabe erfassen"),
    _p("letter.send", "Schreiben", "Schreiben freigeben und versenden, Rückläufer erfassen, erneut senden"),
    _p("lettertemplate.manage", "Vorlagen", "Textvorlagen und PDF-Briefpapier pflegen", _SYS),
    _p("lettertemplate.release", "Vorlagen", "Textvorlagen fachlich freigeben", _SYS),
    _p("dashboard.read", "Übersicht", "Dashboard und Arbeitslisten der Personalabteilung"),
    _p("planning.aggregate", "Planung", "Aggregierte, organisatorische Planungsübersicht ohne Personenbezug", _SYS),
    _p("plan.read", "Jahresplanung", "Jahresplan, Planeinträge, Abstimmungen und Änderungshistorie lesen", _SYS),
    _p(
        "plan.manage",
        "Jahresplanung",
        "Jahresplan bearbeiten, Vorschläge entscheiden, externe Abstimmung erfassen",
        _SYS,
    ),
    _p(
        "plan.release",
        "Jahresplanung",
        "Jahresplan betrieblich freigeben (nach Abstimmung mit beiden Beteiligten)",
        _SYS,
    ),
    _p(
        "plan.propose",
        "Jahresplanung",
        "Organisatorische Vorschläge zur Jahresplanung einreichen (Geltungsbereich: eigener Bereich)",
    ),
    _p("plan.review_physician", "Jahresplanung", "Abstimmung zur Jahresplanung als Betriebsarzt erklären", _SYS),
    _p("plan.review_safety", "Jahresplanung", "Abstimmung zur Jahresplanung als Arbeitsschutz erklären", _SYS),
    _p("plan.export", "Jahresplanung", "Freigegebenen Jahresplan exportieren (PDF/CSV/XLSX, ohne Personenbezug)", _SYS),
    _p(
        "report.read",
        "Auswertungen",
        "Personenbezogene Auswertungen und Exporte (CSV/XLSX/PDF) im Geltungsbereich",
    ),
    _p(
        "report.area",
        "Auswertungen",
        "Aggregierte Bereichsauswertung ohne Personenbezug und ohne Ablehnungen (Geltungsbereich)",
    ),
    _p("record.extract", "Datenschutz", "Auszug der Vorsorgekartei für Beschäftigte erstellen, Verzicht erfassen"),
    _p("record.authority", "Datenschutz", "Vorsorgekartei auf behördliche Anordnung exportieren", _SYS),
    _p("retention.manage", "Datenschutz", "Aufbewahrungsfristen pflegen, Löschsperren setzen und aufheben", _SYS),
    _p("retention.release", "Datenschutz", "Löschkonzept (Aufbewahrungsfristen) freigeben", _SYS),
    _p("deletion.execute", "Datenschutz", "Löschprüfung durchführen und Vorsorgekartei nach Fristablauf löschen"),
    _p(
        "privacy.inspect",
        "Datenschutz",
        "Anlassbezogene, protokollierte Einsicht in eine Vorsorgekartei (nur lesen)",
        _SYS,
    ),
    _p("audit.read", "Protokoll", "Audit-Log lesen (Referenzen, keine Inhalte)", _SYS),
    _p("audit.export", "Protokoll", "Audit-Log exportieren", _SYS),
)

BY_KEY: dict[str, PermissionDef] = {p.key: p for p in CATALOG}
SYSTEM_PERMISSIONS = frozenset(p.key for p in CATALOG if p.kind == "system")
OBJECT_PERMISSIONS = frozenset(p.key for p in CATALOG if p.kind == "object")
# Rechte, deren Vergabe Zugriff auf Vorsorgedaten eröffnet – Vergabe erfordert eine Begründung.
SENSITIVE_DATA_PERMISSIONS = frozenset(
    {
        "case.read",
        "completion.confirm_physician",
        "completion.confirm_hr",
        "certificate.manage",
        "report.read",
        "record.extract",
        "record.authority",
        "deletion.execute",
        "privacy.inspect",
    }
)
#: Quittierung tatsächlich durchgeführter Maßnahmen: ausschließlich HR und Betriebsarzt (§4).
COMPLETION_PERMISSIONS = frozenset({"completion.confirm_hr", "completion.confirm_physician"})
# Rechte, die nur Administratoren zugeschrieben werden und für die die MFA-Richtlinie greift.
MFA_SENSITIVE_PREFIX = "system."
#: Administrationsrechte: nur für lokale Konten wirksam und nur mit Zwei-Faktor-Anmeldung (TA-P01, TA-P03).
ADMIN_PERMISSION_PREFIX = MFA_SENSITIVE_PREFIX
ADMIN_ONLY_LOCAL_MESSAGE = (
    "Rollen mit Administrationsrechten können nur lokalen Konten zugewiesen werden. Die Anmeldung als "
    "Administration muss auch ohne Active Directory funktionieren. Legen Sie dafür ein eigenes lokales Konto an."
)
ADMIN_NO_COMPLETION_MESSAGE = (
    "Eine Rolle mit Administrationsrechten darf keine Quittierungsrechte enthalten (Pflichtenheft §4)."
)


def admin_permissions(perms: frozenset[str] | set[str]) -> set[str]:
    """Administrationsrechte innerhalb einer Rechtemenge."""
    return {p for p in perms if p.startswith(ADMIN_PERMISSION_PREFIX)}


def _with_prefix(prefix: str) -> set[str]:
    return {p.key for p in CATALOG if p.key.startswith(prefix)}


@dataclass(frozen=True)
class RoleDef:
    key: str
    name: str
    description: str
    permissions: frozenset[str]


#: Standardrollen nach Pflichtenheft §4. Konkrete Sichtbarkeit wird vor Einführung mit Datenschutz und
#: ggf. Interessenvertretung freigegeben (docs/OFFENE_ENTSCHEIDUNGEN.md).
DEFAULT_ROLES: tuple[RoleDef, ...] = (
    RoleDef(
        "administrator",
        "Orga-Administrator",
        "Benutzer, Rechte, Organisationsstruktur und Anbindungen – kein Zugriff auf Vorsorgedaten.",
        frozenset(_with_prefix("system.") | {"audit.read"}),
    ),
    RoleDef(
        "personalabteilung",
        "Personalabteilung",
        "Stammdaten, Katalog, Fristen, Angebote, Quittierung auf Nachweisgrundlage und Vorsorgekartei.",
        frozenset(
            {
                "config.templates.manage",
                "catalog.read",
                "catalog.manage",
                *_with_prefix("employee."),
                "case.read",
                "case.manage",
                "offer.manage",
                "completion.confirm_hr",
                "certificate.manage",
                "appointment.read",
                "appointment.manage",
                "letter.manage",
                "letter.send",
                "lettertemplate.manage",
                "lettertemplate.release",
                "dashboard.read",
                "planning.aggregate",
                "plan.read",
                "plan.manage",
                "plan.release",
                "plan.export",
                "report.read",
                "report.area",
                "record.extract",
                "record.authority",
                "retention.manage",
                "deletion.execute",
            }
        ),
    ),
    RoleDef(
        "bereichsleitung",
        "Bereichsleitung",
        "Eigener Bereich: Beschäftigte und notwendiger Handlungsstatus bei Pflichtvorsorge, ohne Ablehnungen.",
        frozenset({"catalog.read", "employee.read", "case.read_status", "plan.read", "plan.propose", "report.area"}),
    ),
    RoleDef(
        "betriebsarzt",
        "Betriebsarzt",
        "Zugewiesene Vorsorgefälle des eigenen Dienstes: Durchführung quittieren und Folgedatum erfassen.",
        frozenset(
            {
                "catalog.read",
                "completion.confirm_physician",
                "planning.aggregate",
                "plan.read",
                "plan.propose",
                "plan.review_physician",
                "plan.export",
            }
        ),
    ),
    RoleDef(
        "arbeitsschutz",
        "Interner Arbeitsschutz",
        "Datensparsame Planungsrolle: Katalog und aggregierte Planung; niemals Quittierungsrechte.",
        frozenset(
            {"catalog.read", "planning.aggregate", "plan.read", "plan.propose", "plan.review_safety", "plan.export"}
        ),
    ),
    RoleDef(
        "datenschutz",
        "Datenschutz",
        "Prüfbezogenes Lesen, anlassbezogene protokollierte Einsicht, Freigabe des Löschkonzepts; kein Vollzugriff.",
        frozenset({"catalog.read", "audit.read", "audit.export", "plan.read", "retention.release", "privacy.inspect"}),
    ),
)

assert all(p in BY_KEY for r in DEFAULT_ROLES for p in r.permissions), "Unbekanntes Recht in Standardrolle"
assert not any(admin_permissions(r.permissions) and r.permissions & COMPLETION_PERMISSIONS for r in DEFAULT_ROLES), (
    "Administration darf nicht quittieren"
)
