# Rollen und Rechte – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (Version 0.4.0) |
| Grundlage | Pflichtenheft §4; Technische Anforderungen VAMIREO §7 |
| Quelle im Code | `backend/app/authz/permissions.py` (Rechtekatalog und Standardrollen), `backend/app/authz/policy.py` (Geltungsbereiche) |
| Status | Vorschlag. Die konkrete Sichtbarkeit wird vor Einführung mit Datenschutz und ggf. Interessenvertretung freigegeben (Pflichtenheft §4, `OFFENE_ENTSCHEIDUNGEN.md` OE-02). |

## 1. Leitsatz

> **Das Active Directory regelt, wer sich anmelden darf. VAMIREO.hr regelt, wer welche Funktionen und Daten nutzen darf.**

- Anmeldung mit AD-Konto nur bei Mitgliedschaft in **genau einer** Zugangsgruppe; weitere Gruppen werden nicht ausgewertet.
- Neue Konten haben **keine Rechte**. Rollen werden ausschließlich intern vergeben.
- **Administrationsrechte** (`system.*`) wirken nur für lokale Konten mit Zwei-Faktor-Anmeldung (TA-P01, TA-P03) und geben **keinen** Zugriff auf Beschäftigten- oder Vorsorgedaten (A16).
- Eine Rolle mit Administrationsrechten kann **keine Quittierungsrechte** enthalten; das prüft der Server beim Speichern (Pflichtenheft §4, A22).
- Rechte werden bei jeder Anfrage neu aus der Datenbank gelesen; ein Entzug wirkt sofort.

## 2. Geltungsbereiche

| Geltungsbereich | Bedeutung |
|---|---|
| `global` | alle Beschäftigten und Fälle |
| `org_unit` | eine Organisationseinheit einschließlich untergeordneter Einheiten (Bereichsleitung: nur explizit zugewiesene Einheiten, §3.2) |

Betriebsärztliche Konten erhalten ihren Zugriff **nicht** über einen Geltungsbereich, sondern über die Mitgliedschaft im zuständigen Betriebsarztdienst (Katalog → Betriebsarztdienste). Sie sehen nur Fälle, deren Maßnahme bzw. Fall diesem Dienst zugeordnet ist, und nur bis zum eingetragenen Ende der Beauftragung (§4, A18, A19).

Objekte außerhalb des Geltungsbereichs werden behandelt, als gäbe es sie nicht (HTTP 404).

## 3. Rechtekatalog

| Recht | Art | Bedeutung |
|---|---|---|
| `system.users.manage`, `system.roles.manage`, `system.ldap.manage`, `system.smtp.manage`, `system.org.manage`, `system.settings.manage`, `system.info.read`, `system.logs.read`, `system.api_docs.read` | System | Administration (nur lokale Konten mit Zwei-Faktor) |
| `config.templates.manage` | System | E-Mail-Vorlagen der Grundausstattung |
| `audit.read`, `audit.export` | System | Audit-Protokoll lesen bzw. exportieren (Referenzen, keine Inhalte) |
| `catalog.read` | System | Maßnahmen, Tätigkeitsprofile, Dienste, Standorte lesen |
| `catalog.manage` | System | Katalog pflegen und freigeben |
| `employee.read` | Objekt | Beschäftigte und Profilzuordnungen lesen |
| `employee.manage` | Objekt | Beschäftigte anlegen, ändern, Profile zuordnen |
| `employee.import` | System | CSV-Import (nur mit globalem Geltungsbereich) |
| `case.read` | Objekt | Personenbezogene Fristen und Vorsorgekartei lesen |
| `case.read_status` | Objekt | Nur Handlungsstatus bei Pflichtvorsorge: Name, Einheit, Maßnahme, Fälligkeit, Ampel – ohne Angebotsvorsorge, Ablehnungen, Nachweise |
| `case.manage` | Objekt | Individuelle Fälle, Konflikte, Klärfälle, Fallende |
| `offer.manage` | Objekt | Angebotsnachweis und Rückmeldung pflegen |
| `completion.confirm_hr` | Objekt | Durchführung auf Nachweisgrundlage quittieren und berichtigen |
| `completion.confirm_physician` | Objekt | Betriebsarzt: Durchführung zugewiesener Fälle quittieren, Folgedatum erfassen – auch mobil über QR-Code, Referenz und eigene Terminliste; Bescheinigung zur eigenen Quittierung hochladen (nicht abrufen) |
| `certificate.manage` | Objekt | Hochgeladene arbeitgeberseitige Vorsorgebescheinigungen hochladen, ansehen (protokolliert) und als Fehlablage entfernen |
| `dashboard.read` | Objekt | Dashboard und Arbeitslisten |
| `planning.aggregate` | System | Jahresvorschau und Auswertung der Jahresplanung ohne Personenbezug (nur Anzahlen) |
| `plan.read` | System | Jahresplan, Planeinträge, Abstimmungen und Änderungshistorie lesen; Vorschläge anderer nur mit `plan.manage` oder einem Abstimmungsrecht |
| `plan.manage` | System | Jahresplan anlegen und bearbeiten, Vorschläge entscheiden, externe Abstimmung erfassen; Termine aus dem Plan zusätzlich mit `appointment.manage` |
| `plan.release` | System | Jahresplan betrieblich freigeben – nur nach Zustimmung beider Beteiligten, nicht für einen Stand, dem man selbst zugestimmt hat |
| `plan.propose` | Objekt | Organisatorische Vorschläge einreichen; bei Geltungsbereich Organisationseinheit nur für diese Einheit |
| `plan.review_physician` | System | Abstimmung zum Jahresplan als Betriebsarzt erklären und als Betriebsarzt vorschlagen |
| `plan.review_safety` | System | Abstimmung zum Jahresplan als Arbeitsschutz erklären und als Arbeitsschutz vorschlagen |
| `appointment.read` | System | Termine und Belegung einsehen (Personen nur im Rahmen von `case.read`) |
| `appointment.manage` | System | Termine anlegen, ändern, absagen; Fälle zuordnen (zusätzlich `case.manage` für den Fall) |
| `letter.manage` | Objekt | Schreiben als Entwurf anlegen, Vorschau, Papierübergabe erfassen |
| `letter.send` | Objekt | Schreiben freigeben, per E-Mail versenden, Rückläufer erfassen, erneut senden, stornieren, QR-Code sperren |
| `lettertemplate.manage` | System | Textvorlagen (Entwürfe) und PDF-Briefpapier pflegen, Absender und Rückmeldefrist |
| `lettertemplate.release` | System | Textvorlagen fachlich freigeben (bei Angebotsvorsorge mit Bestätigung AMR 5.1) |
| `plan.export` | System | Freigegebenen Stand des Jahresplans exportieren (PDF, XLSX, CSV, ohne Personenbezug); den aktuellen, nicht freigegebenen Stand nur zusammen mit `plan.manage` |
| `report.read` | Objekt | Personenbezogene Berichte (offene Pflicht- und Angebotsvorsorge, Teilnehmerlisten von Terminen) und die Angebotsübersicht je Maßnahme im Geltungsbereich anzeigen und exportieren |
| `report.area` | Objekt | Bereichsübersicht der Pflichtvorsorge je Organisationseinheit – Anzahlen, ohne Namen, ohne Angebote und Rückmeldungen |
| `record.extract` | Objekt | Auszug der Vorsorgekartei für die beschäftigte Person erstellen, Verzicht dokumentieren |
| `record.authority` | System | Vorsorgekartei für eine Behörde exportieren (nur mit Behörde und Aktenzeichen; ohne Rückmeldungen); wer zugleich `record.extract` hat, bleibt an dessen Geltungsbereich gebunden |
| `retention.manage` | System | Aufbewahrungsfristen ändern (danach wieder Entwurf), Löschsperren setzen und aufheben, Lösch- und Einsichtsprotokoll lesen |
| `retention.release` | System | Aufbewahrungsfristen freigeben – nicht durch die Person, die sie zuletzt geändert hat |
| `deletion.execute` | Objekt | Löschprüfung ausgeschiedener Beschäftigter einsehen und die Vorsorgekartei nach erfüllter Prüfung löschen (Bestätigung mit der Personalnummer) |
| `privacy.inspect` | System | Anlassbezogene Prüfeinsicht in die Vorsorgekartei einer Person über die Personalnummer, mit Anlass; jede Einsicht protokolliert |

Die Vergabe von `case.read`, `completion.confirm_hr`, `completion.confirm_physician`, `certificate.manage`, `report.read`, `record.extract`, `record.authority`, `deletion.execute` und `privacy.inspect` erfordert eine **Begründung**, die im Audit-Protokoll steht.

## 4. Standardrollen

Die Rollen werden bei der Installation angelegt und können unter sys → Rollen und Rechte angepasst werden; Anpassungen werden bei Updates nicht überschrieben.

| Funktion (Pflichtenheft §4) | Orga-Administrator | Datenschutz | Personalabteilung | Bereichsleitung | Betriebsarzt | Interner Arbeitsschutz |
|---|---|---|---|---|---|---|
| Benutzer, Rechte, Organisation | ja (`system.*`) | – | – | – | – | – |
| Katalog lesen | – | ja | ja | ja | ja | ja |
| Katalog pflegen | – | – | ja | – (Vorschläge: später) | – (Vorschläge: später) | – (Vorschläge: später) |
| Beschäftigte und Profilzuordnung | – | – | pflegen, Import | eigener Bereich lesen | – | – |
| Fristen und Vorsorgekartei | – | Prüfeinsicht je Person mit Anlass, protokolliert | ja | nur Handlungsstatus Pflichtvorsorge | nur Fälle des eigenen Dienstes | – |
| Angebote und Rückmeldungen | – | – | ja | – | – | – |
| Durchführung quittieren/berichtigen | – | – | ja, mit Nachweis | – | ja, eigene Fälle | – (nie) |
| Ärztliches Folgedatum | – | – | ja, aus Nachweis | – | ja | – |
| Mobile Quittierung (QR-Code, Referenz, eigene Terminliste) | – | – | – | – | ja, eigene Dienste | – |
| Bescheinigung als Datei | – | – | hochladen, ansehen, Fehlablage entfernen | – | hochladen zur eigenen Quittierung | – |
| Dashboard | – | – | ja | – | – | – |
| Jahresvorschau und Planungsauswertung (aggregiert) | – | – | ja | – | ja | ja |
| Jahresplanung lesen | – | ja (prüfbezogen) | ja | ja | ja | ja |
| Jahresplanung bearbeiten | – | – | ja | Vorschläge eigener Bereich | Vorschläge, Abstimmung | Vorschläge, Abstimmung |
| Jahresplanung betrieblich freigeben | – | – | ja | – | – | – |
| Audit-Protokoll | lesen | lesen, exportieren | – | – | – | – |
| E-Mail-Vorlagen | – | – | ja | – | – | – |
| Termine | – | – | ja | – | eigene Termine (Tagesliste, nur Anlässe des eigenen Dienstes) | – |
| Schreiben erstellen, freigeben, versenden, QR-Code sperren | – | – | ja | – | – | – |
| Textvorlagen und Briefpapier | – | – | ja | – | – | – |
| Versandprotokoll (nur technisch, Schreiben maskiert) | ja (`system.smtp.manage`) | – | – | – | – | – |
| Berichte mit Personenbezug (CSV, XLSX, PDF) | – | – | ja | – | – | – |
| Bereichsübersicht Pflichtvorsorge (Anzahlen) | – | – | ja | eigener Bereich | – | – |
| Jahresplan exportieren | – | – | ja, auch aktueller Stand | – | freigegebener Stand | freigegebener Stand |
| Auszug der Vorsorgekartei, Verzicht | – | – | ja | – | – | – |
| Export für Behörden | – | – | ja | – | – | – |
| Aufbewahrungsfristen ändern, Löschsperren | – | – | ja | – | – | – |
| Aufbewahrungsfristen freigeben | – | ja | – | – | – | – |
| Löschprüfung und Löschung der Kartei | – | – | ja | – | – | – |
| Lösch- und Einsichtsprotokoll | – | ja | ja | – | – | – |

„später“: im Pflichtenheft vorgesehen, in 0.5.0 noch nicht umgesetzt (Vorschläge zum Katalog). Seit 0.5.0 ergänzt das Update die Standardrollen um die Rechte für Berichte, Exporte, Auszug, Aufbewahrung und Prüfeinsicht wie oben; vorhandene Rechte bleiben, selbst angelegte Rollen bleiben unverändert. Das Audit-Recht der Administration gibt **keinen** Zugang zum Lösch- und Einsichtsprotokoll. Siehe `ENTWICKLUNGSPLAN.md`.

## 5. Durchsetzung

- Jeder Endpunkt trägt eine Policy-Markierung; `tests/api/test_policy_coverage.py` schlägt fehl, wenn ein Endpunkt ohne Prüfung hinzukommt oder Personendaten-Endpunkte keine objektbezogene Prüfung verwenden.
- Quittierungsrechte gelten für alle Zugangswege gleich (Oberfläche, Sammelbearbeitung, Import, direkter API-Aufruf). Der CSV-Import kann keine Durchführungen anlegen.
- Die Ansicht „Status meines Bereichs“ gibt serverseitig nur die oben genannten Felder aus; Ablehnungen und Bescheinigungen sind auch über direkte Aufrufe nicht erreichbar (A10).
- Das Öffnen einer Fallakte wird im Audit-Protokoll festgehalten (`case.viewed`).
- Jahresplanung: Abstimmungen über das eigene Konto nur mit dem Abstimmungsrecht der jeweiligen Rolle; externe Abstimmungen erfasst nur `plan.manage`. Vorschläge der Bereichsleitung zu einer anderen Einheit werden wie unbekannte Einträge beantwortet (404). Die Auswertung enthält nur Anzahlen; Namen und Personalnummern sind auch über direkte Aufrufe nicht erreichbar (`tests/api/test_planning.py`).
- QR-Code und Referenz sind keine Zugangsberechtigung: Auflösung nur nach Anmeldung mit `completion.confirm_physician`; ein Schreiben ist nur sichtbar, wenn mindestens ein Anlass zu einem Dienst gehört, dem das Konto (noch) zugeordnet ist – sonst dieselbe Antwort wie bei einem unbekannten Code (A19). Sichtbar sind nur die Anlässe des eigenen Dienstes. Jede Auflösung und Referenzsuche wird protokolliert (`qr.resolved`, `letter.looked_up`).
