# Testreport – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.1.0 (Phase 1) |
| Stand | 14.12.2026 |
| Testplan | `TESTPLAN.md` |
| Gesamtbewertung | Alle ausgeführten automatisierten Tests bestanden. **Nicht produktionsbereit:** Phasen 2 bis 6 stehen aus, der Nachweis in der Umgebung des Auftraggebers fehlt. |

## 1. Ausführungsumgebung

Die Tests liefen am 14.12.2026 in einer Entwicklungsumgebung (Linux-Container), nicht in der Umgebung des Auftraggebers.

| Komponente | Version / Hinweis |
|---|---|
| Python | 3.12.3 |
| PostgreSQL | **16.15** (lokal); vorgesehen und in der CI eingesetzt ist 17. Abweichung nur in diesem Lauf. |
| Redis | 7.0.15 |
| Test-AD | Samba 4.19.5 als AD und Kerberos-KDC im Container `vamireo-hr-test-ad` – **Simulation** |
| SMTP | lokaler Testserver (`tests/smtp_server.py`) mit eigener Test-CA – **Simulation** |
| Browser | Chromium (Chrome for Testing 158), Playwright 1.63.0, @axe-core/playwright 4.14.1 |
| E2E-Stack | Backend (uvicorn) und Celery-Worker mit Beat direkt auf dem Host, davor der Proxy-Container `nginx:1.30-alpine` mit der Konfiguration aus `deploy/nginx` und dem gebauten Frontend. Die Anwendungs-Images wurden lokal **nicht** gebaut, weil die Paketquellen für den Image-Bau in dieser Umgebung gesperrt sind. Der vollständige Compose-Stack läuft in der CI. |

## 2. Ergebnisse

| Prüfung | Ergebnis |
|---|---|
| Backend Lint (`ruff check`, `ruff format --check`) | bestanden |
| Backend Typprüfung (`mypy app`, 92 Dateien) | bestanden |
| Backend-Tests (pytest, `HR_TEST_REQUIRE_LDAP=1`) | **148 bestanden**, 0 fehlgeschlagen, 0 übersprungen |
| davon LDAP und Windows-Anmeldung gegen das Test-AD | 33 bestanden – **Simulation** |
| davon SMTP gegen den Testserver | 9 bestanden – **Simulation** |
| Frontend Lint (ESLint, Prettier), Typprüfung (tsc), Build | bestanden |
| Frontend-Tests (Vitest) | **15 bestanden** in 4 Dateien (inkl. 3 Kontrasttests der Navigationsfarbe) |
| End-to-End (Playwright, Chromium) | **9 bestanden**, 0 fehlgeschlagen |
| Barrierefreiheit (axe, WCAG 2.2 AA) | 11 Seitenzustände im hellen und 3 im dunklen Modus ohne Befund |
| `npm audit --omit=dev --audit-level=high` | 0 Schwachstellen |
| `pip-audit` | keine bekannten Schwachstellen |
| Image-Bau und Trivy-Scan | **nicht ausgeführt** (lokal; Teil der CI) |
| Parallelbetrieb (`scripts/check-parallel.sh`) | **nicht ausgeführt** (lokal; Teil der CI) |

### 2.1 Backend-Tests je Datei

| Datei | Tests | Ergebnis |
|---|---|---|
| `tests/unit/test_core.py` | 11 | bestanden |
| `tests/unit/test_deadlines.py` | 13 | bestanden |
| `tests/unit/test_kerberos_keytab.py` | 4 | bestanden |
| `tests/unit/test_ldap_tls.py` | 2 | bestanden |
| `tests/api/test_admin.py` | 18 | bestanden |
| `tests/api/test_auth_local.py` | 12 | bestanden |
| `tests/api/test_authorization.py` | 10 | bestanden |
| `tests/api/test_cases.py` | 21 | bestanden |
| `tests/api/test_mail.py` | 9 | bestanden (Simulation) |
| `tests/api/test_policy_coverage.py` | 5 | bestanden |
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

## 3. Abnahmetests (Pflichtenheft §11)

| Nr. | Ergebnis |
|---|---|
| A01, A02, A03, A04, A05, A06, A14, A15, A16, A22, A23, A27 | bestanden (automatisiert) |
| A10, A12, A17, A18, A19, A20 | teilweise bestanden: der in Phase 1 umgesetzte Teil ist getestet; Exporte, Löschprozess, Termine und QR-Code folgen (siehe Testplan §4) |
| A07, A08, A09, A11, A13, A21, A24, A25, A26, A28, A29 | nicht ausgeführt – Funktion noch nicht umgesetzt (Phasen 2 bis 5) |

## 4. Während der Phase gefundene und behobene Mängel

| Mangel | Behebung |
|---|---|
| Tabellen mit Bildlauf waren per Tastatur nicht erreichbar (axe: `scrollable-region-focusable`) | Alle Tabellenbereiche der Fachseiten sind fokussierbar und benannt |
| Gliederung des Bereichs sys wich von TA §5.1 ab | Navigation neu gegliedert (Benutzer und Rechte, Organisation, Anbindungen, Vorlagen, System, Info) |
| Themenfarbe der App (Manifest, `theme-color`) war noch die Farbe der Vorlage | Auf Pflaume `#3b2455` gesetzt, im E2E-Test geprüft |
| Aufruf von `/app` ohne Schrägstrich lieferte 404 (z. B. nach Neuladen) | Weiterleitung auf `/app/` im Proxy |

## 5. Offene Punkte

- Nachweis gegen das Active Directory, den Kerberos-Bereich und den Mailserver des Auftraggebers.
- App-Installation auf echten Geräten (TA-W04).
- Backup, Wiederherstellung, Update, Deinstallation (Phase 6).
- OWASP-ZAP-Scan und Rechteprüfung je Endpunkt vor der Freigabe (TA-X07).
- Bekannter Mangel ohne Auswirkung auf die Anwendung: `mypy` über die Testdateien meldet ein Typproblem in `tests/conftest.py` (Hilfsattribut für TOTP-Geheimnisse). Die CI prüft nur `app`.
