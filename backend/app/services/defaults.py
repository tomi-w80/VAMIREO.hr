"""Standarddaten, die nach jeder Migration vorhanden sein müssen (nur anlegen, nie überschreiben).

- Interne E-Mail-Vorlagen der Grundausstattung (Wiedervorlage, Versandfehler), editierbar in sys
- Leere, deaktivierte SMTP-Konfiguration
"""

from sqlalchemy import Connection, text

from app.core.ids import uuid7

TEMPLATES = (
    (
        "wiedervorlage_intern",
        "Wiedervorlage: anstehende und überfällige Vorsorgefälle (intern)",
        "intern",
        "VAMIREO.hr: {{anzahl_ueberfaellig}} überfällig, {{anzahl_faellig}} demnächst fällig",
        "Guten Tag {{vorname}} {{nachname}},\n\n"
        "in VAMIREO.hr gibt es zum {{stichtag}} folgenden Handlungsbedarf:\n\n"
        "- überfällig: {{anzahl_ueberfaellig}}\n"
        "- demnächst fällig: {{anzahl_faellig}}\n"
        "- Klärfälle: {{anzahl_klaerfaelle}}\n\n"
        "Die Arbeitslisten finden Sie nach der Anmeldung unter:\n{{link}}\n\n"
        "Diese Nachricht wurde automatisch erzeugt und enthält bewusst keine Namen oder Vorsorgeanlässe.\n",
        ["anzahl_ueberfaellig", "anzahl_faellig", "link"],
    ),
)


def ensure_defaults(conn: Connection) -> None:
    for key, name, audience, subject, body, required in TEMPLATES:
        conn.execute(
            text(
                "INSERT INTO email_templates (id, key, name, audience, subject, body_text, required_placeholders, "
                "version) VALUES (:i, :k, :n, :a, :s, :b, :r, 1) ON CONFLICT (key) DO NOTHING"
            ),
            {"i": uuid7(), "k": key, "n": name, "a": audience, "s": subject, "b": body, "r": required},
        )
    conn.execute(
        text(
            "INSERT INTO smtp_config (id, enabled, host, port, security, from_address, from_name, "
            "ca_certificates_pem, timeout_seconds, max_attempts, version) "
            "VALUES (1, false, '', 587, 'starttls', '', '', '', 20, 6, 1) ON CONFLICT (id) DO NOTHING"
        )
    )
