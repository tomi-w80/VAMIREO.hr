# Anforderungsmatrix – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Dokumentstatus | fortgeschrieben mit jeder Phase |
| Stand | 15.12.2026 |
| Implementierungsstand | Version 0.5.0 (Phase 5). Ergebnisse und Simulationskennzeichnung: `TESTREPORT.md`. **Nicht produktionsbereit.** |
| Grundlagen | Pflichtenheft v1.1 (fachlich), Technische Anforderungen VAMIREO 1.3 (Repository VAMIREO.sys, technisch) |

## Lesehilfe

- **Status:** offen · umgesetzt (ohne vollständigen automatisierten Nachweis) · getestet · getestet (Simulation) · teilweise · Abweichung. „Getestet (Simulation)“ heißt: automatisiert gegen Samba-Test-AD oder SMTP-Testserver; der Nachweis beim Auftraggeber steht aus.
- **Aufgabe:** siehe `ENTWICKLUNGSPLAN.md`. **Tests:** siehe `TESTPLAN.md`.
- Grundausstattung, die unverändert aus VAMIREO.recruiting 0.5.5 übernommen wurde (TA-Z01), ist hier mit dem Test in VAMIREO.hr belegt, nicht mit dem Nachweis aus recruiting.

## 1. Fachliche Anforderungen (Pflichtenheft)

| Abschnitt | Anforderung | Aufgabe | Status |
|---|---|---|---|
| §3.1 | Beschäftigte mit Organisationseinheit, Standort, Beginn/Ende, Status; CSV-Import mit Vorschau | P1-07 | getestet |
| §3.2 | Organisationseinheiten und Tätigkeitsprofile mit Maßnahmen, Freigabe, Zuordnung mit Gültigkeit | P1-06, P1-07 | getestet |
| §3.3 | Maßnahmenkatalog mit Art, Fristen, Rechtsgrundlage, Revision, Auswirkungsprüfung | P1-06 | getestet |
| §3.4 | Ein Fall je Person und Anlass; individuelle Fälle mit Begründung | P1-05 | getestet |
| §4 | Rollen Personalabteilung, Betriebsarzt, Bereichsleitung, Interner Arbeitsschutz, Datenschutz, Orga-Administrator; Quittierung nur HR und Betriebsarzt | P1-02 | getestet (Rechte „Datenschutz: anlassbezogen protokolliert lesen“ umgesetzt als Leserecht mit Zugriffsprotokoll) |
| §5.1 | Fristregeln AMR 2.1, Klärfälle, ärztliche Folgefrist | P1-04 | getestet |
| §5.2 | Beispiel Bildschirmtätigkeit | P1-04 | getestet |
| §6 | Dashboard der Personalabteilung (30/60/90 Tage, Überfällige, Klärfälle, Arbeitslisten) | P1-10 | getestet |
| §7 | Terminverwaltung (Dienst, Ort, Kapazität, Bündelung, Überschneidungen, Status je Anlass, Änderung mit Grund) und Einladungsworkflow (Vorschlagsliste, Auswahl, Entwurf, Freigabe) | P2-01, P2-04 | getestet |
| §7 | Änderungsmitteilungen und Absagen nach Terminänderung | P2-06 | getestet |
| §7 | Angebote und Veranlassungen dokumentieren, Rückmeldung, Storno | P1-08 | getestet |
| §7 | Erinnerungen 90/60/30 Tage, Überfälligkeit, Wochenübersicht | P1-13 | umgesetzt |
| §7.1 | Anpassbare, freigegebene Jahresplanung: Planstände, Praxistage, Serien, Zeitfenster, Ersatztermine, Aufteilen/Zusammenfassen, Abstimmung mit Betriebsarzt und Arbeitsschutz, Freigabe, Änderungshistorie, Vorschläge, Fälligkeit/Plan/Durchführung getrennt, Konflikte; Jahresvorschau | P4-01 bis P4-07, P1-12 | getestet; Abdeckungsregel fachlich zu bestätigen (OE-24) |
| §7.1 | Export des Jahresplans (PDF/CSV/XLSX) | P5-04 | getestet (freigegebener Stand für Betriebsarzt und Arbeitsschutz, aktueller Stand nur Personalabteilung, ohne Personenbezug; API und Browser) |
| §7.2 | Mobile Quittierung per QR-Code | Phase 3 | getestet (API; Browser mit simulierter Kamera); Scan mit echten Smartphones offen (Phase 6) |
| §8.1 | PDF-Briefpapier je Organisationseinheit/Standort, Layout, Virenprüfung | P2-03 | getestet |
| §8.2 | Textvorlagen mit Variablen, Fassungen, Freigabe, AMR-5.1-Checkliste | P2-02 | getestet |
| §8.3 | Einzel- und Serienversand nur nach Freigabe, Papierübergabe, Versandnachweis, Rückläufer | P2-04, P2-05 | getestet (E-Mail gegen SMTP-Testserver: Simulation) |
| §8.4 | Standardtexte für sieben Arten | P2-02 | umgesetzt als Entwurf; Inhalt durch Auftraggeber zu prüfen (OE-18) |
| §9 | Vorsorgekartei ohne medizinische Inhalte, Historie, Berichtigung als neuer Eintrag | P1-03, P1-09 | getestet |
| §9 | Upload von Vorsorgebescheinigungen | Phase 3 | getestet (Virenprüfung, EXIF-Entfernung, Rechte, Fehlablage entfernen); Aufbewahrungsfrist offen (OE-05) |
| §9 | Löschkonzept, Auszug bei Ausscheiden | P5-05, P5-06 | getestet (Fristen mit Vier-Augen-Freigabe, Löschprüfung, Löschsperre, Löschung mit Protokoll ohne Personenbezug, Löschjournal, tägliche Anwendung nur freigegebener Fristen, Auszug, Verzicht, Behördenexport); konkrete Fristen offen (OE-05) |
| §9/§4 | Datenschutz: anlassbezogen protokolliert lesen | P5-07 | getestet (Prüfeinsicht über Personalnummer mit Anlass, Protokoll ohne Namen, keine Fall-Listen) |
| §10 | Berichte und Exporte | P5-02, P5-03 | getestet (CSV, XLSX, PDF; Geltungsbereich; Download protokolliert; Formelschutz; keine Rückmeldungen in Berichten) |
| §6/§4 | Status des eigenen Bereichs für Bereichsleitungen, datensparsam | P1-11 | getestet |

## 2. Abnahmekriterien (Pflichtenheft §11)

| Nr. | Kurzbeschreibung | Status |
|---|---|---|
| A01 | Ein Fall je Anlass, strengere Frist | getestet |
| A02 | Neueinstellung Bildschirmarbeit | getestet |
| A03 | Abgelehntes Angebot, Folgeangebot | getestet |
| A04 | Einladung ist keine Teilnahme | getestet |
| A05 | Kürzere ärztliche Folgefrist | getestet |
| A06 | Profilwechsel | getestet |
| A07 | Serienversand mit fünf PDFs | getestet (Simulation SMTP) |
| A08 | Fehlende Pflichtvariable blockiert Versand | getestet |
| A09 | Fehlgeschlagener Versand, Rückläufer | getestet (Simulation SMTP) |
| A10 | Bereichsleitung ohne fremden Bereich und Ablehnungen | getestet (Oberfläche, API und Exporte: nur Bereichsübersicht des eigenen Bereichs, ohne Namen und Rückmeldungen) |
| A11 | Historisches PDF bleibt unverändert | getestet; nach Ablauf einer freigegebenen Frist wird der Inhalt entfernt (getestet), Fristdauer offen (OE-05) |
| A12 | Beschäftigung endet | getestet (Fälle beendet, Auszug, Prüfung nachgehender Vorsorge, Löschprozess) |
| A13 | Zwei Anlässe in einem Termin | getestet |
| A14 | Unbekannte Historie → Klärfall | getestet |
| A15 | Individuelles Anliegen ohne Profil | getestet |
| A16 | Administrator ohne HR-Rolle ohne Zugriff | getestet |
| A17 | Abgesagte Pflichtvorsorge bleibt sichtbar | getestet |
| A18 | Betriebsarzt scannt gültigen QR-Code und bestätigt einen Anlass | getestet (Kamera im Browser-Test: Simulation) |
| A19 | QR-Code ohne Anmeldung, durch fremde Praxis oder unberechtigte Rolle | getestet |
| A20 | Mehrfacher Scan oder Verbindungsabbruch: kein Doppelabschluss | getestet |
| A21 | Drei Anlässe, zwei durchgeführt | getestet |
| A22 | Andere Rollen können nicht quittieren | getestet (Oberfläche, API; der Import enthält keine Quittierung) |
| A23 | HR-Nachweis und Berichtigung mit Verlauf | getestet |
| A24 | Abgestimmte und freigegebene Jahresplanung | getestet (API und Browser) |
| A25 | Termin hinter gesetzlicher Fälligkeit | getestet (Einzeltermine und Jahresplanung) |
| A26 | Neueinstellung nach Freigabe der Planung | getestet |
| A27 | Quittierung ohne Bescheinigung | getestet |
| A28 | Export Jahresplan für Arbeitsschutz | getestet (API und Browser) |
| A29 | QR-Code ersetzt oder widerrufen | getestet |

## 3. Technische Anforderungen VAMIREO (Fassung 1.3)

### 3.1 Grundsätze (TA-G)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-G01 | umgesetzt | Docker Compose, keine Cloud-Dienste |
| TA-G02 | getestet | E2E: Anmeldeseite lädt nichts Externes |
| TA-G03 | umgesetzt | eigenes Repository, eigene Datenbank |
| TA-G04 | umgesetzt | Compose-Projekt `vamireo-hr`, Port frei wählbar; Parallelbetriebstest in der CI, lokal nicht ausgeführt |
| TA-G05 | umgesetzt | |
| TA-G06 | getestet | `test_core.py::test_berlin_time_dst` |
| TA-G07 | getestet | Fallausgaben ohne medizinische Inhalte; Audit ohne Personendaten |
| TA-G08 | getestet | axe hell und dunkel (Ausschnitt der Seiten, siehe Testreport) |
| TA-G09 | umgesetzt | Phasen 2–5 sind in der Oberfläche nicht sichtbar |
| TA-G10 | getestet | `test_no_secrets_in_me_response`, `test_ldap_config_never_returns_secret`, `test_smtp_admin_never_returns_password` |
| TA-G11 | umgesetzt | `LICENSE` (GPL-3.0-or-later) |

### 3.2 Betrieb (TA-B)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-B01–B04 | umgesetzt | Compose-Datei, `.env.example`, `scripts/generate-secrets.sh`, Health-Endpunkte |
| TA-B05 | umgesetzt, getestet | `scripts/install.sh`, `update.sh` (mit Sicherung und Migration), `backup.sh`, `restore.sh`, `uninstall.sh`; dokumentiert in `INSTALLATION.md` §3, §7–§9. Installation, Update, Sicherung, Wiederherstellung und Deinstallation in einer Testumgebung ausgeführt (`TESTREPORT.md` §2.3); in der Umgebung des Auftraggebers ausstehend |
| TA-B06 | umgesetzt, getestet | Sicherungen AES-256-GCM-verschlüsselt (`backup_crypto.py`, `tests/unit/test_backup.py`); Wiederherstellung mit gemessener Dauer automatisiert getestet (`scripts/check-restore.sh`, zwei Schadensfälle, Datenvergleich aller Tabellen; in der CI bei jedem Commit). Messung mit echter Datenmenge auf der Zielhardware bei der Abnahme |
| TA-B07 | umgesetzt | Trivy-Scan in der CI; lokal nicht ausgeführt |
| TA-B08 | getestet | `test_secret_roundtrip_and_context_binding` |

### 3.3 Versionierung (TA-V)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-V01, TA-V02 | getestet | `VERSION` 0.6.1, `info.test.ts`, `test_real_changelog_contains_running_version` |
| TA-V03, TA-V04 | umgesetzt | Arbeitszweig `claude/laughing-feynman-1agkag`; Übernahme nach `main` mit Pull Request tomi-w80/VAMIREO.hr#1 nach vollständig grüner CI (Branch- und Pull-Request-Lauf); Tag `v0.6.1` auf dem Merge-Commit `58dd776`, GitHub-Release als Vorabversion (nicht produktionsbereit) |
| TA-V05 | eingehalten | nicht produktionsbereit |

### 3.4 Oberfläche (TA-K, TA-N, TA-F, TA-Q, TA-D, TA-S)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-K01–K06 | getestet | E2E Kopfzeile, Benutzermenü, Profilbild |
| TA-N01–N05 | getestet | E2E Navigation (Reiter hr \| sys, Klappgruppen, nur berechtigte Punkte) |
| TA-N06 | getestet | `nav.test.ts` |
| TA-F01–F04 | getestet | Farbe Pflaume `#3b2455`, `contrast.test.ts`, Architektur §7 |
| TA-Q01–Q04 | umgesetzt | Linkliste unter sys → Einstellungen |
| TA-D01–D03 | getestet | Designwechsel im E2E, dunkler Modus mit axe; Touch-Größen nicht automatisiert geprüft |
| TA-S01 | getestet | E2E: Info auch ohne Sys-Rechte |
| TA-S02, TA-S03 | getestet | `test_admin_endpoints_require_system_permissions`, Audit-Tests |
| §5.1 Gliederung | getestet | E2E und `nav.test.ts` |

### 3.5 Organisation (TA-O)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-O01–O05 | getestet | `test_settings_and_custom_logo`, E2E Logo unter Organisation; Name und Anschrift des Unternehmens unter sys → Organisation (Rücksendeangabe der Schreiben) |
| TA-O06 | offen | KANN; vom Pflichtenheft nicht verlangt |

### 3.6 Anmeldung und Rechte (TA-A, TA-L, TA-P, TA-R, TA-SSO, TA-I)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-A01–A05 | getestet (Simulation für AD) | `test_ldap.py`, `test_admin.py` |
| TA-L01–L09 | getestet (Simulation) | `test_ldap.py` (19 Fälle), `test_ldap_tls.py` |
| TA-P01–P07 | getestet | `test_auth_local.py`, `test_admin.py`, E2E Zwei-Faktor |
| TA-R01–R04 | getestet | Cookie-Flags, CSRF, Sperre, Policy-Abdeckung, Audit |
| TA-SSO01–SSO18 | Abweichung | zentraler Anmeldedienst existiert noch nicht (Architektur §9) |
| TA-SSO19–SSO26 | getestet (Simulation) | `test_kerberos.py` (14 Fälle), E2E ohne Einrichtung unsichtbar; Test mit Windows-Browser ausstehend |
| TA-SSO27 | umgesetzt | Administrationshandbuch §5.1 |
| TA-I01, TA-I02 | getestet | E2E Profilbild |

### 3.7 E-Mail und Benachrichtigungen (TA-M, TA-BN)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-M01–M05 | getestet (Simulation) | `test_mail.py` |
| TA-M06 | getestet | Versandprotokoll unter sys → Anbindungen → E-Mail-Versand; Schreiben an Beschäftigte maskiert (`test_mail_log_masks_letters_for_admins`) |
| TA-M07 | getestet | `test_release_notes.py` |
| TA-M08 | getestet | E-Mail je Benachrichtigungsart in den Benutzereinstellungen (derzeit „Versandfehler bei Schreiben“, `test_notification_mail_preference`); die Wochenübersicht bleibt zentral abschaltbar |
| TA-M09 | eingehalten | Simulation im Testreport gekennzeichnet |
| TA-M10 | entfällt | kein IMAP-Empfang verlangt |
| TA-BN01–BN04 | umgesetzt | Glocke, datensparsame Texte, Aufbewahrung 90 Tage, kein Web-Push |

### 3.8 Info, Changelog, Handbuch (TA-SI, TA-C, TA-H)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-SI01, TA-SI02 | getestet | `test_system_info_shows_version_without_secrets`, `info.test.ts` |
| TA-C01–C03 | getestet | `info.test.ts`, `test_changelog_sections_and_plain_text` |
| TA-H01–H06 | getestet | E2E Handbuchsuche, Sprung, Druckansicht |
| TA-H07 | getestet | 0.6.2: „?“ in der Kopfzeile führt zum Handbuchabschnitt der Seite; Zuordnung `frontend/src/pages/info/help.ts`; `help.test.ts` prüft, dass alle Verweise auf existierende Abschnitte zeigen und jede Route einen Verweis hat; Browser-Tests `vorsorge.spec.ts`, `sys-grundausstattung.spec.ts` |
| TA-H08 | offen | SOLL: keine Bildschirmfotos im Handbuch |
| TA-H09 | getestet | 0.6.2: Reiter, Suche, Direktaufruf und Hilfe-Verweise des Administrationshandbuchs nur mit Sys-Rechten (`hasSysRights`); `help.test.ts`, Browser-Test als Betriebsarzt in `vorsorge.spec.ts` |

### 3.9 App (TA-W)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-W01–W03 | getestet | E2E Manifest (Themenfarbe), Service Worker ohne API, Offline-Seite |
| TA-W04 | offen | manueller Test auf Geräten ausstehend |
| TA-W05 | umgesetzt | gleiche Sitzung |
| TA-W06 | entfällt | keine Offline-Erfassung verlangt |
| TA-W07 | getestet | Kamera nur nach ausdrücklicher Aktion („QR-Code scannen“), Freigabe durch den Browser, Kamera wird beim Verlassen freigegeben; QR-Erkennung mit `jsQR` im eigenen Bundle bzw. der Browser-Erkennung, nichts aus dem Netz (E2E `vorsorgemobil.spec.ts` prüft „keine externen Anfragen“; Kamera simuliert) |

### 3.10 Sicherheit und Qualität (TA-X, TA-T, TA-Z)

| ID | Status | Nachweis / Bemerkung |
|---|---|---|
| TA-X01 | umgesetzt | Header im Proxy (`deploy/nginx/hr.conf.template`) |
| TA-X02 | getestet | 0.6.3: alle Uploads (PDF-Briefpapier, Vorsorgebescheinigungen, Logo, Profilbilder) mit Größenbegrenzung, Virenprüfung vor der Typprüfung nach Inhalt, fail closed; bei Befund verworfen und protokolliert statt Quarantäne-Ablage (Architektur §9) – `test_letterheads.py`, `test_mobile.py`, `test_image_uploads.py` |
| TA-X03 | umgesetzt | `app/services/richtext.py` |
| TA-X04 | getestet | `test_audit_chain_and_immutability`, `test_audit_tampering_detected` |
| TA-X05 | umgesetzt | `app/core/logging.py` |
| TA-X06 | teilweise | `DATENSCHUTZ.md` mit Löschkonzept (Entwurf); Fristen und Datenschutz-Folgenabschätzung durch den Auftraggeber offen |
| TA-X07 | offen | vor der Freigabe |
| TA-T01 | umgesetzt | CI-Jobs backend, frontend, e2e, images; lokale Ergebnisse im Testreport |
| TA-T02 | getestet | Testplan §5 |
| TA-T03 | eingehalten | |
| TA-Z01 | eingehalten | Grundausstattung aus VAMIREO.recruiting 0.5.5 |
