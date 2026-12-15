# Testplan – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.6.0 (Phase 6) |
| Stand | 15.12.2026 |
| Bezug | Pflichtenheft v1.1 §11 (Abnahmekriterien A01–A29), Technische Anforderungen VAMIREO 1.3 §13 |
| Ergebnisse | `TESTREPORT.md` |

## 1. Grundsätze

- **Nur fiktive Daten.** Fixtures, Beispieldaten (`hr-cli seed-demo`) und Test-AD enthalten ausschließlich erfundene Personen. E-Mail-Adressen liegen unter `example.invalid` bzw. `example.org`. Es gibt keinen Import realer Beschäftigten- oder Gesundheitsdaten.
- **Echte Dienste statt Attrappen.** API-Tests laufen gegen PostgreSQL 17 (eigene Datenbank je Testlauf), LDAP- und Kerberos-Tests gegen einen Samba-AD-Container mit TLS und KDC. Datenbank, Rechteprüfung, LDAP- und Kerberos-Protokoll werden nicht nachgebildet.
- **Simulation kennzeichnen (TA-T03, TA-M09).** Tests gegen das Samba-Test-AD, Mailpit und den lokalen SMTP-Testserver (`tests/smtp_server.py`) gelten als **Simulation**. Der Nachweis gegen das Active Directory und den Mailserver des Auftraggebers steht aus.
- **Kein Test gilt als bestanden, der nicht ausgeführt wurde.** Übersprungene Tests erscheinen im Report als *nicht ausgeführt*. In der CI ist das Test-AD Pflicht (`HR_TEST_REQUIRE_LDAP=1`): Fehlt es, schlagen die Tests fehl statt übersprungen zu werden.
- **Abnahmetests sind markiert.** Backend-Tests tragen `@pytest.mark.at("Axx")` mit der Nummer aus Pflichtenheft §11; Playwright-Tests nennen die Nummern im Titel.

## 2. Testebenen und Werkzeuge

| Ebene | Werkzeug | Ort | Umgebung |
|---|---|---|---|
| Unit (U) | pytest | `backend/tests/unit` | ohne Dienste |
| API (A) | pytest + FastAPI-TestClient | `backend/tests/api` | PostgreSQL |
| Integration LDAP/Kerberos (I) | pytest + ldap3 + gssapi | `backend/tests/ldap` | Samba-AD-Testcontainer (Simulation) |
| Integration SMTP | pytest | `backend/tests/api/test_mail.py` | lokaler SMTP-Testserver mit Test-CA (Simulation) |
| Frontend-Unit | Vitest | `frontend/src/**/*.test.ts` | Node/jsdom |
| End-to-End (E) | Playwright (Chromium) | `e2e/tests` | vollständiger Stack über den Proxy |
| Barrierefreiheit | @axe-core/playwright (WCAG 2.0/2.1/2.2 A und AA), hell und dunkel | `e2e/tests/vorsorge.spec.ts`, `sys-grundausstattung.spec.ts` | E2E-Stack |
| Kontrast der Navigationsfarbe | Vitest | `frontend/src/styles/contrast.test.ts` | liest die Farbvariablen aus `app.css` |
| Policy-Abdeckung | pytest | `backend/tests/api/test_policy_coverage.py` | – |
| Statische Prüfung | ruff, mypy, ESLint, Prettier, tsc | – | – |
| Abhängigkeiten / Images | pip-audit, npm audit, Trivy | CI | – |
| Betriebsskripte (B) | bash, shellcheck | `scripts/*.sh`, `scripts/check-restore.sh` | vollständiger Compose-Stack (CI, Testumgebung) |

**Policy-Abdeckungstest (TA-R03):** Er durchläuft alle registrierten Routen. Jeder interne Endpunkt muss eine Berechtigungsprüfung aus `app/authz` tragen; Verwaltungsendpunkte verlangen Systemrechte, Endpunkte für Beschäftigte, Fälle und den Betriebsarztzugang objektbezogene Rechte mit Geltungsbereich. Ein neuer Endpunkt ohne Prüfung lässt den Test fehlschlagen.

**Reihenfolge der Browser-Tests:** Die Dateien laufen alphabetisch mit einem Worker (`phase1` → `sys-grundausstattung` → `vorsorge`). `phase1` richtet die Zwei-Faktor-Anmeldung des Administrators ein und legt den Zustand in `e2e/.state` ab; die folgenden Dateien nutzen ihn (Wiederherstellungscodes).

## 3. Testumgebung

### 3.1 Backend

```bash
cd backend
HR_TEST_DB_ADMIN_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/postgres pytest -q -rs
```

Mit Test-AD (Simulation):

```bash
bash deploy/test-ad/gen-certs.sh
```

```bash
docker build -t vamireo-hr-test-ad deploy/test-ad
```

```bash
docker run -d --name test-ad --hostname test-ad --cap-add SYS_ADMIN -p 127.0.0.1:16636:636 -p 127.0.0.1:16088:88 -v "$PWD/deploy/test-ad/certs:/certs:ro" vamireo-hr-test-ad
```

```bash
docker cp test-ad:/var/lib/samba/http.keytab deploy/test-ad/certs/http.keytab
```

Danach die Tests mit `HR_TEST_REQUIRE_LDAP=1` ausführen.

### 3.2 End-to-End

```bash
docker compose -f compose.yaml -f compose.test.yaml up -d --build --wait
```

```bash
echo "$E2E_ADMIN_PASSWORD" | docker compose -f compose.yaml -f compose.test.yaml exec -T backend hr-cli create-admin --username admin --first-name Ada --last-name Admintest --password-stdin
```

```bash
cd e2e && npx playwright test --trace off
```

Vor jedem neuen Lauf muss der Stack mit frischer Datenbank starten, weil der Administrator nach dem ersten Lauf die Zwei-Faktor-Anmeldung bereits eingerichtet hat.

## 4. Abnahmetests (Pflichtenheft §11)

| Nr. | Prüfung | Testfall | Ebene | Phase |
|---|---|---|---|---|
| A01 | Ein Fall je Anlass bei zwei Profilen; strengere Frist | `test_cases.py::test_one_case_per_reason_and_profile_measures_create_cases`, `::test_conflicting_rules_use_strictest_and_need_confirmation`, `test_deadlines.py::test_merge_rules_strictest_and_shortest_with_conflict` | A, U | 1 |
| A02 | Neueinstellung Bildschirmarbeit: Erstangebot vor Beginn, zweite Frist ab Beginn | `test_deadlines.py::test_new_hire_first_offer_before_start`, `::test_example_screen_work_section_5_2` | U | 1 |
| A03 | Abgelehntes Angebot: Folgeangebot, kein Grund gespeichert | `test_cases.py::test_declined_offer_counts_for_offer_care` | A | 1 |
| A04 | Einladung zur Pflichtvorsorge ist keine Teilnahme | `test_cases.py::test_offer_for_mandatory_care_is_not_participation`, `test_deadlines.py::test_mandatory_invitation_is_not_participation`, E2E `vorsorge.spec.ts` | A, U, E | 1 |
| A05 | Kürzere ärztliche Folgefrist gilt | `test_deadlines.py::test_shorter_physician_date_wins_longer_does_not_extend`, `test_cases.py::test_physician_next_date_earlier_wins` | U, A | 1 |
| A06 | Profilwechsel: neue Fälle, Nachweise erhalten, alte beendet | `test_cases.py::test_profile_change_creates_new_cases_ends_old_and_keeps_evidence` | A | 1 |
| A07 | Serienversand an fünf Personen: fünf PDFs, Nachweis je Person | `test_letters.py::test_a07_series_to_five_people_separate_pdfs` (SMTP-Testserver: Simulation), E2E `vorsorgeschreiben.spec.ts` | A, E | 2 |
| A08 | Fehlende Pflichtvariable oder Adresse blockiert, Übergabe möglich | `test_letters.py::test_a08_missing_address_blocks_but_handover_possible`, `::test_a08_missing_variable_blocks`, E2E `vorsorgeschreiben.spec.ts` (Papierweg) | A, E | 2 |
| A09 | Versandfehler/Rückläufer: Klärfall, kontrollierter erneuter Versand | `test_letters.py::test_a09_failure_keeps_clarification_and_controlled_resend` (Simulation) | A | 2 |
| A11 | Vorlage/Briefpapier geändert: historisches PDF unverändert | `test_letters.py::test_a11_released_pdf_unchanged_after_template_change`, E2E `vorsorgeschreiben.spec.ts` | A, E | 2 (Aufbewahrungsdauer: Phase 5) |
| A13 | Zwei Anlässe in einem Termin, getrennt verwaltet | `test_letters.py::test_a13_two_occasions_one_appointment` | A | 2 |
| A10 | Bereichsleitung: kein fremder Bereich, keine Ablehnungen | `test_authorization.py::test_area_lead_sees_only_own_unit_and_only_status`, `::test_area_lead_status_excludes_offer_measures`; Exporte: `test_privacy.py::test_area_manager_only_area_report_in_own_unit`, `::test_offer_status_report_has_no_responses`, `::test_reports_formats_and_audit` | A | 1, 5 |
| A12 | Ausscheiden | `test_cases.py::test_leaving_employee_ends_cases`; `test_privacy.py::test_a12_extract_review_and_deletion`, `::test_deletion_blocked_by_subsequent_care_and_scope`, E2E `vorsorgeverwaltung-datenschutz.spec.ts` | A, E | 1, 5 |
| A14 | Unbekannte Historie → Klärfall | `test_deadlines.py::test_unknown_history_is_clarification_not_fiction`, `test_cases.py::test_unknown_history_becomes_clarification` | U, A | 1 |
| A15 | Individueller Fall ohne Profil | `test_cases.py::test_individual_case_requires_reason` | A | 1 |
| A16 | Administrator ohne HR-Rolle sieht keine Kartei | `test_authorization.py::test_admin_without_business_role_has_no_access_to_records`, E2E `phase1.spec.ts`, `vorsorge.spec.ts` | A, E | 1 |
| A17 | Abgesagte Pflichtvorsorge bzw. abgesagter Termin: Handlungsbedarf bleibt, keine Fristverlängerung | `test_deadlines.py::test_mandatory_declined_keeps_action_required`, `test_letters.py::test_a17_cancelled_appointment_keeps_action_needed` | U, A | 1, 2 |
| A18 | Betriebsarzt scannt gültigen QR-Code und bestätigt einen Anlass: nur dieser Fall quittiert; Datum, Folgedatum, Bearbeiter, Herkunft nachvollziehbar | `test_mobile.py::test_a18_scan_and_confirm_one_occasion`, `::test_mobile_confirmation_rejects_medical_fields`, `test_authorization.py::test_physician_sees_only_cases_of_own_provider`, E2E `vorsorge.spec.ts`, `vorsorgemobil.spec.ts` (Kamera: Simulation) | A, E | 1, 3 |
| A19 | QR-Code ohne Anmeldung, durch fremde Praxis oder unberechtigte Rolle: keine Offenlegung, keine Quittierung | `test_mobile.py::test_a19_no_disclosure_without_login_foreign_practice_or_role`, `::test_certificate_requires_permission`, `test_authorization.py::test_physician_sees_only_cases_of_own_provider`, E2E `vorsorgemobil.spec.ts` (unbekannter Code) | A, E | 1, 3 |
| A20 | Mehrfacher Scan oder Verbindungsabbruch: kein Doppelabschluss, keine Bestätigung ohne Speicherung | `test_mobile.py::test_a20_repeated_scan_and_retry_after_interruption`, `::test_a20_batch_is_all_or_nothing`, `test_cases.py::test_physician_confirmation_is_idempotent_and_corrections_keep_history`; Oberfläche: Erfolgsmeldung erst nach Serverantwort (E2E `vorsorgemobil.spec.ts`) | A, E | 1, 3 |
| A21 | Einladung mit drei Anlässen, nur zwei durchgeführt: zwei einzeln quittiert, dritter offen, getrennte Fristen | `test_mobile.py::test_a21_three_occasions_two_done` | A | 3 |
| A22 | Andere Rollen dürfen nicht quittieren | `test_authorization.py::test_only_hr_and_physician_may_confirm`, `::test_admin_role_cannot_receive_completion_rights`, E2E `vorsorge.spec.ts` | A, E | 1 |
| A23 | HR mit Nachweis, Berichtigung mit Verlauf | `test_cases.py::test_hr_confirmation_requires_evidence`, `::test_physician_confirmation_is_idempotent_and_corrections_keep_history`, `::test_physician_cannot_correct_hr_entries_and_no_medical_fields` | A | 1 |
| A24 | Beteiligte, Stand, Datum, Freigabe und Planhistorie sichtbar | `test_planning.py::test_a24_status_participants_release_and_history`, `::test_substantial_change_needs_new_agreement`, `::test_feedback_blocks_release_and_four_eyes`, E2E `vorsorgeplanung.spec.ts` | A, E | 4 |
| A26 | Unterjährige Neueinstellung nach Planfreigabe rechtzeitig einplanbar | `test_planning.py::test_a26_new_hire_planned_without_waiting` | A | 4 |
| A25 | Termin hinter gesetzlicher Fälligkeit: Fälligkeit unverändert, Hinweis, Alternative möglich | `test_letters.py::test_a25_appointment_after_due_date_warns_and_alternative`; Jahresplanung: `test_planning.py::test_a25_moved_practice_day_conflict_and_timely_alternative` | A | 2, 4 |
| A27 | Quittierung ohne Bescheinigung | `test_cases.py::test_physician_next_date_earlier_wins`, E2E `vorsorge.spec.ts` | A, E | 1 |
| A28 | Export Jahresplan | `test_privacy.py::test_a28_plan_export_released_stand`, E2E `vorsorgeverwaltung-datenschutz.spec.ts` | A, E | 5 |
| A29 | QR-Code ersetzt oder widerrufen: alter Code nicht quittierbar, autorisierte Suche möglich | `test_mobile.py::test_a29_revoked_code_not_usable_but_search_works`, `::test_a29_cancel_and_expiry_block_code`, E2E `vorsorgemobil.spec.ts` | A, E | 3 |

## 5. Pflichttests der Grundausstattung (TA-T02)

| Prüfung | Testfall |
|---|---|
| Rechteabdeckung aller Endpunkte | `test_policy_coverage.py` |
| Administration ohne fachliche Rechte | `test_core.py::test_administrator_role_has_no_business_rights`, `test_authorization.py::test_admin_without_business_role_has_no_access_to_records`, `test_admin.py::test_admin_cannot_assign_roles_to_self` |
| Neue Konten ohne Rechte | `test_admin.py::test_new_local_user_has_no_rights_and_must_change_password`, `test_ldap.py::test_first_login_creates_profile_without_rights`, `test_kerberos.py::test_windows_login_creates_domain_user_without_rights` |
| LDAP: Zertifikat ungültig, falscher Hostname, nicht in Gruppe | `test_ldap.py::test_untrusted_certificate_is_rejected`, `::test_hostname_mismatch_is_rejected`, `::test_user_without_group_is_rejected`, `test_ldap_tls.py::test_expired_server_certificate_is_rejected` |
| Zwei-Faktor | `test_auth_local.py::test_admin_without_mfa_must_set_it_up`, `::test_totp_code_cannot_be_replayed`, `::test_recovery_code_single_use`, E2E `phase1.spec.ts` |
| Windows-Anmeldung | `tests/ldap/test_kerberos.py` (14 Fälle); große Tickets bis 48 000 Byte passieren den Proxy: E2E `sys-grundausstattung.spec.ts` |
| E-Mail-Versand | `test_mail.py` (Warteschlange, Wiederholung, Zertifikatsprüfung, kein Passwort in Antworten) |
| Update-Mitteilung aus dem Changelog | `test_release_notes.py` |
| Audit-Protokoll unveränderlich | `test_admin.py::test_audit_chain_and_immutability`, `::test_audit_tampering_detected` |
| Kontrast der Navigationsfarbe | `contrast.test.ts` |
| Barrierefreiheit hell und dunkel | axe in `sys-grundausstattung.spec.ts` und `vorsorge.spec.ts` (11 Seitenzustände); dunkler Modus in `vorsorge.spec.ts` (Übersicht, Fallakte, Jahresvorschau) |
| App-Installation | E2E `sys-grundausstattung.spec.ts` (Manifest mit Themenfarbe, Symbole, Service Worker ohne API, Offline-Seite) |
| Verschlüsselung der Sicherung (TA-B06): Rundlauf für Blockgrenzen, eigenes Salz je Datei, falscher Schlüssel, Manipulation, Abschneiden (auch an Blockgrenzen), angehängte und vertauschte Blöcke, Schlüsselformate | `tests/unit/test_backup.py` |
| Löschjournal sichern und vereinigen (nichts wird entfernt), Kommandozeile | `test_backup.py::test_merge_journal_never_removes_entries`, `::test_cli_encrypt_decrypt_and_journal` |
| Wiederherstellung mit Dauer (TA-B06): manipulierte Sicherung abgewiesen; Fall A Datenbankverlust mit erhaltenem Löschjournal – Löschung nach der Sicherung wird wiederholt; Fall B Totalverlust – Stand der Sicherung; Vergleich aller Tabellen (Zeilen und Inhalts-Prüfsumme), Audit-Kette, Bereitschaft | `scripts/check-restore.sh` (CI-Job `e2e`) |
| Installation, Update, Deinstallation (TA-B05) | manuell in der Testumgebung, Ergebnis in `TESTREPORT.md` §2.3; in der Umgebung des Auftraggebers `ABNAHMEPROTOKOLL.md` B-01 bis B-09 |
| Hilfe im Kontext (TA-H07): jeder Verweis zeigt auf einen existierenden Handbuchabschnitt, jede Route aus `App.tsx` hat einen Verweis | `help.test.ts`; E2E „?“ als Betriebsarzt (`vorsorge.spec.ts`) und als Administrator aus sys → LDAP (`sys-grundausstattung.spec.ts`) |
| Administrationshandbuch nur mit Sys-Rechten (TA-H09): kein Reiter, keine Suchtreffer, Direktaufruf zeigt das Benutzerhandbuch | `help.test.ts` (`hasSysRights`); E2E als Betriebsarzt in `vorsorge.spec.ts` |

## 6. Ergänzende Fachtests

| Thema | Testfall |
|---|---|
| Keine medizinischen Inhalte in Ausgaben | `test_cases.py::test_case_output_contains_no_medical_content` |
| Betriebsarzt erfasst keine Zukunftsdaten und keine HR-Herkunft | `test_cases.py::test_physician_cannot_record_future_or_mobile_hr` |
| Offene Rückmeldungen als Arbeitsliste | `test_cases.py::test_open_response_worklist` |
| CSV-Import mit Vorschau; nur mit globalem Geltungsbereich | `test_cases.py::test_import_preview_and_apply`, `::test_import_requires_global_scope` |
| Revision bei fristrelevanten Maßnahmenänderungen | `test_cases.py::test_measure_rule_change_creates_revision` |
| Übersicht und Jahresvorschau | `test_cases.py::test_dashboard_and_planning` |
| Beispieldaten fiktiv und wiederholbar | `test_cases.py::test_demo_seed_is_fictitious_and_idempotent` |
| Zugriff auf Fallakte wird ohne Personendaten protokolliert | `test_authorization.py::test_case_detail_access_is_audited_without_personal_data` |
| Fristberechnung: Monatsende, sensibilisierende Stoffe, Altbestand | `test_deadlines.py` (13 Fälle) |

### 6.1 Ergänzende Tests Phase 2

| Prüfung | Testfall |
|---|---|
| Standardvorlagen sind Entwürfe; Freigabe der Angebotsvorlage nur mit AMR-5.1-Bestätigung; freigegebene Fassung unveränderlich | `test_letters.py::test_default_templates_are_drafts_and_amr51_is_confirmed` |
| Unbekannte Variablen und Skripte in Vorlagen werden abgewiesen | `test_letters.py::test_template_rejects_unknown_variables_and_scripts`, `test_lettertext.py` |
| Terminänderung erzeugt Änderungsmitteilung zu übermittelten Schreiben | `test_letters.py::test_appointment_change_creates_change_notice` |
| Bereichsleitung hat keinen Zugriff auf Schreiben und Vorlagen | `test_letters.py::test_area_manager_cannot_access_letters_or_templates` |
| Versandprotokoll maskiert Schreiben für die Administration (TA-M06) | `test_letters.py::test_mail_log_masks_letters_for_admins` |
| E-Mail je Benachrichtigungsart (TA-M08) | `test_letters.py::test_notification_mail_preference` |
| Briefpapier: Upload, Vorschau, Layoutgrenzen; EICAR abgewiesen und nicht gespeichert; ungültige PDFs; Scanner nicht erreichbar | `test_letterheads.py` (ClamAV) |
| Jeder neue Endpunkt nutzt das passende Recht | `test_policy_coverage.py::test_phase2_endpoints_use_matching_permissions` |
| Menüpunkte „Termine und Schreiben“ nur mit Recht sichtbar | `nav.test.ts` |

### 6.2 Ergänzende Tests Phase 3

| Prüfung | Testfall |
|---|---|
| Nur der Prüfwert des QR-Codes wird gespeichert | `test_mobile.py::test_code_stores_only_hash` |
| Eigene Terminliste nur mit Terminen des eigenen Dienstes | `test_mobile.py::test_physician_appointment_list` |
| Foto-Upload durch den Betriebsarzt: EXIF entfernt, Abruf nur durch HR, zweiter Upload abgewiesen | `test_mobile.py::test_physician_uploads_photo_exif_removed_hr_views` |
| EICAR und ungültige Dateien werden abgewiesen und nicht gespeichert | `test_mobile.py::test_infected_and_invalid_files_rejected` (ClamAV) |
| Logo und Profilbilder (TA-X02): Typ- und Größenprüfung, EICAR abgewiesen, nicht gespeichert und protokolliert, vorhandenes Profilbild bleibt; Scanner nicht erreichbar → 503, nichts gespeichert | `test_image_uploads.py` (ClamAV; Ausfalltest mit simuliertem Scanner) |
| Fehlablage entfernen löscht den Inhalt; Status zurück auf ausstehend | `test_mobile.py::test_misfiled_certificate_removed_content_deleted` |
| Vorschau-Code quittiert nie | `test_mobile.py::test_preview_pdf_contains_preview_code_only`, `qr.test.ts`, E2E `vorsorgemobil.spec.ts` (Kamera-Testbild) |
| QR- und Bescheinigungs-Endpunkte prüfen das passende Objektrecht | `test_policy_coverage.py::test_qr_and_certificate_endpoints_are_scoped` |
| Erkennung von Link, App-Format und fremden Inhalten; Normalisierung der Referenz | `qr.test.ts` |
| Barrierefreiheit der mobilen Ansichten (Smartphone-Format, hell und dunkel) | axe in `vorsorgemobil.spec.ts` |

### 6.3 Ergänzende Tests Phase 4

| Prüfung | Testfall |
|---|---|
| Rollen und Geltungsbereiche: nur HR bearbeitet und gibt frei; Abstimmung nur für die eigene Rolle; externe Abstimmung nur HR; Auswertung nur mit Planungsübersicht; Vorschläge der Bereichsleitung nur für den eigenen Bereich, nur eigene sichtbar | `test_planning.py::test_roles_and_scopes` |
| Vorschläge übernehmen (mit Planänderung) und mit Begründung ablehnen; keine zweite Entscheidung | `test_planning.py::test_proposals_taken_over_or_declined` |
| Kapazitätsengpass und Überschneidung werden angezeigt | `test_planning.py::test_capacity_gap_and_overlap` |
| Serien nur im Planjahr, Ersatztermin nur mit ersetztem Eintrag, Aufteilen, Zusammenfassen | `test_planning.py::test_series_split_merge_and_validation` |
| Termine erst nach der ersten Freigabe, nur mit Terminrecht; Entfall sagt den Termin ab | `test_planning.py::test_appointments_only_after_first_release_and_drop_cancels` |
| Auswertung ohne Namen oder Personalnummern | `test_planning.py::test_a25_moved_practice_day_conflict_and_timely_alternative` |
| Barrierefreiheit der Jahresplanung (Entwurf, Betriebsarzt, freigegeben, dunkel) | axe in `vorsorgeplanung.spec.ts` |

### 6.4 Ergänzende Tests Phase 5

| Prüfung | Testfall |
|---|---|
| Behördenexport nur mit Behörde und Aktenzeichen, ohne Rückmeldungen; Geltungsbereich der Personalabteilung | `test_privacy.py::test_authority_export_without_responses` |
| Fristen: Ausgangszustand Entwurf, Versandnachweise nicht kürzer als Schreiben, Versionsprüfung | `test_privacy.py::test_rule_validation` |
| Tägliche Anwendung nur freigegebener Fristen: Inhalt von Schreiben entfernt, danach Schreiben gelöscht, alte Importprotokolle gelöscht, Löschprotokoll | `test_privacy.py::test_daily_run_respects_released_rules` |
| Löschjournal nach Rücksicherung | `test_privacy.py::test_reapply_journal_after_restore` |
| Prüfeinsicht: Anlass Pflicht, unbekannte Personalnummer, Protokoll ohne Namen, kein Fallzugriff des Datenschutzes, keine Prüfeinsicht für HR | `test_privacy.py::test_privacy_inspection_is_logged` |
| Administration ohne Berichte, Lösch- und Einsichtsprotokoll | `test_privacy.py::test_area_manager_only_area_report_in_own_unit` |
| Policy-Abdeckung der neuen Endpunkte | `test_policy_coverage.py` |
| Barrierefreiheit der Seiten Auswertungen (hell, dunkel), Person mit Auszug, Aufbewahrung, Löschprüfung | axe in `vorsorgeverwaltung-datenschutz.spec.ts` |

## 7. Nicht automatisiert / ausstehend

- Nachweis gegen das Active Directory und den Mailserver des Auftraggebers (R).
- Windows-Anmeldung auf dem Terminalserver mit einem Windows-Browser (R).
- App-Installation auf Android, iOS/iPadOS und Windows/macOS (TA-W04, manuell).
- Installation, Update, Sicherung, Wiederherstellung und Deinstallation auf der Zielhardware mit echter Datenmenge (TA-B05, TA-B06; `ABNAHMEPROTOKOLL.md` §1).
- Schwachstellenscan der laufenden Anwendung mit OWASP ZAP (TA-X07): vor der Freigabe.
- Druck der Schreiben auf dem Briefpapier des Auftraggebers und Lage des Anschriftfelds im Fensterumschlag (manuell).
- Versand von Schreiben über den Mailserver des Auftraggebers, Größe der Anhänge (R).
- Lasttests: nicht geplant, bis der Auftraggeber Mengengerüste nennt.
- Scan gedruckter Schreiben mit echten Smartphones (Android, iOS) und Kamera-Apps; Lesbarkeit des QR-Codes auf dem Briefpapier des Auftraggebers (manuell, Phase 6).
- Bescheinigungsfotos echter Geräte (Größe, Ausrichtung) (manuell).
- Öffnen der XLSX- und CSV-Exporte in Excel bzw. LibreOffice beim Auftraggeber (manuell; automatisiert nur Struktur und Inhalt geprüft).
- Jahresplanung mit realem Mengengerüst (Anzahl Fälle, Standorte, Praxistage) und fachliche Prüfung der Abdeckungsregel durch Personalabteilung und Betriebsarzt (manuell, OE-24).
