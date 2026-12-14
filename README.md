# VAMIREO.hr

Personalanwendung für die Lebenshilfe Harzkreis-Quedlinburg gGmbH – eine eigenständige, selbst gehostete Docker-Webanwendung der VAMIREO-Familie. Erstes Modul: **Arbeitsmedizinische Vorsorge und Gesundheitsangebote** (Pflichtenheft v1.1). Die Anwendung führt eine organisatorische Vorsorgekartei: Sie berechnet Fristen, erinnert, dokumentiert Angebote, Veranlassungen und Durchführungen. Sie speichert keine Diagnosen oder Befunde und trifft keine Entscheidungen.

> **Version 0.1.0 – Phase 1 (Grundlagen und Vorsorgekartei).**
> Umgesetzt sind Maßnahmenkatalog, Tätigkeitsprofile, betriebsärztliche Dienste, Beschäftigte mit CSV-Import, Vorsorgefälle mit Fristberechnung nach AMR 2.1, Angebote und Veranlassungen, Quittierung durch Personalabteilung und Betriebsarzt, Übersicht, Bereichsstatus, Jahresvorschau und Erinnerungen, dazu die Grundausstattung nach den Technischen Anforderungen VAMIREO (Anmeldung mit AD und Windows-Anmeldung, Zwei-Faktor, Rollen, sys-Bereich, E-Mail, Handbuch, App-Installation). Termine und Einladungsschreiben, QR-Quittierung, Bescheinigungs-Upload, freigegebene Jahresplanung, Exporte und Löschkonzept folgen in den Phasen 2 bis 5.
> Die Anwendung ist **nicht produktionsbereit** und darf erst nach erfolgreicher Abnahme und Freigabe durch den Auftraggeber produktiv eingesetzt werden.

## Grundlagen

- Fachlich: [Pflichtenheft](docs/PFLICHTENHEFT_VAMIREO_hr.md) (v1.1).
- Technisch: „Technische Anforderungen VAMIREO“ (Fassung 1.3) im Repository `tomi-w80/VAMIREO.sys`. Abweichungen stehen in [Architektur §9](docs/ARCHITEKTUR.md).

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Architektur](docs/ARCHITEKTUR.md) | Aufbau, Container, Fachbausteine, Navigationsfarbe, Abweichungen |
| [Datenmodell](docs/DATENMODELL.md) | Tabellen und Datenflüsse |
| [Rollen und Rechte](docs/ROLLEN_RECHTE.md) | Rechtekatalog, Standardrollen, Geltungsbereiche |
| [Datenschutz](docs/DATENSCHUTZ.md) | Datenkategorien, Zugriff, Aufbewahrung (Entwurf) |
| [Installation](docs/INSTALLATION.md) | Voraussetzungen, Geheimnisse, Start, erster Administrator |
| [Administration](docs/ADMINISTRATION.md) | Benutzer, Rollen, Organisation, AD, E-Mail, Vorlagen, Einstellungen, Audit |
| [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md) | Bedienung für Personalabteilung, Betriebsarzt, Bereichsleitungen |
| [Entwicklungsplan](docs/ENTWICKLUNGSPLAN.md) | Phasen und Aufgaben |
| [Offene Entscheidungen](docs/OFFENE_ENTSCHEIDUNGEN.md) | Vom Auftraggeber zu klärende Punkte |
| [Anforderungsmatrix](docs/ANFORDERUNGSMATRIX.md) | Anforderungen → Umsetzung → Tests |
| [Testplan](docs/TESTPLAN.md) / [Testreport](docs/TESTREPORT.md) | Teststrategie und Ergebnisse |
| [Changelog](CHANGELOG.md) | Änderungen je Version |

## Technologie-Stack

React + TypeScript · FastAPI (Python) · PostgreSQL · Celery + Redis · Nginx · Docker Compose · LDAP/Active Directory · Kerberos · SMTP · Playwright.

## Schnellstart (Test-/Entwicklungsumgebung)

```bash
cp .env.example .env && scripts/generate-secrets.sh && docker compose up -d --build
```

```bash
docker compose exec backend hr-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Danach unter `http://127.0.0.1:8480/app/` anmelden. Fiktive Beispieldaten: `docker compose exec backend hr-cli seed-demo`. Für den Betrieb hinter einem Reverse-Proxy mit HTTPS siehe [Installation](docs/INSTALLATION.md).

## Versionierung

Die Versionsnummer steht in `VERSION`. Vor 1.0.0 gilt: `0.<Phase>.<Korrektur>`.

## Branding

Das bereitgestellte Original-Logo liegt unverändert unter `assets/branding/`. Es darf nicht verändert oder neu generiert werden.

## Lizenz

GNU General Public License Version 3 oder später (siehe `LICENSE`).
