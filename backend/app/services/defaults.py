"""Standarddaten, die nach jeder Migration vorhanden sein müssen (nur anlegen, nie überschreiben).

- Interne E-Mail-Vorlagen der Grundausstattung (Wiedervorlage, Versandfehler), editierbar in sys
- Leere, deaktivierte SMTP-Konfiguration
- Standard-Textvorlagen je Schreibart als Entwurf (Pflichtenheft §8.4: vor Aktivierung betrieblich anzupassen
  und freizugeben – sie werden deshalb nie automatisch freigegeben)
"""

from sqlalchemy import Connection, inspect, text

from app.core.ids import uuid7
from app.models.privacy import RETENTION_DEFAULTS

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
    ensure_letter_templates(conn)
    if inspect(conn).has_table("retention_rules"):
        for category, (months, basis) in RETENTION_DEFAULTS.items():
            conn.execute(
                text(
                    "INSERT INTO retention_rules (category, months, basis, status, version) "
                    "VALUES (:c, :m, :b, 'entwurf', 1) ON CONFLICT (category) DO NOTHING"
                ),
                {"c": category, "m": months, "b": basis},
            )


_TERMIN_HTML = (
    "{{#termin}}<p><strong>Termin:</strong> {{termin.datum}}, {{termin.uhrzeit}}, {{termin.ort}}.</p>{{/termin}}"
    "{{^termin}}<p>{{termin.vereinbarungsweg}}</p>{{/termin}}"
)
_TERMIN_TEXT = (
    "{{#termin}}Termin: {{termin.datum}}, {{termin.uhrzeit}}, {{termin.ort}}.{{/termin}}"
    "{{^termin}}{{termin.vereinbarungsweg}}{{/termin}}"
)
_LISTE_HTML = "<p>Es geht um folgende Vorsorge:</p><p>{{massnahmen.liste}}</p>"
#: QR-Code zur Quittierung (§7.2). Der Platzhalter erzeugt keinen Text; Lage und Größe regelt das Briefpapier.
_QR_HTML = (
    "<p>Bitte bringen Sie dieses Schreiben zum Termin mit. Über den QR-Code bestätigt der Betriebsarzt die "
    "Durchführung; der Code enthält keine persönlichen Angaben.{{einladung.qr_code}}</p>"
)
_SCHLUSS_HTML = (
    "<p>Bei Rückfragen erreichen Sie uns unter {{rueckmeldung.kontakt}}. "
    "Den Betriebsarzt erreichen Sie unter {{betriebsarzt.kontakt}}.</p>"
    "<p>Freundliche Grüße<br>{{absender.name}}</p>"
)
_SCHLUSS_TEXT = (
    "Bei Rückfragen erreichen Sie uns unter {{rueckmeldung.kontakt}}.\n\n"
    "Freundliche Grüße\n{{absender.name}}\n\n"
    "Das Schreiben mit allen Angaben finden Sie im PDF-Anhang (Referenz {{einladung.referenz}}).\n"
)

#: (Art, Name, PDF-Inhalt, E-Mail-Betreff, E-Mail-Text) – Entwürfe, siehe Modulbeschreibung
LETTER_TEMPLATES = (
    (
        "angebot",
        "Angebotsvorsorge (Standard)",
        "<p>{{anrede}},</p>"
        "<p>auf Grundlage Ihrer Tätigkeit und der zugehörigen Gefährdungsbeurteilung bieten wir Ihnen "
        "arbeitsmedizinische Vorsorge an. Dieses Angebot erfolgt aufgrund unserer gesetzlichen Verpflichtung "
        "nach § 5 ArbMedVV.</p>" + _LISTE_HTML + "<p>Anlass ist {{massnahme.gefaehrdung}}.</p>"
        "<p>Ihre Teilnahme ist freiwillig. Aus Ihrer Entscheidung entstehen Ihnen keine Nachteile. Für Sie fallen "
        "keine Kosten an; die Vorsorge soll in der Regel während Ihrer Arbeitszeit stattfinden. Die ärztliche "
        "Schweigepflicht bleibt gewahrt. Sie und der Arbeitgeber erhalten eine Vorsorgebescheinigung ohne "
        "medizinische Befunde.</p>" + _TERMIN_HTML + "{{#rueckmeldung.bis}}<p>Bitte geben Sie uns bis "
        "{{rueckmeldung.bis}} Bescheid, ob Sie das Angebot wahrnehmen möchten.</p>{{/rueckmeldung.bis}}"
        + _QR_HTML
        + _SCHLUSS_HTML,
        "Angebot arbeitsmedizinischer Vorsorge",
        "{{anrede}},\n\nwir bieten Ihnen arbeitsmedizinische Vorsorge an. Ihre Teilnahme ist freiwillig und "
        "kostenfrei.\n\n" + _TERMIN_TEXT + "\n\n" + _SCHLUSS_TEXT,
    ),
    (
        "pflicht",
        "Pflichtvorsorge (Standard)",
        "<p>{{anrede}},</p>"
        "<p>für Ihre Tätigkeit ist nach der Verordnung zur arbeitsmedizinischen Vorsorge (ArbMedVV) eine "
        "Pflichtvorsorge vorgesehen. Wir laden Sie hiermit dazu ein.</p>"
        + _LISTE_HTML
        + "<p>Die Vorsorge ist für Sie kostenfrei und findet in der Regel während Ihrer Arbeitszeit statt. "
        "Die ärztliche Schweigepflicht bleibt gewahrt. Sie und der Arbeitgeber erhalten eine "
        "Vorsorgebescheinigung ohne medizinische Befunde.</p>" + _TERMIN_HTML + _QR_HTML + _SCHLUSS_HTML,
        "Einladung zur arbeitsmedizinischen Pflichtvorsorge",
        "{{anrede}},\n\nwir laden Sie zur arbeitsmedizinischen Pflichtvorsorge ein.\n\n"
        + _TERMIN_TEXT
        + "\n\n"
        + _SCHLUSS_TEXT,
    ),
    (
        "freiwillig",
        "Freiwilliges Gesundheitsangebot (Standard)",
        "<p>{{anrede}},</p><p>wir möchten Sie auf folgendes freiwillige Angebot hinweisen:</p>"
        + _LISTE_HTML
        + "<p>Die Teilnahme ist freiwillig. Aus Ihrer Entscheidung entstehen Ihnen keine Nachteile.</p>"
        + _TERMIN_HTML
        + _QR_HTML
        + _SCHLUSS_HTML,
        "Freiwilliges Gesundheitsangebot",
        "{{anrede}},\n\nwir möchten Sie auf ein freiwilliges Gesundheitsangebot hinweisen.\n\n"
        + _TERMIN_TEXT
        + "\n\n"
        + _SCHLUSS_TEXT,
    ),
    (
        "wunsch",
        "Wunschvorsorge (Standard)",
        "<p>{{anrede}},</p><p>wie gewünscht ermöglichen wir Ihnen arbeitsmedizinische Vorsorge.</p>"
        + _LISTE_HTML
        + "<p>Die Vorsorge ist für Sie kostenfrei. Die ärztliche Schweigepflicht bleibt gewahrt.</p>"
        + _TERMIN_HTML
        + _QR_HTML
        + _SCHLUSS_HTML,
        "Ihre Wunschvorsorge",
        "{{anrede}},\n\nwie gewünscht ermöglichen wir Ihnen arbeitsmedizinische Vorsorge.\n\n"
        + _TERMIN_TEXT
        + "\n\n"
        + _SCHLUSS_TEXT,
    ),
    (
        "erinnerung",
        "Erinnerung (Standard)",
        "<p>{{anrede}},</p><p>wir möchten Sie an folgende Vorsorge erinnern:</p>"
        + _LISTE_HTML
        + _TERMIN_HTML
        + _QR_HTML
        + _SCHLUSS_HTML,
        "Erinnerung: arbeitsmedizinische Vorsorge",
        "{{anrede}},\n\nwir möchten Sie an die arbeitsmedizinische Vorsorge erinnern.\n\n"
        + _TERMIN_TEXT
        + "\n\n"
        + _SCHLUSS_TEXT,
    ),
    (
        "terminaenderung",
        "Terminänderung (Standard)",
        "<p>{{anrede}},</p><p>der Ihnen mitgeteilte Termin am {{termin.vorher}} hat sich geändert.</p>"
        + _LISTE_HTML
        + "<p><strong>Neuer Termin:</strong> {{termin.datum}}, {{termin.uhrzeit}}, "
        "{{termin.ort}}.</p><p>Das frühere Schreiben ist damit überholt.</p>" + _QR_HTML + _SCHLUSS_HTML,
        "Geänderter Termin zur arbeitsmedizinischen Vorsorge",
        "{{anrede}},\n\nder Termin am {{termin.vorher}} hat sich geändert. Neuer Termin: {{termin.datum}}, "
        "{{termin.uhrzeit}}, {{termin.ort}}.\n\n" + _SCHLUSS_TEXT,
    ),
    (
        "absage",
        "Terminabsage (Standard)",
        "<p>{{anrede}},</p><p>der Ihnen mitgeteilte Termin am {{termin.vorher}} muss leider entfallen.</p>"
        + _LISTE_HTML
        + "<p>Wir melden uns mit einem neuen Termin bzw. einem Weg zur Terminvereinbarung.</p>"
        + _SCHLUSS_HTML,
        "Absage Ihres Vorsorgetermins",
        "{{anrede}},\n\nder Termin am {{termin.vorher}} muss leider entfallen. Wir melden uns mit einem neuen "
        "Termin.\n\n" + _SCHLUSS_TEXT,
    ),
)


def ensure_letter_templates(conn: Connection) -> None:
    """Legt je Art eine allgemeine Vorlage mit Entwurfsfassung an, sofern es noch keine gibt."""
    for kind, name, pdf_body, subject, body in LETTER_TEMPLATES:
        exists = conn.execute(
            text("SELECT 1 FROM letter_templates WHERE kind = :k AND measure_id IS NULL AND location_id IS NULL"),
            {"k": kind},
        ).first()
        if exists:
            continue
        tid = uuid7()
        conn.execute(
            text("INSERT INTO letter_templates (id, kind, name, active, updated_at) VALUES (:i, :k, :n, true, now())"),
            {"i": tid, "k": kind, "n": name},
        )
        conn.execute(
            text(
                "INSERT INTO letter_template_versions (id, template_id, number, status, pdf_body, email_subject, "
                "email_body, release_checklist, version, updated_at) "
                "VALUES (:i, :t, 1, 'entwurf', :p, :s, :b, '{}'::jsonb, 1, now())"
            ),
            {"i": uuid7(), "t": tid, "p": pdf_body, "s": subject, "b": body},
        )
