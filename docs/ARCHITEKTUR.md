# Architektur – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (Version 0.1.0) |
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
| Frontend | React 19, TypeScript (strikt), Vite, TanStack Query, React Router; Editor TipTap (E-Mail-Vorlagen); Markdown-Anzeige für Handbuch und Changelog |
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

`internal` ist ohne Internetzugang. `egress` erlaubt nur `backend` und `worker` ausgehende Verbindungen zu LDAP und SMTP. Veröffentlicht wird nur der Port des `proxy` (Standard `127.0.0.1:8480`, über `HR_HTTP_BIND`/`HR_HTTP_PORT` änderbar).

**Abweichung zu VAMIREO.recruiting:** Es gibt **keinen ClamAV-Dienst** und keine Volumes für Dokumente. Version 0.1.0 nimmt keine Dateien entgegen, die gespeichert werden; der CSV-Import wird nur als Text gelesen, geprüft und verworfen. Sobald der Upload von Vorsorgebescheinigungen (Pflichtenheft §7.2, §9) umgesetzt wird, kommen Virenprüfung und ein zugriffsgeschütztes Dokumenten-Volume hinzu (siehe `OFFENE_ENTSCHEIDUNGEN.md`, OE-07).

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
| Quittierung | `app/services/completions.py` | Durchführung durch Personalabteilung (nur mit Nachweisgrundlage) oder Betriebsarzt (nur Fälle des eigenen Dienstes). Idempotenzschlüssel gegen Doppelquittierung, Berichtigung nur als neuer Eintrag mit Grund (alter Eintrag bleibt sichtbar), Bescheinigungsstatus getrennt. |
| Katalog | `app/services/catalog.py` | Maßnahmen mit Revisionszähler; Auswirkungsprüfung vor Freigabe/Deaktivierung; Profilfreigabe. |
| Beschäftigte und Import | `app/services/employees.py` | Anlage, Änderung, Ausscheiden (beendet Fälle), CSV-Import mit Vorschau, Spaltenzuordnung, Dublettenprüfung, Fehlerprotokoll; Aktualisierung über die Personalnummer ohne Eingriff in die Historie. |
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
| `/planung` | Jahresvorschau je Monat und Bereich ohne Personenbezug | `planning.aggregate` |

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
| E-Mail-Versand aus der Outbox, LDAP-Nachprüfung, Update-Mitteilungen | wie Vorlage |

## 9. Abweichungen von den Technischen Anforderungen VAMIREO

| Kennung | Abweichung | Begründung |
|---|---|---|
| TA-SSO01–SSO18 | Zentraler Anmeldedienst nicht angebunden | Der Dienst existiert noch nicht (TA-OE-11 offen). Lokale Anmeldung, LDAP und Windows-Anmeldung wie in der Vorlage. |
| TA-X02 (Virenprüfung) | Kein ClamAV-Container | 0.1.0 speichert keine Dokumente (Abschnitt 3). Gespeichert werden nur Bilder (Organisationslogo, Profilbilder): Typprüfung nach Inhalt, höchstens 1 MB, kein SVG. Mit dem Bescheinigungs-Upload (Phase 3) kommt die Virenprüfung hinzu (OE-07). |

## 10. Projektstruktur

```text
backend/app/api/internal/    Router (catalog, employees, cases, physician, dashboard, admin/…)
backend/app/authz/           Rechtekatalog, Standardrollen, Policy, Geltungsbereiche
backend/app/services/        Fachlogik (deadlines, cases, completions, catalog, employees, reminders, …)
backend/app/models/health.py Fachmodell Arbeitsmedizin
backend/migrations/          Alembic
frontend/src/pages/hr/       Fachseiten
frontend/src/pages/admin/    sys-Bereich (Vorlage)
e2e/tests/                   Playwright-Tests (phase1, sys-grundausstattung, vorsorge)
deploy/                      Nginx, Test-AD
scripts/                     Secrets, App-Symbole, Parallelbetrieb
```
