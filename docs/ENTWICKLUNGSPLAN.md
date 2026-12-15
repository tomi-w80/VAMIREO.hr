# Entwicklungsplan – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Dokumentstatus | fortgeschrieben mit jeder Phase |
| Stand | 15.12.2026 |
| Aktueller Projektstatus | **Phase 6 – Qualitätssicherung und Abnahme: Teil im Repository umgesetzt als Version 0.6.0** (Skripte für Installation, Update, verschlüsselte Datensicherung, Wiederherstellung und Deinstallation; automatisierter Wiederherstellungstest mit gemessener Dauer in der CI; Abnahmeprotokoll für die Umgebung des Auftraggebers; aufbauend auf Phase 1 bis 5). Automatisierte Tests bestanden; Test-AD, SMTP-Testserver und die Kamera im Browser-Test sind **Simulationen** (siehe `TESTREPORT.md`). **Offen:** Abnahme in der Umgebung des Auftraggebers (AD, Mailserver, Terminalserver, Smartphones, Druck, Wiederherstellung mit echter Datenmenge, Last- und Penetrationstest) nach `ABNAHMEPROTOKOLL.md`, Entscheidungen in `OFFENE_ENTSCHEIDUNGEN.md`. Pflichtenheft v1.1 ist ein Entwurf zur fachlichen Freigabe. Die Anwendung ist **nicht produktionsbereit**. |

## 1. Vorgehen

- Grundlage: `PFLICHTENHEFT_VAMIREO_hr.md` (fachlich) und „Technische Anforderungen VAMIREO“ (VAMIREO.sys). Die Grundausstattung wird nicht neu geschrieben, sondern aus der aktuellen Vorlage übernommen (TA-Z01).
- Versionierung `0.<Phase>.<Korrektur>` bis zur Abnahme (TA-V01–V05).
- Jede Phase endet mit Tests, Aktualisierung von `TESTREPORT.md`, `ANFORDERUNGSMATRIX.md`, `CHANGELOG.md` und den Handbüchern. Nicht ausgeführte Tests werden nie als bestanden ausgewiesen; Test-AD und Mailpit gelten als Simulation.
- Funktionen, die noch nicht umgesetzt sind, erscheinen nicht in der Oberfläche.
- Nur fiktive Daten (Beispieldaten: `hr-cli seed-demo`).

## 2. Phasen

| Phase | Version | Inhalt | Abnahmetests (Pflichtenheft §11) | Status |
|---|---|---|---|---|
| 1 | 0.1.0 | Grundausstattung; Stammdaten, Katalog, Fälle, Fristen, Angebote dokumentieren, Quittierung am Bildschirm, Dashboard, Bereichsstatus, Jahresvorschau (nur lesend, aggregiert), Erinnerungen, CSV-Import | A01–A06, A10, A14–A16, A17 (Fristseite), A20–A23, A27, A28 (Vorschau) | **umgesetzt** |
| 2 | 0.2.0 | Termine (Ort, Dienst, Kapazität, Bündelung mehrerer Anlässe, Überschneidungen), Textvorlagen mit Variablen und Freigabe, PDF-Briefpapier, personalisierte PDFs, Einzel- und Serienversand nach Freigabe, Papierübergabe, Versandnachweis, Rückläufer als Klärfall, Änderungsmitteilungen und Absagen | A07, A08, A09, A11, A13, A17 (Termin), A25 | **umgesetzt** |
| 3 | 0.3.0 | Mobile Quittierung: QR-Code je Einladung (nicht sprechende, widerrufbare Referenz), Kamera-Scanner in der App, Gültigkeitsdauer, gesperrte Codes; Upload der arbeitgeberseitigen Vorsorgebescheinigung mit Virenprüfung | A18 (mobil), A19 (QR), A20 (Scan), A21 (Einladung), A29 | **umgesetzt** |
| 4 | 0.4.0 | Anpassbare Jahresplanung: Planstände, Vorschläge von Betriebsarzt, Arbeitsschutz und Bereichsleitung, dokumentierte Abstimmung, Freigabe, Änderungshistorie, Praxistage und Ersatztermine | A24, A25 (Planseite), A26 | **umgesetzt** |
| 5 | 0.5.0 | Berichte und Exporte (CSV/XLSX/PDF, auch Jahresplan), Auszug der Vorsorgekartei beim Ausscheiden, Export für Behörden, Lösch- und Aufbewahrungskonzept, Betroffenenrechte, anlassbezogenes Lesen für Datenschutz | A10 (Export), A12, A28 (Export) | **umgesetzt** |
| 6 | 0.6.0 | Qualitätssicherung und Abnahme in der Umgebung des Auftraggebers (reales AD, SMTP, Geräte), Last- und Wiederherstellungstests | alle | **teilweise umgesetzt**: Betriebsskripte, verschlüsselte Sicherung, automatisierter Wiederherstellungstest, Abnahmeprotokoll; Abnahme beim Auftraggeber offen |

„Später (KANN)“ laut Pflichtenheft §12, nicht Bestandteil des Erstauftrags ohne Freigabe: Mitarbeiterportal mit Rückmeldung, Kalenderintegration, HR-Stammdatenschnittstelle, weitere HR-Module.

## 3. Phase 1 – Aufgaben (Version 0.1.0)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P1-01 | Grundausstattung aus VAMIREO.recruiting 0.5.5 übernehmen, Recruiting-Fachteile entfernen, Name, Logo, App-Symbole, Navigationsfarbe | Schale, sys, Anmeldung, E-Mail, Info, PWA | erledigt |
| P1-02 | Rechtekatalog und Standardrollen nach §4; Administration ohne Quittierung | `app/authz/permissions.py` | erledigt |
| P1-03 | Datenmodell Arbeitsmedizin, Migration | `app/models/health.py` | erledigt |
| P1-04 | Fristberechnung AMR 2.1 mit Rechenweg und Klärfällen | `app/services/deadlines.py` | erledigt |
| P1-05 | Fallabgleich aus Profilen, Konflikte, Beenden statt Löschen | `app/services/cases.py` | erledigt |
| P1-06 | Katalog: Maßnahmen mit Revision und Auswirkungsprüfung, Profile mit Freigabe, Dienste mit betriebsärztlichen Konten, Standorte | API und Seiten unter „Katalog“ | erledigt |
| P1-07 | Beschäftigte, Profilzuordnung, individuelle Fälle, CSV-Import | API und Seiten unter „Vorsorge“ | erledigt |
| P1-08 | Angebote/Veranlassungen dokumentieren (einzeln und gesammelt), Rückmeldung, Storno | Fallakte, Sammelaktion | erledigt |
| P1-09 | Quittierung HR (mit Nachweis) und Betriebsarzt (eigene Fälle), Idempotenz, Berichtigung, Bescheinigungsstatus | Fallakte, Seite „Betriebsarzt“ | erledigt |
| P1-10 | Dashboard mit 30/60/90 Tagen, Arbeitslisten, Ampel | Übersicht, Vorsorgefälle | erledigt |
| P1-11 | Status für Bereichsleitungen (datensparsam) | „Status meines Bereichs“ | erledigt |
| P1-12 | Jahresvorschau je Monat und Bereich ohne Personenbezug | „Jahresvorschau“ | erledigt |
| P1-13 | Erinnerungen 90/60/30 Tage, Überfälligkeit, Wochenmail | `app/services/reminders.py` | erledigt |
| P1-14 | Beispieldaten | `hr-cli seed-demo` | erledigt |
| P1-15 | Tests (Fachtests A01–A29 soweit Phase 1, Policy-Abdeckung, Browser-Tests mit axe) | `backend/tests`, `e2e/tests` | erledigt |
| P1-16 | Dokumentation nach TA §13.2 | `docs/` | erledigt |

### 3.1 Offene Punkte der Grundausstattung

Aus dem Abgleich mit den Technischen Anforderungen (Anforderungsmatrix §3) noch offen, eingeplant wie folgt:

| Punkt | Anforderung | Phase |
|---|---|---|
| Versandprotokoll in der Oberfläche | TA-M06 | erledigt in 0.2.0 |
| E-Mail je Benachrichtigungsart in den Benutzereinstellungen | TA-M08 | erledigt in 0.2.0 |
| Virenprüfung (ClamAV) | TA-X02 | für Dokumente erledigt in 0.2.0, für Bescheinigungen in 0.3.0 (Ablage in der Datenbank, OE-07), für Logo und Profilbilder in 0.6.3 |
| Hilfe-Verweise je Seite, Administrationshandbuch nur mit Sys-Rechten | TA-H07, TA-H09 (SOLL) | erledigt in 0.6.2 |
| Bildschirmfotos per Skript | TA-H08 (SOLL) | nach fachlicher Freigabe der Oberfläche |
| Skripte für Update, Backup, Wiederherstellung, Deinstallation; Wiederherstellung getestet | TA-B05, TA-B06 | 6 |
| App-Installation auf Geräten prüfen, OWASP-ZAP-Scan | TA-W04, TA-X07 | 6 |
| Anbindung an den zentralen Anmeldedienst | TA-SSO01–SSO18 | sobald der Dienst existiert (TA-OE-11) |

## 4. Phase 2 – Aufgaben (Version 0.2.0)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P2-01 | Termine: Dienst, Ort, Standort, Kapazität, Zuordnung mehrerer Anlässe, Status je Anlass, Überschneidungen, Änderung/Absage mit Grund und Verlauf, Arbeitsliste „Termin erforderlich“ | `app/services/appointments.py`, Seite „Termine“ | erledigt |
| P2-02 | Textvorlagen für sieben Arten mit Variablen, Bedingungen, Fassungen, Freigabe (AMR-5.1-Checkliste), Vorlagen je Maßnahme/Standort, Standardtexte als Entwurf | `app/services/lettertemplates.py`, `lettertext.py`, Seite „Textvorlagen“ | erledigt |
| P2-03 | PDF-Briefpapier mit Virenprüfung (ClamAV), Formatprüfung, Gültigkeit, Layout; PDF-Erzeugung DIN 5008 | `app/services/pdfletter.py`, `clamav.py`, Seite „Briefpapier“ | erledigt |
| P2-04 | Schreiben: Vorschlagsliste, Entwürfe je Person und Art, Prüfung, Freigabe mit Einfrieren, E-Mail mit Anhang, Serienversand, Sammeldruck, Papierübergabe, Angebotsnachweis | `app/services/letters.py`, Seiten „Schreiben“ | erledigt |
| P2-05 | Versandklärung, erneuter Versand, Rückläufer (Angebotsnachweis zurücknehmen), Storno | wie P2-04 | erledigt |
| P2-06 | Änderungsmitteilungen und Absagen nach Terminänderung | wie P2-01/P2-04 | erledigt |
| P2-07 | Versandprotokoll (TA-M06), E-Mail je Benachrichtigungsart (TA-M08), Anschrift des Unternehmens (TA-O01) | sys → E-Mail-Versand, Benutzereinstellungen, sys → Organisation | erledigt |
| P2-08 | Tests (A07, A08, A09, A11, A13, A17, A25, Virenprüfung, Rechte), Browser-Test mit axe, Dokumentation | `backend/tests`, `e2e/tests/vorsorgeschreiben.spec.ts`, `docs/` | erledigt |

## 5. Phase 3 – Aufgaben (Version 0.3.0)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P3-01 | QR-Code je freigegebenem Schreiben: zufällige Kennung, nur Prüfwert gespeichert, Gültigkeit (Termin + Tage, einstellbar), Sperre bei Storno/Ersatz/Rückkehr in den Entwurf und von Hand; Variable `{{einladung.qr_code}}`, Lage im Briefpapier, Vorschau-Code | `app/services/qrcodes.py`, `pdfletter.py`, Schreiben-Ansicht, sys → Einstellungen | erledigt |
| P3-02 | Mobile Quittierung: QR-Auflösung nur für zuständige Betriebsärzte, Referenzsuche, eigene Terminliste, Auswahl je Anlass, alles oder nichts, keine Erfolgsmeldung ohne Speicherung | `app/api/internal/physician.py`, Seiten unter `/betriebsarzt/mobil` | erledigt |
| P3-03 | Kamera-Scanner im Browser (BarcodeDetector bzw. jsQR), keine gespeicherten Bilder; Kamera nur für die eigene Anwendung freigegeben | `frontend/src/pages/hr/mobile/`, Nginx `Permissions-Policy` | erledigt |
| P3-04 | Schutz gegen Doppelabschluss bei wiederholtem Scan (gleicher Tag, gleiche Angaben) zusätzlich zum Idempotenzschlüssel | `app/services/completions.py` | erledigt |
| P3-05 | Upload der arbeitgeberseitigen Bescheinigung (PDF, JPEG, PNG) mit Virenprüfung und EXIF-Entfernung durch Personalabteilung und Betriebsarzt; protokollierter Abruf; Fehlablage entfernen | `app/services/certificates.py`, Fallakte, mobile Ansicht | erledigt |
| P3-06 | Tests (A18–A21, A29, Bescheinigungen, Rechte, Policy-Abdeckung), Browser-Test mit simulierter Kamera und axe, Dokumentation | `backend/tests/api/test_mobile.py`, `e2e/tests/vorsorgemobil.spec.ts`, `docs/` | erledigt |

Nicht in 0.3.0: Test mit echten Smartphones und gedruckten Schreiben (Phase 6), Auszug bzw. Export der Bescheinigungen (Phase 5), Aufbewahrungsfristen (OE-05).

## 6. Phase 4 – Aufgaben (Version 0.4.0)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P4-01 | Datenmodell Jahresplan, Planeinträge, Vorschläge, Abstimmungen, Änderungshistorie; Rechte `plan.*` und Ergänzung der Standardrollen | `app/models/planning.py`, Migration `0004`, `app/authz/permissions.py` | erledigt |
| P4-02 | Planstände und abgeleiteter Status; wesentliche Änderung mit Vorschlag des Systems und Entscheidung der Personalabteilung; Freigabe nur nach beiden Zustimmungen, Vier-Augen-Prinzip | `app/services/planning.py` | erledigt |
| P4-03 | Praxistage, Serien, Zeitfenster, Ersatztermine, Aufteilen, Zusammenfassen, Entfall; Termine aus dem Plan über den Termindienst (Änderungsmitteilung, Absage) | `app/services/planning.py`, `app/api/internal/planning.py` | erledigt |
| P4-04 | Vorschläge von Betriebsarzt, Arbeitsschutz, Bereichsleitung (Geltungsbereich), Entscheidung durch HR | ebd. | erledigt |
| P4-05 | Aggregierte Auswertung: Fälligkeit, Abdeckung, Termine, Kapazität, Durchführung je Monat; Lücken, Kapazitätsengpässe, Termine nach Fälligkeit, Überschneidungen; Zeitfenster-Vorschlag | `planning.analyse` | erledigt |
| P4-06 | Oberfläche Jahresplanung mit Listen-, Monats- und Quartalsansicht, Abstimmung, Vorschlägen, Historie; Navigation „Planung“ | `frontend/src/pages/hr/plan/` | erledigt |
| P4-07 | Tests A24–A26, Rechte und Geltungsbereiche, Browser-Test mit axe, Dokumentation | `backend/tests/api/test_planning.py`, `e2e/tests/vorsorgeplanung.spec.ts`, `docs/` | erledigt |

## 7. Phase 5 – Aufgaben (Version 0.5.0)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P5-01 | Datenmodell Fristen, Löschsperren, Auszugsnachweise, Prüfeinsichten, Löschprotokoll; eingefrorener Planstand; neun neue Rechte und Ergänzung der Standardrollen | `app/models/privacy.py`, Migration `0005`, `app/authz/permissions.py` | erledigt |
| P5-02 | Gemeinsames Dokumentmodell und Export als CSV, XLSX, PDF mit Formelschutz | `app/services/tabular.py` | erledigt |
| P5-03 | Berichte im Geltungsbereich, protokollierter Download; Bereichsübersicht ohne Namen | `app/services/reports.py`, `app/api/internal/reports.py` | erledigt |
| P5-04 | Export des Jahresplans (freigegebener und aktueller Stand) | `app/services/plan_export.py` | erledigt |
| P5-05 | Auszug, Verzicht, Behördenexport | `app/services/records.py` | erledigt |
| P5-06 | Fristen mit Vier-Augen-Freigabe, Löschprüfung, Löschung, Löschsperren, tägliche Anwendung, Löschjournal, CLI | `app/services/retention.py`, `app/cli.py`, `compose.yaml` | erledigt |
| P5-07 | Prüfeinsicht des Datenschutzes mit Protokoll | `app/api/internal/privacy.py` | erledigt |
| P5-08 | Oberfläche Auswertungen, Planexport, Auszug, Aufbewahrung, Löschprüfung, Prüfeinsicht; Navigationsgruppe „Auswertung und Datenschutz“ | `frontend/src/pages/hr/privacy/` | erledigt |
| P5-09 | Tests A10 (Export), A12, A28, Rechte, Formate, Browser-Test mit axe, Dokumentation | `backend/tests/api/test_privacy.py`, `e2e/tests/vorsorgeverwaltung-datenschutz.spec.ts`, `docs/` | erledigt |

## 8. Phase 6 – Aufgaben (Version 0.6.0)

| ID | Aufgabe | Ergebnis | Status |
|---|---|---|---|
| P6-01 | Verschlüsselung der Datensicherung (AES-256-GCM, Datenstrom, Manipulations- und Abschneideerkennung), Löschjournal sichern und vereinigen | `app/services/backup_crypto.py`, `hr-cli backup-encrypt`, `backup-decrypt`, `journal-export`, `journal-import` | erledigt |
| P6-02 | Werkzeugdienst ohne Netz, eigenes Secret `backup_key` | `compose.yaml` (`backup-tool`, Profil `tools`), `scripts/generate-secrets.sh` | erledigt |
| P6-03 | Skripte für Installation, Update, Sicherung, Wiederherstellung, Deinstallation (TA-B05) | `scripts/install.sh`, `update.sh`, `backup.sh`, `restore.sh`, `uninstall.sh`, `scripts/lib/common.sh` | erledigt |
| P6-04 | Wiederherstellungstest mit Dauer (TA-B06): Manipulation, Datenbankverlust bei erhaltenem Journal, Totalverlust; in der CI | `scripts/check-restore.sh`, `.github/workflows/ci.yml` | erledigt |
| P6-05 | Dokumentation Installation, Betrieb, Datenschutz; Abnahmeprotokoll für die Umgebung des Auftraggebers | `docs/INSTALLATION.md`, `ADMINISTRATION.md` §15, `ABNAHMEPROTOKOLL.md` | erledigt |
| P6-06 | Abnahme in der Umgebung des Auftraggebers: AD, Kerberos, Mailserver, Terminalserver, Smartphones, Druck, Wiederherstellung mit echter Datenmenge, Lasttest nach Mengengerüst, OWASP ZAP | `ABNAHMEPROTOKOLL.md` | offen (Auftraggeber) |

## 9. Voraussetzungen vor Produktivbetrieb

Siehe `OFFENE_ENTSCHEIDUNGEN.md` und Pflichtenheft §12: tatsächliche Tätigkeitsprofile und Gefährdungsbeurteilungen, Vorsorgekatalog und Fristen mit Betriebsarzt und Arbeitsschutz, konkrete Rechte, Versandweg und Briefpapier, Prüfung und Freigabe der Textvorlagen, Aufbewahrungs- und Löschfristen, Importquelle und führende Personal-ID, Zugang externer Betriebsärzte, mobile Bereitstellung, Datenschutz-Folgenabschätzung.
