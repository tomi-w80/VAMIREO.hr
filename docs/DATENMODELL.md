# Datenmodell – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (Version 0.1.0, Migration `20261214_0001_phase1_basis`) |
| Quelle | `backend/app/models/` – bei Abweichungen gilt der Code |

Alle Zeitpunkte als `timestamptz` (UTC), fachliche Daten (Fristen, Durchführungsdatum) als `date` in `Europe/Berlin`. Primärschlüssel sind UUIDs. Tabellen mit `version` nutzen optimistisches Sperren: Wer einen veralteten Stand speichert, erhält 409 und muss neu laden.

## 1. Grundausstattung (aus der Vorlage)

`users`, `sessions`, `login_attempts`, `kerberos_replay`, `user_avatars`, `permissions`, `roles`, `role_permissions`, `user_role_assignments`, `deputies`, `org_units`, `org_unit_members`, `ldap_config`, `smtp_config`, `email_templates`, `email_messages` (Outbox mit Versandprotokoll; `related_id` verweist auf ein beliebiges Fachobjekt), `notifications`, `settings`, `branding_assets`, `audit_log` (Hash-Kette, nur Referenzen, keine Inhalte).

## 2. Modul Arbeitsmedizinische Vorsorge

```text
org_units ─┐                  providers ── provider_members ── users (Betriebsarzt)
           │                      │
locations ─┼── employees ── employee_profiles ── activity_profiles ── profile_measures ── measures
           │       │                                                                       │
           │       └──────────────────── care_cases ───────────────────────────────────────┘
           │                              │      │
           │                           offers  completions
```

### 2.1 Stammdaten

| Tabelle | Inhalt | Wichtige Regeln |
|---|---|---|
| `locations` | Standorte (Name, Anschrift, aktiv) | Name eindeutig |
| `employees` | Beschäftigte: Personalnummer (eindeutig, ohne Groß-/Kleinschreibung), Anrede, Vor-/Nachname, dienstliche E-Mail, Postanschrift, Organisationseinheit, Standort, Beschäftigungsbeginn/-ende, Status `geplant`/`aktiv`/`ausgeschieden` | Keine Gesundheitsdaten. Ausscheiden beendet offene Fälle. |
| `activity_profiles` | Tätigkeitsprofile: Name, Beschreibung, Bezug zur Gefährdungsbeurteilung, gültig von/bis, fachliche Freigabe (`released`, `released_at`, `released_by`) | Nur freigegebene Profile erzeugen Fälle |
| `employee_profiles` | Zuordnung Person ↔ Profil (n:m) mit `valid_from` (= Beginn der Tätigkeit/Exposition), `valid_until`, `is_primary` | Mehrfachzuordnung zulässig (§3.1) |
| `providers` | Betriebsarztdienste: Name, Ansprechperson, Kontakt, Praxisanschrift, Untersuchungsorte, Hinweise zur Terminvereinbarung, aktiv | |
| `provider_members` | Personenbezogene betriebsärztliche Konten je Dienst, `valid_until` = Ende der Beauftragung | Nach Ablauf kein Zugriff mehr (§4) |
| `measures` | Maßnahmenkatalog: Code (eindeutig), Titel, Beschreibung, Gefährdung/Anlass, Art (`pflicht`, `angebot`, `wunsch`, `freiwillig`), Kennzeichen nachgehende Vorsorge, Impfangebot, sonstiges Gesundheitsangebot, Rechtsgrundlage, Bezug GBU, Vorlauf (Monate, Standard 3), zweite Frist (Standard 12), Wiederholung (Standard 36), Erinnerungsstufen (Standard 90/60/30 Tage), zuständiger Dienst, gültig von/bis, Status `entwurf`/`freigegeben`/`deaktiviert`, `revision` | Fristrelevante Änderungen erhöhen `revision`; Auswirkungsprüfung vor Freigabe/Deaktivierung |
| `profile_measures` | Zuordnung Profil ↔ Maßnahme (n:m) mit optional abweichender Art und kürzeren Fristen | eindeutig je Profil und Maßnahme |
| `import_runs` | Protokoll eines CSV-Imports: Zähler angelegt/aktualisiert/unverändert, Fehlerliste (Zeile, Feld, Meldung) | Fehlermeldungen ohne Personendaten |

### 2.2 Vorsorgefälle

| Tabelle | Inhalt | Wichtige Regeln |
|---|---|---|
| `care_cases` | Personenbezogene Anforderung je Anlass: Person, Maßnahme, Herkunft (`profil`/`individuell` mit Pflicht-Begründung), wirksame Art und Fristen, Status `aktiv`/`nachgehend`/`beendet`, Tätigkeitsbeginn/-ende, auslösende Profile, Konflikt (Text, Bestätigung durch wen/wann), Historie `neu`/`unbekannt`/`geklaert`, Wunsch- bzw. früherer Zieltermin, zuständiger Dienst, Ende (Zeitpunkt, Grund) | **Höchstens ein offener Fall je Person und Maßnahme** (partieller eindeutiger Index). Fälle werden beendet, nie gelöscht. |
| | Momentaufnahme der Fristberechnung: `due_date`, `light` (`gruen`/`gelb`/`rot`/`grau`), `clarifications` (Klärfälle als Text), `computed_at` | Nur für Listen und Dashboard; maßgeblich ist die Neuberechnung (bei jeder Änderung und täglich) |
| `offers` | Dokumentierte Angebotsunterbreitung bzw. Veranlassung: Datum, Weg (`email`, `papier`, `persoenlich`, `sonstig`), Rückmeldung `offen`/`angenommen`/`abgelehnt` mit Datum, Bearbeiter; Storno mit Grund | **Kein Feld für Ablehnungsgründe** (§9). Stornierte Einträge bleiben sichtbar und zählen nicht. |
| `completions` | Quittierung der tatsächlichen Durchführung: Datum, Herkunft (`betriebsarzt_desktop`, `betriebsarzt_mobil`, `hr_nachweis`), Nachweisgrundlage (`vorsorgebescheinigung`, `sonstiger_nachweis`; Pflicht bei HR), Bezeichnung des Nachweises, ärztliches Folgedatum oder „keine Angabe“, Bescheinigungsstatus `ausstehend`/`vorhanden`/`geprueft` mit Datum, Bearbeiter, Erfassungszeitpunkt, Idempotenzschlüssel (eindeutig), Berichtigung (`corrects_id`, Grund, `superseded_at`) | **Keine Diagnosen, Befunde, Impfstatus, Freitexte.** Berichtigung legt einen neuen Eintrag an und markiert den alten als ersetzt; nichts wird überschrieben oder gelöscht. |

## 3. Datenflüsse

1. **Profil freigeben / Person zuordnen / Maßnahme ändern** → Fallabgleich für alle betroffenen Personen (`app/services/cases.py`): neue Fälle anlegen, Konflikte markieren, wegfallende Fälle beenden, Fristen neu berechnen. Vor Freigabe oder Deaktivierung zeigt die Auswirkungsprüfung, wie viele Personen und Fälle betroffen sind.
2. **Angebot / Veranlassung dokumentieren** → Neuberechnung: Bei Angebotsvorsorge zählt auch ein abgelehntes Angebot als unterbreitet; bei Pflichtvorsorge zählt nur die quittierte Durchführung.
3. **Quittierung** → Neuberechnung mit Folgefrist; solange die Bescheinigung nicht als vorhanden erfasst ist, steht der Fall in der Arbeitsliste „Bescheinigung ausstehend“ der Personalabteilung.
4. **Ausscheiden** → offene Fälle beenden; nachgehende Vorsorge bleibt als `nachgehend` sichtbar.
5. **Täglich** → Neuberechnung aller offenen Fälle; Erinnerungen.

## 4. Löschung und Aufbewahrung

In 0.1.0 noch nicht umgesetzt: Das Löschkonzept (§9: Löschung der Vorsorgekartei nach Beschäftigungsende, Prüfung nachgehender Vorsorge, Auszug für Beschäftigte) ist für eine spätere Phase geplant (`ENTWICKLUNGSPLAN.md`) und hängt von Entscheidungen des Auftraggebers ab (`OFFENE_ENTSCHEIDUNGEN.md`, OE-05). Beschäftigtendaten werden derzeit nicht automatisch gelöscht.
