# VAMIREO.hr

Personalanwendung für die Lebenshilfe Harzkreis-Quedlinburg gGmbH – eine eigenständige, selbst gehostete Docker-Webanwendung der VAMIREO-Familie. Erstes Modul: **Arbeitsmedizinische Vorsorge und Gesundheitsangebote** (Pflichtenheft v1.1). Die Anwendung führt eine organisatorische Vorsorgekartei: Sie berechnet Fristen, erinnert, dokumentiert Angebote, Veranlassungen und Durchführungen. Sie speichert keine Diagnosen oder Befunde und trifft keine Entscheidungen.

> **Version 0.6.0 – Phase 6 (Betrieb und Abnahmevorbereitung).**
> Umgesetzt sind Phase 1 bis 5 (Vorsorgekartei mit Fristberechnung nach AMR 2.1, Termine und Schreiben, mobile Quittierung per QR-Code, Bescheinigungen, Jahresplanung, Berichte, Exporte und Löschkonzept) und die Grundausstattung nach den Technischen Anforderungen VAMIREO. Phase 6 ergänzt Skripte für Installation, Update, verschlüsselte Datensicherung, Wiederherstellung und Deinstallation sowie einen automatisierten Wiederherstellungstest. Offen ist die Abnahme in der Umgebung des Auftraggebers ([Abnahmeprotokoll](docs/ABNAHMEPROTOKOLL.md)).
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
| [Installation](docs/INSTALLATION.md) | Voraussetzungen, Installation, Datensicherung, Wiederherstellung, Update, Deinstallation |
| [Administration](docs/ADMINISTRATION.md) | Benutzer, Rollen, Organisation, AD, E-Mail, Vorlagen, Einstellungen, Audit |
| [Benutzerhandbuch](docs/BENUTZERHANDBUCH.md) | Bedienung für Personalabteilung, Betriebsarzt, Bereichsleitungen |
| [Entwicklungsplan](docs/ENTWICKLUNGSPLAN.md) | Phasen und Aufgaben |
| [Offene Entscheidungen](docs/OFFENE_ENTSCHEIDUNGEN.md) | Vom Auftraggeber zu klärende Punkte |
| [Anforderungsmatrix](docs/ANFORDERUNGSMATRIX.md) | Anforderungen → Umsetzung → Tests |
| [Testplan](docs/TESTPLAN.md) / [Testreport](docs/TESTREPORT.md) | Teststrategie und Ergebnisse |
| [Abnahmeprotokoll](docs/ABNAHMEPROTOKOLL.md) | Prüfungen in der Umgebung des Auftraggebers (Vorlage) |
| [Changelog](CHANGELOG.md) | Änderungen je Version |

## Technologie-Stack

React + TypeScript · FastAPI (Python) · PostgreSQL · Celery + Redis · Nginx · Docker Compose · LDAP/Active Directory · Kerberos · SMTP · Playwright.

## Schnellstart (Testinstallation)

```bash
scripts/install.sh --test --demo
```

Erzeugt Secrets und `.env`, baut und startet alle Dienste, fragt Vor- und Nachname und Passwort des ersten Administrators ab und legt fiktive Demodaten an. Danach unter `http://<server>:8481/app/` anmelden. `--test` richtet eine Testinstallation ohne TLS ein – nie mit echten Daten. Für den Betrieb hinter einem Reverse-Proxy mit HTTPS, Datensicherung und Updates siehe [Installation](docs/INSTALLATION.md).

## Versionierung

Die Versionsnummer steht in `VERSION`. Vor 1.0.0 gilt: `0.<Phase>.<Korrektur>`.

## Branding

Das bereitgestellte Original-Logo liegt unverändert unter `assets/branding/`. Es darf nicht verändert oder neu generiert werden.

## Lizenz

GNU General Public License Version 3 oder später (siehe `LICENSE`).
