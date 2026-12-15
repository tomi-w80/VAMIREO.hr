# Datenmodell – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (Version 0.4.0, Migrationen `20261214_0001_phase1_basis`, `20261214_0002_phase2_schreiben`, `20261214_0003_phase3_qr_bescheinigungen`, `20261214_0004_phase4_jahresplanung`) |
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
| `completions` | Quittierung der tatsächlichen Durchführung: Datum, Herkunft (`betriebsarzt_desktop`, `betriebsarzt_mobil`, `hr_nachweis`), Nachweisgrundlage (`vorsorgebescheinigung`, `sonstiger_nachweis`; Pflicht bei HR), Bezeichnung des Nachweises, ärztliches Folgedatum oder „keine Angabe“, Bescheinigungsstatus `ausstehend`/`vorhanden`/`geprueft` mit Datum, Bearbeiter, Erfassungszeitpunkt, Idempotenzschlüssel (eindeutig), Berichtigung (`corrects_id`, Grund, `superseded_at`), seit 0.3.0 das Schreiben, über das quittiert wurde (`letter_id`) | **Keine Diagnosen, Befunde, Impfstatus, Freitexte.** Berichtigung legt einen neuen Eintrag an und markiert den alten als ersetzt; nichts wird überschrieben oder gelöscht. Eine zweite Quittierung desselben Falls für denselben Tag wird mit gleichen Angaben als Wiederholung behandelt, mit abweichenden Angaben abgewiesen (A20). |
| `certificates` (0.3.0) | Hochgeladene arbeitgeberseitige Vorsorgebescheinigung zu einer Quittierung: Dateiinhalt (PDF oder JPEG ohne EXIF), Typ, Größe, SHA-256, hochgeladen über `personalabteilung`/`betriebsarzt`, von, am; Entfernen als Fehlablage (Zeitpunkt, Person, Grund) | Nur nach Virenprüfung gespeichert. Höchstens eine aktive Datei je Quittierung (partieller eindeutiger Index). Beim Entfernen wird der Inhalt gelöscht (`data = NULL`), nur die Metadaten bleiben (§9). |

### 2.3 Termine und Schreiben (Phase 2)

| Tabelle | Inhalt | Wichtige Regeln |
|---|---|---|
| `appointments` | Termin: Dienst, Tag, Beginn/Ende, Ort, Standort, Kapazität, organisatorische Notiz, Status `geplant`/`verschoben`/`abgesagt`, `version` | Keine medizinischen Angaben. Änderung mit zugeordneten Fällen nur mit Grund. |
| `appointment_changes` | Änderungsverlauf: vorher/nachher (Tag, Zeit, Ort), Art `geaendert`/`abgesagt`, Grund, Bearbeiter | wird nie geändert |
| `appointment_cases` | Zuordnung Termin ↔ Vorsorgefall mit Status `geplant`/`verschoben`/`abgesagt`/`nicht_wahrgenommen`/`wahrgenommen` und Zeitpunkt | höchstens ein aktiver Termin je Fall; „Termin erforderlich“ = letzter Status abgesagt oder nicht wahrgenommen |
| `letter_templates` | Vorlage: Art (`angebot`, `pflicht`, `freiwillig`, `wunsch`, `erinnerung`, `terminaenderung`, `absage`), Name, optional Maßnahme und/oder Standort, aktiv, Standardvorlage | Standardvorlagen sind nicht löschbar; verwendete Vorlagen nur deaktivierbar |
| `letter_template_versions` | Fassung: Nummer, PDF-Inhalt (bereinigtes HTML), E-Mail-Betreff und -Text, Status `entwurf`/`freigegeben`/`ersetzt`, AMR-5.1-Checkliste, freigegeben von/am | höchstens ein Entwurf und eine freigegebene Fassung je Vorlage; freigegebene Fassungen sind unveränderlich |
| `letterheads` | PDF-Briefpapier (Datei in der Datenbank, SHA-256, Seitenzahl), Gültigkeit (allgemein, Organisationseinheit, Standort, Zeitraum), Layout in mm (seit 0.3.0 auch Lage und Größe des QR-Codes), Hintergrund der Folgeseiten, aktiv | nur nach Virenprüfung gespeichert; verwendetes Briefpapier nur deaktivierbar |
| `letters` | Schreiben: nicht sprechende Referenz, Person, Art, Zustellweg `email`/`papier`, Termin, Rückmeldefrist, Vorlagenfassung, Briefpapier, Status `entwurf`/`freigegeben`/`versandt`/`anders_uebermittelt`/`versandfehler`/`storniert`, eingefrorenes PDF mit SHA-256, Betreff, E-Mail-Text, Zeitpunkte und Bearbeiter je Schritt, Übergabe (Datum, Weg, Notiz), Fehlerhinweis, Storno-Grund, Serien-ID, ersetztes Schreiben | Ab der Freigabe ist ein PDF Pflicht (Datenbank-Prüfregel); Inhalte ändern sich danach nicht mehr. Gründe sind organisatorisch, keine Gesundheitsangaben. |
| `letter_cases` | Anlässe eines Schreibens (Fall), Verweis auf den erzeugten Angebotsnachweis (`offers`) | Ein Rückläufer storniert den Angebotsnachweis |
| `letter_qr_codes` (0.3.0) | QR-Code eines freigegebenen Schreibens: **nur SHA-256 der zufälligen Kennung** (128 Bit), ausgegeben am, gesperrt am/von/Grund | Höchstens ein ungesperrter Code je Schreiben. Die Kennung selbst steht nur im eingefrorenen PDF. Gültigkeit wird berechnet: Termin (bzw. Ausgabe, falls später) + `qr_validity_days` (Systemeinstellung, Standard 90). |
| `notification_mail_preferences` | E-Mail zusätzlich zur Benachrichtigung je Person und Art (derzeit `schreiben_versandfehler`) | TA-M08 |

Grundausstattung: Schreiben nutzen die vorhandenen Felder von `email_messages` für den PDF-Anhang (`attachment_*`) und den fachlichen Bezug (`related_type = "letter"`, `related_id`). Die Organisationsdaten (Name, Anschrift, Kontakt) stehen in den Systemeinstellungen.

### 2.4 Jahresplanung (Phase 4)

| Tabelle | Inhalt | Wichtige Regeln |
|---|---|---|
| `annual_plans` | Jahresplan je Kalenderjahr (eindeutig): Bezeichnung, Status `entwurf`/`in_abstimmung`/`abgestimmt`/`freigegeben`/`geaendert`, Stand (`revision`), eingefrorener Stand (`frozen_revision`), Stand der letzten wesentlichen Änderung (`substantial_revision`), Beginn der Abstimmung, freigegebener Stand mit Zeitpunkt und Person, `version` | Status wird aus den Daten abgeleitet, nie frei gesetzt. Ist der aktuelle Stand eingefroren (Zustimmung oder Freigabe), eröffnet die nächste Änderung einen neuen Stand. |
| `plan_items` | Planeintrag: Art `praxistag`/`zeitfenster`/`ersatztermin`, Status `aktiv`/`entfallen`, Dienst, optional Standort, Organisationseinheit, Maßnahme, Zeitraum (`day_from`/`day_to`), Uhrzeit, Ort, Kapazität, organisatorischer Hinweis, Serien-ID, ersetzter Eintrag, zugehöriger Termin (eindeutig), `version` | Keine Personen. Nur Zeitfenster dürfen mehrere Tage umfassen; Ersatztermine verweisen immer auf den ersetzten Eintrag. Entfallene Einträge bleiben erhalten. |
| `plan_proposals` | Vorschlag: Beteiligte (`betriebsarzt`/`arbeitsschutz`/`bereichsleitung`), Art `neu`/`aenderung`/`entfall`, betroffener Eintrag, Organisationseinheit, vorgeschlagene Angaben (JSON, feste Felder), Begründung, Stand, Status `offen`/`uebernommen`/`abgelehnt`, Entscheidung mit Person, Zeitpunkt und Anmerkung | Organisatorische Inhalte; Felder der vorgeschlagenen Angaben sind serverseitig festgelegt. |
| `plan_reviews` | Abstimmung: Stand, Beteiligte (`betriebsarzt`/`arbeitsschutz`), Ergebnis `zugestimmt`/`rueckmeldung`, Weg `konto`/`extern`, bei extern beteiligte Person und Art, Datum, Anmerkung, erfasst von | Wird nie geändert. Maßgeblich ist je Beteiligtem die jüngste Erklärung ab dem Stand der letzten wesentlichen Änderung. |
| `plan_changes` | Änderungshistorie: Stand, Vorgang, Eintrag, wesentlich ja/nein, Beschreibung, vorher/nachher (geänderte Felder), Grund, Person, Zeitpunkt | Wird nie geändert. |

Der Plan verändert keine Vorsorgefälle. Termine entstehen nur ausdrücklich über `appointments`; Änderungen eines Eintrags mit Termin laufen über den Termindienst (Änderungsmitteilung, Absage).

### 2.5 Aufbewahrung, Auszüge, Prüfeinsicht (Phase 5)

| Tabelle | Inhalt | Wichtige Regeln |
|---|---|---|
| `retention_rules` | Frist je Kategorie `kartei`/`schreiben`/`versandnachweise`/`bescheinigungen`/`importprotokolle`: Monate, Grundlage, Status `entwurf`/`freigegeben`, Freigabe mit Person und Zeitpunkt, zuletzt geändert von, `version` | Angewendet wird nur eine freigegebene Frist. Jede Änderung setzt den Status auf `entwurf`; freigeben darf nicht, wer zuletzt geändert hat. Versandnachweise nie kürzer als der Inhalt von Schreiben. |
| `legal_holds` | Löschsperre je Person: Grund, Prüfdatum, gesetzt von/am, Aufhebung mit Person, Zeitpunkt und Begründung | Aktive Sperre verhindert die Löschung der Kartei. Kein medizinischer Inhalt. |
| `record_extracts` | Nachweis eines Auszugs (`auszug`), Behördenexports (`behoerde`, mit Behörde und Aktenzeichen) oder Verzichts (`verzicht`, mit Vermerk); SHA-256 der erzeugten Datei | Die Datei selbst wird nicht gespeichert. Wird mit der Person gelöscht. |
| `privacy_inspections` | Prüfeinsicht: Person (Benutzer), eingesehene beschäftigte Person, Anlass, Aktenzeichen, Zeitpunkt | Bleibt nach Löschung der Person ohne Bezug (`employee_id` leer) erhalten. |
| `deletion_log` | Löschprotokoll: Zeitpunkt, Kategorie, Regel, ausgeführt von, Anzahl je Datensatzart (JSON), interne Kennung der gelöschten Person ohne Fremdschlüssel | Keine Namen, keine Personalnummer. Die Laufzeitrolle darf nur einfügen und lesen (kein UPDATE/DELETE). |

Ergänzt: `letters.content_removed_at` (Inhalt nach Frist gelöscht), `annual_plans.released_snapshot` (eingefrorene Einträge des zuletzt freigegebenen Stands für den Export).

Außerhalb der Datenbank: Das **Löschjournal** (`deletion-journal.jsonl` im Volume `deletion_journal`) enthält je gelöschter Person nur die interne Kennung und den Zeitpunkt; es dient der Wiederholung von Löschungen nach einer Rücksicherung.

## 3. Datenflüsse

1. **Profil freigeben / Person zuordnen / Maßnahme ändern** → Fallabgleich für alle betroffenen Personen (`app/services/cases.py`): neue Fälle anlegen, Konflikte markieren, wegfallende Fälle beenden, Fristen neu berechnen. Vor Freigabe oder Deaktivierung zeigt die Auswirkungsprüfung, wie viele Personen und Fälle betroffen sind.
2. **Angebot / Veranlassung dokumentieren** → Neuberechnung: Bei Angebotsvorsorge zählt auch ein abgelehntes Angebot als unterbreitet; bei Pflichtvorsorge zählt nur die quittierte Durchführung.
3. **Quittierung** → Neuberechnung mit Folgefrist; solange die Bescheinigung nicht als vorhanden erfasst ist, steht der Fall in der Arbeitsliste „Bescheinigung ausstehend“ der Personalabteilung.
4. **Ausscheiden** → offene Fälle beenden; nachgehende Vorsorge bleibt als `nachgehend` sichtbar.
5. **Täglich** → Neuberechnung aller offenen Fälle; Erinnerungen.
6. **Schreiben** → Vorschlagsliste (fällige Fälle ohne offenes Schreiben) → Entwurf je Person und Art → Prüfung → Freigabe (PDF eingefroren) → E-Mail über die Outbox oder dokumentierte Übergabe. Erst die Übermittlung legt den Angebotsnachweis an (Weg `email`, `papier` oder `persoenlich`) und löst die Neuberechnung aus. Endgültiger Versandfehler → Status `versandfehler`, Benachrichtigung; Rückläufer → Angebotsnachweis storniert, Neuberechnung.
7. **Terminänderung/-absage** → Entwürfe zeigen den neuen Stand, freigegebene Schreiben gehen zurück in den Entwurf (QR-Code gesperrt), zu übermittelten Schreiben entsteht je Person eine Änderungsmitteilung bzw. Absage als Entwurf; deren Freigabe sperrt den QR-Code des ersetzten Schreibens.
8. **Mobile Quittierung** → QR-Code bzw. Referenz → Server prüft Anmeldung, Betriebsarztrecht und Zuständigkeit des Dienstes je Anlass (sonst 404 wie unbekannt), beim QR-Code zusätzlich Gültigkeit (410) → Betriebsarzt wählt Anlässe einzeln aus → Quittierung je Anlass mit Herkunft `betriebsarzt_mobil` und Bezug zum Schreiben, alles oder nichts in einer Transaktion → Neuberechnung. Optional Bescheinigung hochladen → Virenprüfung → Status `vorhanden`.
9. **Jahresplanung** → Einträge anlegen/ändern (Änderungshistorie, ggf. neuer Stand) → Abstimmung beginnen → Zustimmungen je Beteiligtem (eigenes Konto oder extern durch HR erfasst) → Freigabe durch HR, wenn beide dem Stand seit der letzten wesentlichen Änderung zugestimmt haben → „Termin anlegen“ erzeugt einen Termin; Änderung bzw. Entfall eines Eintrags mit Termin ändert bzw. sagt den Termin ab (Änderungsmitteilungen/Absagen als Entwurf). Die Auswertung liest Fälligkeiten, Terminzuordnungen und Quittierungen nur lesend und gibt Anzahlen aus.

10. **Berichte und Exporte** → Bericht im Geltungsbereich lesen → Vorschau (JSON) oder Datei (CSV/XLSX/PDF) → Audit `report.exported` mit Format, Filtern, Zeilenzahl; der Jahresplan-Export liest den eingefrorenen freigegebenen Stand.
11. **Ausscheiden bis Löschung** → Auszug (PDF, Nachweis mit Prüfsumme) oder Verzicht → Frist läuft ab → Löschprüfung → Bestätigung mit Personalnummer → Löschung der Person mit allen abhängigen Daten in einer Transaktion → Löschprotokoll, Audit `record.deleted`, Eintrag im Löschjournal.
12. **Täglich (03:37 Uhr)** → nur freigegebene Fristen: Inhalte alter Schreiben entfernen, alte Schreiben mit Versandnachweis löschen, Bescheinigungsdateien nach eigener Frist löschen, alte Importprotokolle löschen → je Kategorie ein Eintrag im Löschprotokoll.

## 4. Löschung und Aufbewahrung

Seit 0.5.0 umgesetzt (Pflichtenheft §9), siehe `DATENSCHUTZ.md` §4: Fristen je Kategorie mit Freigabe im Vier-Augen-Prinzip, Löschprüfung und manuelle Löschung der Vorsorgekartei, tägliche Löschung der übrigen Kategorien, Löschprotokoll ohne Personenbezug, Löschjournal für Rücksicherungen. Die Fristen selbst sind Vorschläge, bis der Auftraggeber sie freigibt (OE-05).
