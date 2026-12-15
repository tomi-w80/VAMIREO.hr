# Architektur – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 15.12.2026 (Version 0.5.0) |
| Grundlage | `PFLICHTENHEFT_VAMIREO_hr.md` (fachlich, v1.1) und „Technische Anforderungen VAMIREO“ (Repository VAMIREO.sys, `TECHNISCHE_ANFORDERUNGEN_VAMIREO.md`, Fassung 1.3) |
| Vorlage | Grundausstattung aus VAMIREO.recruiting 0.5.5 übernommen (TA-Z01) |

Dieses Dokument beschreibt den Aufbau der Anwendung und **nur die Abweichungen** von den technischen Anforderungen VAMIREO. Alles, was dort verbindlich geregelt ist (Schale, sys-Bereich, Anmeldung, E-Mail, Info, PWA, Sicherheit), gilt unverändert und wird hier nicht wiederholt.

## 1. Grundsätze

- **Eigenständige Anwendung** der VAMIREO-Familie (TA-G03): eigene Docker-Instanz, eigene Datenbank, eigene Netze, Volumes und Secrets (Compose-Projekt `vamireo-hr`). Keine Laufzeitabhängigkeit zu anderen VAMIREO-Anwendungen oder externen Diensten (kein CDN, keine Webfonts, keine Cloud-Dienste).
- **Organisatorische Vorsorgekartei, keine Patientenakte** (Pflichtenheft §1, §9): Das Datenmodell enthält keine Felder für Diagnosen, Befunde, Impfstatus, Ablehnungsgründe oder medizinische Freitexte. Eingaben mit zusätzlichen Feldern werden serverseitig abgewiesen (`extra="forbid"`).
- **Das System rechnet, es entscheidet nicht** (§5.1): Fristen werden mit Quelle und Rechenweg angezeigt; unklare Daten ergeben einen Klärfall, nie eine angenommene Frist oder fiktive Erledigung.
- **Jede fachliche Aktion wird serverseitig objektbezogen autorisiert** (`app/authz`); ein Test schlägt fehl, wenn ein Endpunkt ohne Policy-Prüfung hinzukommt.
- **Administration ohne fachliche Rechte** (§4, TA-P01): Rollen mit Administrationsrechten können keine Quittierungsrechte enthalten (serverseitig geprüft).

## 2. Technologie-Stack

Wie Technische Anforderungen VAMIREO §2.1 (Muster VAMIREO.recruiting, TA-OE-09):

| Komponente | Technologie |
|---|---|
| Frontend | React 19, TypeScript (strikt), Vite, TanStack Query, React Router; Editor TipTap (E-Mail-Vorlagen); Markdown-Anzeige für Handbuch und Changelog; QR-Erkennung im Browser mit `BarcodeDetector` bzw. `jsQR` (Apache-2.0, im Bundle, kein externer Dienst) |
| Backend | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic |
| Datenbank | PostgreSQL 17 |
| Hintergrundaufgaben | Celery 5 mit Redis 7 als Broker, Celery Beat als Zeitplan |
| Anmeldung | lokale Konten (Argon2id, TOTP), LDAP/AD über `ldap3` mit Zertifikatsprüfung, Windows-Anmeldung über Kerberos (`gssapi`) |
| Auslieferung | projekteigener Nginx hinter dem externen Reverse-Proxy |
| Tests | pytest, Vitest, Playwright mit axe-core; Samba-AD und Mailpit nur als Simulation |

## 3. Container und Netze

| Dienst | Aufgabe | Netze | Persistenz |
|---|---|---|---|
| `proxy` | Nginx, liefert `/app/` aus, leitet `/api/` weiter, Sicherheits-Header, Rate-Limits | `edge` | – |
| `migrate` | führt Alembic-Migrationen aus und beendet sich | `internal` | – |
| `backend` | FastAPI (uvicorn) | `edge`, `internal`, `egress` | – |
| `worker` | Celery-Worker (E-Mail-Versand, Fristen, Erinnerungen) | `internal`, `egress` | – |
| `scheduler` | Celery Beat | `internal` | – |
| `db` | PostgreSQL 17 | `internal` | `db_data` |
| `redis` | Redis 7 mit Passwort | `internal` | `redis_data` (unkritisch) |
| `clamav` | ClamAV 1.4 (clamd, freshclam) | `internal`, `clamav_update` | `clamav_db` (Signaturen, unkritisch) |
| `backup-tool` | ab 0.6.0, nur über `docker compose run` (Profil `tools`): verschlüsselt und prüft Sicherungen, liest und ergänzt das Löschjournal; einziges Secret ist `backup_key` | keins (`network_mode: none`) | `deletion_journal` |

`internal` ist ohne Internetzugang. `egress` erlaubt nur `backend` und `worker` ausgehende Verbindungen zu LDAP und SMTP. Veröffentlicht wird nur der Port des `proxy` (Standard `127.0.0.1:8481`, über `HR_HTTP_BIND`/`HR_HTTP_PORT` änderbar).

**Dateien:** Hochgeladenes PDF-Briefpapier und die bei der Freigabe eingefrorenen PDF-Schreiben liegen in der Datenbank (Spalten `letterheads.data`, `letters.pdf_data`, verzögert geladen, mit SHA-256). Damit sind sie Teil jeder Datenbanksicherung, und es gibt kein zusätzliches Dokumenten-Volume. Uploads prüft vor jeder Verarbeitung der Dienst `clamav` über clamd (INSTREAM); ist er nicht erreichbar, wird der Upload abgelehnt (fail closed). `clamav_update` erlaubt nur dem Scanner das Laden von Signaturen. Der CSV-Import wird weiterhin nur als Text gelesen und verworfen. Seit 0.3.0 liegen auch hochgeladene Vorsorgebescheinigungen in der Datenbank (`certificates.data`, Vorschlag OE-07); Fotos werden vor dem Speichern mit Pillow als JPEG ohne EXIF neu kodiert, PDFs mit pypdf auf Verschlüsselung und Seitenzahl geprüft. Beim Entfernen als Fehlablage wird der Inhalt gelöscht.

**Datensicherung (ab 0.6.0):** `scripts/backup.sh` streamt `pg_dump` (Custom-Format) aus dem Dienst `db` direkt in `hr-cli backup-encrypt` im Dienst `backup-tool`; Klartext entsteht nie auf der Platte. Format `VHRBAK1` (`app/services/backup_crypto.py`): AES-256-GCM in Blöcken zu 1 MiB, Dateischlüssel per HKDF-SHA256 aus `backup_key` und einem Salz je Datei, Blockzähler und Endkennzeichen in der Nonce, Kopf als zusätzliche authentifizierte Daten – Veränderung, Vertauschung und Abschneiden werden erkannt. `scripts/restore.sh` prüft vollständig, bevor die Datenbank ersetzt wird, ergänzt das Löschjournal (Vereinigung, nie Entfernen) und wiederholt danach alle Löschungen. Der Sicherungsschlüssel ist vom Master-Key getrennt, damit Sicherungen ohne Zugriff auf die Anwendungsgeheimnisse wiederhergestellt bzw. geprüft werden können und ein kompromittierter Sicherungsschlüssel nicht die Anwendungsgeheimnisse preisgibt.

**Uploadgrenzen im Nginx:** allgemein 2 MB, CSV-Import 3 MB, Briefpapier 6 MB, Bescheinigungen 11 MB (je etwas über der Grenze der Anwendung). **Kamera:** `Permissions-Policy: camera=(self)` – nur die eigene Anwendung darf die Kamera anfragen.

## 4. Schnittstellen

| Bereich | Pfad | Schutz |
|---|---|---|
| Anwendung | `/app/…` | Sitzung; `/` leitet nach `/app/` |
| Interne API | `/api/internal/v1/…` | Sitzungs-Cookie (`__Host-vr_session`, HttpOnly, Secure, SameSite=Strict) + CSRF-Token; Policy-Prüfung je Endpunkt und Objekt |
| Health | `/api/health/live`, `/api/health/ready` | ohne Anmeldung, nur `ok`/`fail` |

Ein öffentliches Portal gibt es nicht. Ein Mitarbeiterportal ist im Pflichtenheft als „später (KANN)“ eingestuft.

## 5. Backend

Schichten wie in der Vorlage: dünne Router (`app/api/internal`) → Autorisierung (`app/authz`) → Services in Transaktionen mit Audit und Outbox (`app/services`) → Modelle (`app/models`). Fachliche Bausteine des Moduls Arbeitsmedizin:

| Baustein | Datei | Aufgabe |
|---|---|---|
| Fristberechnung | `app/services/deadlines.py` | Reine Funktionen ohne Datenbankzugriff (AMR 2.1): Erstvorsorge im Vorlauffenster vor Tätigkeitsbeginn, zweite Vorsorge nach `second_months`, weitere nach `repeat_months` ab letzter Vorsorge bzw. letztem (auch abgelehntem) Angebot, frühere ärztliche Folgefrist hat Vorrang, spätere verlängert nicht. Liefert Fälligkeit, Ampel, Phase, Klärfälle und den Rechenweg als Textschritte. |
| Fallabgleich | `app/services/cases.py` | Erzeugt aus aktiven Profilzuordnungen **einen** Fall je Person und Maßnahme (§3.4). Abweichende Arten/Fristen aus mehreren Profilen ergeben einen Konflikt; bis zur Bestätigung gilt die strengere Art und kürzeste Frist. Wegfallende Anforderungen werden beendet (nachgehende Vorsorge: Status `nachgehend`), nie gelöscht. Neuberechnung bei jeder relevanten Änderung und täglich (02:17 Uhr). |
| Quittierung | `app/services/completions.py` | Durchführung durch Personalabteilung (nur mit Nachweisgrundlage) oder Betriebsarzt (nur Fälle des eigenen Dienstes). Idempotenzschlüssel gegen Doppelquittierung, zusätzlich Schutz gegen eine zweite Quittierung desselben Falls am selben Tag (gleiche Angaben: vorhandener Eintrag, abweichende: 409), Berichtigung nur als neuer Eintrag mit Grund (alter Eintrag bleibt sichtbar), Bescheinigungsstatus getrennt. |
| Katalog | `app/services/catalog.py` | Maßnahmen mit Revisionszähler; Auswirkungsprüfung vor Freigabe/Deaktivierung; Profilfreigabe. |
| Beschäftigte und Import | `app/services/employees.py` | Anlage, Änderung, Ausscheiden (beendet Fälle), CSV-Import mit Vorschau, Spaltenzuordnung, Dublettenprüfung, Fehlerprotokoll; Aktualisierung über die Personalnummer ohne Eingriff in die Historie. |
| Termine | `app/services/appointments.py` | Termine je Dienst, Zuordnung von Fällen (mehrere Anlässe je Termin), Status je Anlass, Änderung/Absage mit Grund und Änderungsverlauf; „Termin erforderlich“ nach Absage oder Nichtwahrnehmung. |
| Textvorlagen | `app/services/lettertemplates.py`, `lettertext.py` | Fassungen (Entwurf → freigegeben → ersetzt), Variablen mit Prüfung beim Speichern, HTML-Bereinigung, Bedingungen; AMR-5.1-Checkliste bei Angebotsvorsorge; Auswahl der spezifischsten Vorlage. Briefpapier: Upload mit Virenprüfung, Formatprüfung, Layout in mm. |
| PDF | `app/services/pdfletter.py` | reportlab erzeugt den Brieftext (DIN 5008 Form B), pypdf legt ihn auf Seite 1 bzw. 2 des Briefpapiers. Keine externen Schriften. |
| QR-Codes | `app/services/qrcodes.py` | Zufällige Kennung (128 Bit, Base32) je freigegebenem Schreiben, gespeichert nur als SHA-256. Inhalt des Codes: `‹öffentliche Adresse›/app/q/‹Kennung›` bzw. `VHR1:‹Kennung›` ohne Adresse; Vorschauen tragen den festen Inhalt `VAMIREO-HR-VORSCHAU`. Gültigkeit dynamisch (Termin bzw. Ausgabe + `qr_validity_days`), Sperre bei Storno, Ersatz, Rückkehr in den Entwurf und von Hand. Auflösung: erst Zuständigkeit (sonst 404), dann Gültigkeit (410). Der QR-Code wird mit reportlab gezeichnet (keine zusätzliche Abhängigkeit). |
| Bescheinigungen | `app/services/certificates.py` | Upload (Virenprüfung vor Formatprüfung, PDF/JPEG/PNG, 10 MB), Status `vorhanden`, protokollierter Abruf nur mit `certificate.manage`, Fehlablage entfernen (Inhalt löschen). |
| Mobile Quittierung | `app/api/internal/physician.py` | QR-Auflösung, Referenzsuche, Tagesliste eigener Termine; Bestätigung je Anlass (1–20 in einer Transaktion, alles oder nichts) über `completions.confirm(mobile=True)` mit Bezug zum Schreiben. |
| Schreiben | `app/services/letters.py` | Vorschlagsliste, Entwürfe je Person und Art, Prüfung (A08), Freigabe mit Einfrieren von PDF/Betreff/Text (A11), E-Mail über die Outbox mit PDF-Anhang, Papierübergabe, Rückläufer (A09), Storno, Änderungsmitteilungen nach Terminänderung. Erst die Übermittlung dokumentiert das Angebot beim Fall (`offers`), ein Rückläufer storniert es wieder. |
| Jahresplanung | `app/services/planning.py`, `app/api/internal/planning.py` | Jahresplan je Kalenderjahr mit Planeinträgen (Praxistag, Zeitfenster, Ersatztermin), Serien, Aufteilen, Zusammenfassen, Entfall. Status wird aus den Daten abgeleitet (Beginn der Abstimmung, Zustimmungen seit der letzten wesentlichen Änderung, freigegebener Stand); ein eingefrorener Stand (Zustimmung oder Freigabe) wird bei der nächsten Änderung fortgeschrieben. Vorschläge mit Geltungsbereich, externe Abstimmung durch HR, Vier-Augen-Prinzip bei der Freigabe. Auswertung nur lesend und aggregiert: Abdeckung eines Falls, wenn Dienst, Standort, Bereich und Maßnahme passen und der Eintrag zwischen Vorlaufbeginn (frühestens heute) und Fälligkeit liegt; Kapazität wird in der Reihenfolge der Fälligkeiten verteilt. Termine nur über `appointments.py`. |
| Tabellen-Export | `app/services/tabular.py` | Ein Dokumentmodell (Titel, Hinweiszeilen, Tabellen) für Vorschau und Datei: CSV (Semikolon, UTF-8 mit BOM), XLSX (ohne zusätzliche Abhängigkeit, direkt als Office-Open-XML geschrieben, Blatt „Hinweise“ plus ein Blatt je Tabelle), PDF (reportlab, Fußzeile „Vertraulich“ bzw. „Ohne Personenbezug“). Zellen mit `= + - @` am Anfang werden mit Apostroph entschärft; Dateinamen sind reines ASCII ohne Namen. |
| Berichte | `app/services/reports.py`, `app/api/internal/reports.py` | Feste Berichtsdefinitionen mit eigenem Recht; Geltungsbereich über `employee_condition`; Download protokolliert (`report.exported`). |
| Planexport | `app/services/plan_export.py` | Liest für „freigegeben“ die bei der Freigabe eingefrorene Kopie der Einträge (`annual_plans.released_snapshot`), für „aktuell“ den Arbeitsstand (nur mit `plan.manage`). |
| Kartei und Auszug | `app/services/records.py` | Lädt die Vorsorgekartei einer Person (ersetzte Quittierungen ausgenommen) und erzeugt Auszug bzw. Behördenexport als PDF; speichert nur den Nachweis mit SHA-256. |
| Aufbewahrung und Löschung | `app/services/retention.py`, `app/api/internal/privacy.py` | Fristen mit Vier-Augen-Freigabe, Löschprüfung (Prüfpunkte als Liste, das System entscheidet nicht), Löschung der Person in einer Transaktion mit Löschprotokoll, Audit und Löschjournal; tägliche Anwendung freigegebener Fristen (`hr.retention_daily`); Wiederholung nach Rücksicherung (`reapply_journal`). Prüfeinsicht des Datenschutzes über die exakte Personalnummer. |
| Erinnerungen | `app/services/reminders.py` | Täglich 06:43 Uhr: eine zusammengefasste Benachrichtigung je zuständiger Person (Erinnerungsstufen, neu überfällige Fälle, fehlgeschlagene Zustellungen), montags zusätzlich eine E-Mail mit Zählwerten. Texte ohne Namen und Anlässe. |

**Geltungsbereiche:** `global` oder `org_unit` (Organisationseinheit einschließlich untergeordneter Einheiten). Betriebsärztliche Konten sehen Fälle nicht über einen Geltungsbereich, sondern über die Mitgliedschaft im zuständigen Dienst (`provider_members`, mit Ende der Beauftragung `valid_until`). Objekte außerhalb des Geltungsbereichs antworten mit 404.

## 6. Frontend

Schale, sys-Bereich, Info und Handbuch aus der Vorlage. Fachseiten unter `frontend/src/pages/hr/`:

| Pfad | Seite | Recht |
|---|---|---|
| `/` | Übersicht: Kennzahlen 30/60/90 Tage, Ampel, Arbeitslisten | `dashboard.read` (sonst Begrüßung und Rollen) |
| `/faelle`, `/faelle/:id` | Vorsorgefälle mit Arbeitslisten, Filtern, Sammel-Angebot; Fallakte mit Frist, Rechenweg, Angeboten, Durchführungen | `case.read` |
| `/bereichsstatus` | Handlungsstatus Pflichtvorsorge des eigenen Bereichs | `case.read_status` |
| `/beschaeftigte`, `/beschaeftigte/:id`, `/beschaeftigte/import` | Personen, Profilzuordnung, individuelle Fälle, CSV-Import | `employee.read` / `employee.import` |
| `/katalog/…` | Maßnahmen, Tätigkeitsprofile, Betriebsarztdienste, Standorte | `catalog.read` |
| `/betriebsarzt`, `/betriebsarzt/:id` | Fälle des eigenen Dienstes, Quittierung | `completion.confirm_physician` |
| `/betriebsarzt/mobil`, `/betriebsarzt/schreiben/:referenz`, `/q/:kennung` | Mobile Quittierung: Kamera-Scanner, Referenzsuche, eigene Termine; Schreiben mit Auswahl je Anlass und Bescheinigungs-Upload. `/q/…` ist das Ziel des Links im QR-Code. | `completion.confirm_physician` |
| `/planung` | Jahresvorschau je Monat und Bereich ohne Personenbezug | `planning.aggregate` |
| `/schreiben`, `/schreiben/:id` | Vorschlagsliste, Arbeitslisten, Serienversand, Druck; Prüfung, Freigabe, Versand, Übergabe, Rückläufer, Storno | `letter.manage` |
| `/termine`, `/termine/:id` | Termine, Belegung, Zuordnung, Änderungsverlauf | `appointment.read` |
| `/textvorlagen`, `/textvorlagen/:id`, `/briefpapier` | Textvorlagen mit Fassungen und Freigabe; PDF-Briefpapier | `lettertemplate.manage` |

Die Seiten des Bereichs „Termine und Schreiben“ und der mobilen Quittierung (mit Scanner) werden erst beim Aufruf geladen (eigene JavaScript-Dateien), damit das Hauptbundle klein bleibt. Der Scanner wertet Kamerabilder nur im Arbeitsspeicher aus (alle 200 ms ein Bild, höchstens 960 px breit) und gibt die Kamera beim Verlassen der Seite sofort frei.

Die sys-Gliederung folgt TA §5.1: Benutzer und Rechte · Organisation · Anbindungen · Vorlagen (anwendungseigen) · System · Info.

## 7. Erscheinungsbild

- **Logo:** Original `assets/branding/vamireo-hr-logo-original.webp`, unverändert (vom Auftraggeber am 14.12.2026 übergeben). Die App-Symbole (`frontend/public/icons/`) werden mit `scripts/make-app-icons.py` daraus erzeugt, nur skaliert und auf Fläche gesetzt.
- **Navigationsfarbe (TA-F01):** „Pflaume“ `#3b2455`. Bereits vergeben sind Petrol (recruiting) und Lebenshilfe-Blau (VAMIREO-Module); Pflaume ist davon deutlich unterscheidbar. Die Farbe gilt im hellen und dunklen Modus gleichermaßen.

| Variable | Wert | Verwendung |
|---|---|---|
| `--shell-nav` | `#3b2455` | Fläche der Navigation |
| `--shell-nav-hover` | `#4a2f68` | Zeile unter dem Mauszeiger |
| `--shell-nav-active` | `#5a3d7a` | aktive Seite |
| `--shell-tab-active` | `#51346f` | aktiver Reiter „Anwendung | sys“ |
| `--shell-sep` | `#62497f` | Trennlinien |
| `--shell-accent` | `#f0c2ff` | Markierung der aktiven Seite, Fokusrahmen |
| `--shell-text` | `#ffffff` | Schrift |
| `--shell-muted` | `#dccbec` | Gruppenüberschriften, Nebentext |

**Gemessene Kontraste (TA-F02, TA-F04)** – automatisch geprüft in `frontend/src/styles/contrast.test.ts`:

| Vordergrund | Hintergrund | Kontrast | Anforderung |
|---|---|---|---|
| Schrift `#ffffff` | Navigation `#3b2455` | 13,38 : 1 | ≥ 4,5 : 1 |
| Schrift | Hover `#4a2f68` | 11,07 : 1 | ≥ 4,5 : 1 |
| Schrift | aktive Seite `#5a3d7a` | 8,81 : 1 | ≥ 4,5 : 1 |
| Schrift | aktiver Reiter `#51346f` | 10,14 : 1 | ≥ 4,5 : 1 |
| Nebentext `#dccbec` | Navigation | 8,79 : 1 | ≥ 4,5 : 1 |
| Nebentext | Hover | 7,27 : 1 | ≥ 4,5 : 1 |
| Akzent `#f0c2ff` | Navigation | 8,83 : 1 | ≥ 3 : 1 |
| Akzent | aktiver Reiter | 6,70 : 1 | ≥ 3 : 1 |
| Akzent | aktive Seite | 5,82 : 1 | ≥ 3 : 1 |

- **Ampel** (§6): grün „aktuell kein Fristbedarf“, gelb „demnächst fällig“, rot „überfällig“, grau „ungeklärt“ – immer mit Textbeschriftung, nie nur Farbe.

## 8. Hintergrundaufgaben

| Aufgabe | Zeitpunkt (Europe/Berlin) |
|---|---|
| Neuberechnung aller offenen Fälle | täglich 02:17 |
| Erinnerungen und Wochenmail | täglich 06:43 (Wochenmail montags) |
| Bereinigung Benachrichtigungen | täglich 03:07 |
| Aufbewahrungsfristen anwenden (nur freigegebene; Vorsorgekartei nie automatisch) | täglich 03:37 |
| E-Mail-Versand aus der Outbox, LDAP-Nachprüfung, Update-Mitteilungen | wie Vorlage |

## 9. Abweichungen von den Technischen Anforderungen VAMIREO

| Kennung | Abweichung | Begründung |
|---|---|---|
| TA-SSO01–SSO18 | Zentraler Anmeldedienst nicht angebunden | Der Dienst existiert noch nicht (TA-OE-11 offen). Lokale Anmeldung, LDAP und Windows-Anmeldung wie in der Vorlage. |
| TA-X02 (Quarantäne bei Befund) | Befallene Uploads werden verworfen statt in einer Quarantäne-Ablage aufbewahrt | Seit 0.6.3 laufen alle Uploads (Briefpapier, Bescheinigungen, Logo, Profilbilder) durch `clamav.ensure_clean`. Bei Befund wird die Datei nicht gespeichert, im Audit-Protokoll steht nur der Signaturname. Eine aufbewahrte Datei würde Schadcode und gegebenenfalls Gesundheitsdaten (Bescheinigung) ohne fachlichen Nutzen weiter speichern. Wer die Datei untersuchen muss, hat das Original beim Absender. |

## 10. Projektstruktur

```text
backend/app/api/internal/    Router (catalog, employees, cases, physician, dashboard, admin/…)
backend/app/authz/           Rechtekatalog, Standardrollen, Policy, Geltungsbereiche
backend/app/services/        Fachlogik (deadlines, cases, completions, catalog, employees, reminders, …)
backend/app/models/health.py Fachmodell Arbeitsmedizin
backend/app/models/letters.py Termine, Textvorlagen, Briefpapier, Schreiben
frontend/src/pages/hr/letters/ Termine und Schreiben (verzögert geladen)
frontend/src/pages/hr/mobile/  Mobile Quittierung mit Scanner (verzögert geladen)
backend/migrations/          Alembic
frontend/src/pages/hr/       Fachseiten
frontend/src/pages/admin/    sys-Bereich (Vorlage)
e2e/tests/                   Playwright-Tests (phase1, sys-grundausstattung, vorsorge, vorsorgemobil, vorsorgeschreiben)
e2e/support/                 Simulierte Kamera (Testbild mit Vorschau-QR-Code)
deploy/                      Nginx, Test-AD
scripts/                     Installation, Update, Sicherung, Wiederherstellung, Deinstallation, Prüfskripte (Parallelbetrieb, Wiederherstellung), Secrets, App-Symbole
scripts/lib/common.sh        gemeinsame Hilfen der Betriebsskripte
```
