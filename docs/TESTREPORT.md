# Testreport – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.5.0 (Phase 5) |
| Stand | 15.12.2026 |
| Testplan | `TESTPLAN.md` |
| Gesamtbewertung | Alle ausgeführten automatisierten Tests bestanden. **Nicht produktionsbereit:** Phase 6 steht aus, die Aufbewahrungsfristen sind nicht freigegeben (OE-05), der Nachweis in der Umgebung des Auftraggebers fehlt. |

## 1. Ausführungsumgebung

Die Tests liefen am 15.12.2026 in einer Entwicklungsumgebung (Linux-Container), nicht in der Umgebung des Auftraggebers.

| Komponente | Version / Hinweis |
|---|---|
| Python | 3.12.3 |
| PostgreSQL | **16.15** (lokal); vorgesehen und in der CI eingesetzt ist 17. Abweichung nur in diesem Lauf. |
| Redis | 7.0.15 |
| ClamAV | 1.4 im Container `clamav/clamav:1.4` (lokal und in der CI); Prüfung mit der EICAR-Testdatei |
| Test-AD | Samba 4.19.5 als AD und Kerberos-KDC im Container `vamireo-hr-test-ad` – **Simulation** |
| SMTP | lokaler Testserver (`tests/smtp_server.py`) mit eigener Test-CA – **Simulation** |
| Browser | Chromium (Chrome for Testing 158), Playwright 1.63.0, @axe-core/playwright 4.14.1 |
| Kamera | Chromium-Testkamera (`--use-file-for-fake-video-capture`) mit einem Testbild des Vorschau-QR-Codes aus `e2e/support/fake-camera.ts` – **Simulation**; kein echtes Smartphone, kein gedrucktes Schreiben |
| E2E-Stack | Backend (uvicorn) und Celery-Worker mit Beat direkt auf dem Host, davor der Proxy-Container `nginx:1.30-alpine` mit der Konfiguration aus `deploy/nginx` und dem gebauten Frontend. Die Anwendungs-Images wurden lokal **nicht** gebaut, weil die Paketquellen für den Image-Bau in dieser Umgebung gesperrt sind. Der vollständige Compose-Stack läuft in der CI. |

## 2. Ergebnisse

| Prüfung | Ergebnis |
|---|---|
| Backend Lint (`ruff check`, `ruff format --check`) | bestanden |
| Backend Typprüfung (`mypy app`, 118 Dateien) | bestanden |
| Backend-Tests (pytest, `HR_TEST_REQUIRE_LDAP=1`, `HR_TEST_REQUIRE_CLAMAV=1`) | **208 bestanden**, 0 fehlgeschlagen, 0 übersprungen |
| davon LDAP und Windows-Anmeldung gegen das Test-AD | 33 bestanden – **Simulation** |
| davon SMTP gegen den Testserver | 13 bestanden (9 Grundausstattung, 4 Schreiben) – **Simulation** |
| davon Virenprüfung gegen ClamAV | 4 Briefpapier-Tests und 5 Bescheinigungs-Tests bestanden (EICAR wird abgewiesen und nicht gespeichert; Scanner nicht erreichbar → Upload abgelehnt) |
| Frontend Lint (ESLint, Prettier), Typprüfung (tsc), Build | bestanden |
| Frontend-Tests (Vitest) | **20 bestanden** in 5 Dateien (inkl. 3 Kontrasttests der Navigationsfarbe, Sichtbarkeit der Menüpunkte je Recht, Erkennung von QR-Inhalten) |
| End-to-End (Playwright, Chromium) | **13 bestanden**, 0 fehlgeschlagen |
| Barrierefreiheit (axe, WCAG 2.2 AA) | 38 Seitenzustände im hellen und 10 im dunklen Modus ohne Befund (davon 6 im Smartphone-Format 390 × 844) |
| `npm audit --omit=dev --audit-level=high` | 0 Schwachstellen |
| `pip-audit` | keine bekannten Schwachstellen |
| Image-Bau und Trivy-Scan | **nicht ausgeführt** (lokal; Teil der CI) |
| Parallelbetrieb (`scripts/check-parallel.sh`) | **nicht ausgeführt** (lokal; Teil der CI) |
| Nginx-Konfiguration (`nginx -t` mit der Vorlage) | bestanden |

### 2.1 Backend-Tests je Datei

| Datei | Tests | Ergebnis |
|---|---|---|
| `tests/unit/test_core.py` | 11 | bestanden |
| `tests/unit/test_deadlines.py` | 13 | bestanden |
| `tests/unit/test_kerberos_keytab.py` | 4 | bestanden |
| `tests/unit/test_ldap_tls.py` | 2 | bestanden |
| `tests/unit/test_lettertext.py` | 4 | bestanden |
| `tests/api/test_admin.py` | 18 | bestanden |
| `tests/api/test_auth_local.py` | 12 | bestanden |
| `tests/api/test_authorization.py` | 10 | bestanden |
| `tests/api/test_cases.py` | 21 | bestanden |
| `tests/api/test_letterheads.py` | 4 | bestanden (ClamAV) |
| `tests/api/test_letters.py` | 14 | bestanden (4 davon mit SMTP-Testserver: Simulation) |
| `tests/api/test_mail.py` | 9 | bestanden (Simulation) |
| `tests/api/test_mobile.py` | 15 | bestanden (5 davon mit ClamAV) |
| `tests/api/test_planning.py` | 10 | bestanden |
| `tests/api/test_policy_coverage.py` | 7 | bestanden |
| `tests/api/test_privacy.py` | 11 | bestanden |
| `tests/api/test_release_notes.py` | 7 | bestanden |
| `tests/api/test_smoke.py` | 3 | bestanden |
| `tests/ldap/test_ldap.py` | 19 | bestanden (Simulation) |
| `tests/ldap/test_kerberos.py` | 14 | bestanden (Simulation) |

### 2.2 Browser-Tests

| Test | Ergebnis |
|---|---|
| Anmeldeseite zeigt das Original-Logo unverändert und lädt nichts Externes | bestanden |
| Falsche Anmeldedaten: neutrale Meldung | bestanden |
| Administrator: Pflicht zur Zwei-Faktor-Anmeldung, danach Administration ohne Zugriff auf die Vorsorgekartei (A16) | bestanden |
| Benutzer anlegen, Rolle mit Begründung zuweisen, Erstanmeldung mit Passwortwechsel | bestanden |
| Kopfzeile: Benutzereinstellungen mit Profilbild, Designwechsel und Abmelden | bestanden |
| App-Installation: Manifest (Themenfarbe Pflaume), Symbole, Service Worker und Offline-Seite | bestanden |
| Windows-Anmeldung ohne Einrichtung nicht sichtbar und nicht erreichbar | bestanden |
| Handbuch: Suche, Sprung zum Abschnitt, Druckansicht; Logo unter Organisation | bestanden |
| Vorsorgeablauf: Person, Profil, Veranlassung, ärztliche Quittierung, Jahresvorschau ohne Personenbezug, dunkler Modus (A04, A16, A18, A22, A27) | bestanden |
| Schreiben: Textvorlage freigeben, Termin anlegen, Entwurf aus der Vorschlagsliste, Freigabe, Papierübergabe, eingefrorenes PDF abrufbar; Textvorlagen, Briefpapier, Termine und Schreiben im dunklen Modus (A07, A08, A11) | bestanden |
| Mobile Quittierung im Smartphone-Format: QR-Status im Schreiben, Scan mit simulierter Kamera (Vorschau-Code wird erkannt und quittiert nicht), unbekannter Code ohne Offenlegung, Referenzsuche, Quittierung je Anlass, Foto der Bescheinigung hochladen, eigene Terminliste, Fallakte mit Herkunft und Bescheinigung, QR-Code sperren, Sperrhinweis, dunkler Modus (A18, A19, A29) | bestanden (Kamera: Simulation) |
| Jahresplanung: Plan anlegen, Serie von drei monatlichen Praxistagen, Monatsansicht, Abstimmung beginnen, externe Abstimmung des Arbeitsschutzes erfassen, Zustimmung des Betriebsarztes mit eigenem Konto, Freigabe mit Bestätigung, Beteiligte, Stand und Änderungshistorie, dunkler Modus (A24) | bestanden |
| Auswertungen und Datenschutz: Bericht mit Vorschau und XLSX-Download, Angebotsübersicht ohne Namen, PDF-Export des freigegebenen Jahresplans, Auszug der Vorsorgekartei als PDF, Aufbewahrungsfrist ändern (ohne Freigaberecht), Löschprüfung, Einsichtsprotokoll, dunkler Modus (A10, A12, A28) | bestanden |

## 3. Abnahmetests (Pflichtenheft §11)

| Nr. | Ergebnis |
|---|---|
| A01, A02, A03, A04, A05, A06, A13, A14, A15, A16, A17, A22, A23, A27 | bestanden (automatisiert) |
| A24, A26 | bestanden (automatisiert; A24 zusätzlich im Browser) |
| A25 | bestanden (automatisiert) für Einzeltermine und für verschobene Praxistage der Jahresplanung (Konflikt mit Hinweis, rechtzeitige Alternative) |
| A18, A19, A20, A21, A29 | bestanden (automatisiert, API und Browser). Der Scan im Browser-Test nutzt eine **simulierte Kamera**; der Scan gedruckter Schreiben mit echten Smartphones steht aus (Phase 6) |
| A07, A08, A09 | bestanden (automatisiert); E-Mail-Versand gegen den SMTP-Testserver – **Simulation**, Nachweis mit dem Mailserver des Auftraggebers steht aus |
| A11 | bestanden; nach Ablauf einer freigegebenen Frist wird der Inhalt entfernt (getestet); die Fristdauer entscheidet der Auftraggeber (OE-05) |
| A10, A12, A28 | bestanden (automatisiert, API und Browser) |

## 4. Während der Phase gefundene und behobene Mängel

### Phase 5 (0.5.0)

| Mangel | Behebung |
|---|---|
| Downloads hießen im Browser „download“: Chromium übernahm den Dateinamen aus `filename*=UTF-8''…` nicht | Dateinamen sind reines ASCII (Umlaute als ae/oe/ue), nur `filename="…"`; im Test geprüft |
| Behördenexport war für eine Personalabteilung mit Bereichs-Geltungsbereich auch für Personen außerhalb ihres Bereichs möglich | Wer Auszüge erstellen darf, bleibt auch beim Behördenexport an den Geltungsbereich gebunden (404 außerhalb) |
| Spalten des Planexports im PDF zu schmal (Datum und „Plätze“ umbrachen mitten im Wort) | Spaltenbreiten angepasst |
| Schaltflächen „Ändern“/„Freigeben“ je Zeile hatten durch versteckten Text einen uneinheitlichen zugänglichen Namen | Zugänglicher Name über `aria-label` („Ändern: ‹Kategorie›“) |
| Formelschutz im Test zunächst am Nachnamen geprüft, der in Berichten nicht am Zellanfang steht | Test prüft den Vornamen am Zellanfang; CSV und XLSX enthalten nur die entschärfte Form |

### Phase 4 (0.4.0)

| Mangel | Behebung |
|---|---|
| Restkapazität eines Praxistags: der erste Entwurf der Abdeckungsrechnung zählte eine ausgeschöpfte Kapazität (0) als „frei“ (bei der Typprüfung aufgefallen) | Eigene Prüfung „noch Platz“; leere Kapazität bedeutet unbegrenzt, 0 bedeutet voll; durch den Kapazitätstest abgedeckt |
| Abschnitt und Tabelle trugen denselben Bereichsnamen („Änderungshistorie“), Bildschirmleser konnten sie nicht unterscheiden | Tabellen heißen „Tabelle der Planeinträge“, „Tabelle der Änderungshistorie“, „Tabelle der Vorschläge“ |
| Hauptbundle der Oberfläche wieder über 500 kB | Seiten der Jahresplanung werden beim Aufruf nachgeladen (Hauptbundle 492 kB) |
| Dokumentation versprach, eigene Rollen blieben bei der Migration unverändert; tatsächlich ergänzt die Migration die neuen Rechte bei den Standardrollen anhand ihres Schlüssels, auch wenn diese angepasst wurden | Changelog und Administrationshandbuch richtiggestellt |

### Phase 3 (0.3.0)

| Mangel | Behebung |
|---|---|
| Der projekteigene Nginx sperrte die Kamera für alle Seiten (`Permissions-Policy: camera=()`); der Scanner hätte im Betrieb nie gestartet | `camera=(self)` für die eigene Anwendung; Mikrofon und Standort bleiben gesperrt |
| Uploadgrenze im Nginx 2 MB, obwohl Briefpapier bis 5 MB erlaubt ist (Fehler aus 0.2.0); Bescheinigungen bis 10 MB wären ebenfalls abgewiesen worden | Eigene Grenzen für Briefpapier (6 MB) und Bescheinigungen (11 MB); Beispielwert für den externen Proxy auf 12 MB |
| Ein wiederholter Scan mit neuer Anfrage-ID hätte eine zweite Quittierung für denselben Tag angelegt | Zusätzlicher Schutz: gleicher Fall und Tag mit gleichen Angaben → vorhandener Eintrag, mit abweichenden → Abweisung |

### Phase 2 (0.2.0)

| Mangel | Behebung |
|---|---|
| Links auf hellgrauem Hintergrund (Zeilen-Hover) mit Kontrast 4,34:1 (axe: `color-contrast`) | Eigene Linkfarbe `#1a62c0` im hellen Design (≥ 5,1:1 auf allen hellen Flächen) |
| EICAR innerhalb eines PDF-Rahmens wurde nicht erkannt, weil die Formatprüfung vor der Virenprüfung lief | Erst Virenprüfung, dann Formatprüfung; Test lädt die Testdatei unverändert hoch |
| Hauptbundle der Oberfläche über 500 kB | Seiten „Termine und Schreiben“ werden beim Aufruf nachgeladen |

### Phase 1 (0.1.0)

| Mangel | Behebung |
|---|---|
| Tabellen mit Bildlauf waren per Tastatur nicht erreichbar (axe: `scrollable-region-focusable`) | Alle Tabellenbereiche der Fachseiten sind fokussierbar und benannt |
| Gliederung des Bereichs sys wich von TA §5.1 ab | Navigation neu gegliedert (Benutzer und Rechte, Organisation, Anbindungen, Vorlagen, System, Info) |
| Themenfarbe der App (Manifest, `theme-color`) war noch die Farbe der Vorlage | Auf Pflaume `#3b2455` gesetzt, im E2E-Test geprüft |
| Aufruf von `/app` ohne Schrägstrich lieferte 404 (z. B. nach Neuladen) | Weiterleitung auf `/app/` im Proxy |

## 5. Offene Punkte

- Nachweis gegen das Active Directory, den Kerberos-Bereich und den Mailserver des Auftraggebers.
- App-Installation auf echten Geräten (TA-W04); Scan gedruckter Schreiben mit echten Smartphones und Kamera-Apps; Lesbarkeit des QR-Codes auf dem Briefpapier des Auftraggebers.
- Backup, Wiederherstellung (einschließlich `hr-cli reapply-deletions`), Update, Deinstallation (Phase 6).
- Freigabe der Aufbewahrungsfristen durch den Auftraggeber (OE-05); Öffnen der Exporte in der Büro-Software des Auftraggebers.
- Hauptbundle der Oberfläche liegt mit 499,9 kB knapp unter der Warnschwelle von 500 kB.
- Jahresplanung mit den echten Planungsregeln, Praxistagen und Beteiligten des Auftraggebers (OE-24); Mindestgröße für Zählungen ohne Personenbezug (OE-23).
- Druck der Papierschreiben auf echtem Briefpapier und Fensterumschlag (Lage des Anschriftfelds) beim Auftraggeber.
- Virenprüfung mit aktuellen Signaturen im Netz des Auftraggebers (freshclam oder Spiegel, OE-07).
- OWASP-ZAP-Scan und Rechteprüfung je Endpunkt vor der Freigabe (TA-X07).
- Bekannter Mangel ohne Auswirkung auf die Anwendung: `mypy` über die Testdateien meldet ein Typproblem in `tests/conftest.py` (Hilfsattribut für TOTP-Geheimnisse). Die CI prüft nur `app`.
