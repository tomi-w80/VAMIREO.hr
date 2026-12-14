# CLAUDE.md – Arbeitsregeln für VAMIREO.hr

Verbindliche Grundlagen sind `docs/PFLICHTENHEFT_VAMIREO_hr.md` (fachlich) und das Dokument „Technische Anforderungen VAMIREO“ (Fassung 1.3, Repository `tomi-w80/VAMIREO.sys`, technisch). Abweichungen davon stehen in `docs/ARCHITEKTUR.md` §9. Vor Änderungen die passenden Planungsdokumente in `docs/` lesen.

## Projektstand

- Aktuelle Phase steht in `docs/ENTWICKLUNGSPLAN.md` (Kopfzeile „Aktueller Projektstatus“). Bei Phasenwechsel aktualisieren.
- Die Anwendung niemals als produktionsbereit bezeichnen, solange die Definition of Done (TA-V05, Abnahmekriterien Pflichtenheft §11) nicht erfüllt und die Freigabe durch den Auftraggeber nicht erfolgt ist.

## Nicht verhandelbare Regeln

1. **Keine realen Beschäftigten- oder Gesundheitsdaten** in Code, Tests, Fixtures, Logs, Commits oder externen Diensten. Nur fiktive Daten.
2. **Keine externen KI-Dienste** für Personaldaten; keine automatisierte Bewertung oder Entscheidung. Das System rechnet Fristen, es entscheidet nicht.
3. **Jede fachliche Aktion serverseitig autorisieren** über `app/authz` (objektbezogen, Geltungsbereich). Neue Endpunkte ohne Policy-Prüfung lassen den Policy-Abdeckungstest fehlschlagen – nicht umgehen.
4. **Fallstatus nur über die Fachdienste** `app/services/cases.py` (Abgleich, Beenden statt Löschen) und `app/services/completions.py` (Quittierung, Berichtigung als neuer Eintrag). Keine Diagnosen, Befunde, Ablehnungsgründe oder medizinischen Freitexte speichern (Pflichtenheft §9).
5. **Administratoren erhalten nie automatisch fachliche Rechte.** Neue Benutzer haben keine Rechte.
6. **Genau eine AD-Zugangsgruppe.** Rollen werden ausschließlich intern vergeben. LDAP-Zertifikatsprüfung ist nicht abschaltbar.
7. **Keine Geheimnisse** im Repository, in Logs oder API-Antworten. Keine personenbezogenen Daten in technischen Logs.
8. **Original-Logo** aus `assets/branding/` unverändert verwenden; kein Ersatzlogo erzeugen.
9. **Keine Platzhalter als fertig ausgeben.** Nicht implementierte Funktionen sind in der Oberfläche nicht sichtbar und in der Anforderungsmatrix nicht als umgesetzt markiert.
10. **Keine externen Laufzeitabhängigkeiten** (CDN, Webfonts, CAPTCHA-Dienste).

## Arbeitsweise

- Oberfläche, Fehlermeldungen und Dokumentation auf Deutsch; Code-Bezeichner auf Englisch, fachliche Statusschlüssel auf Deutsch (siehe `docs/DATENMODELL.md`).
- Zeitpunkte als UTC speichern, fachlich in `Europe/Berlin` rechnen und anzeigen.
- Nach jeder Phase: Tests ausführen, `docs/TESTREPORT.md` und `docs/ANFORDERUNGSMATRIX.md` aktualisieren, `CHANGELOG.md` ergänzen. Nicht ausgeführte Tests nie als bestanden ausweisen; Simulationen (Test-AD, Mailpit) kennzeichnen.
- Entscheidungen mit Auswirkung auf den Auftraggeber in `docs/OFFENE_ENTSCHEIDUNGEN.md` eintragen statt stillschweigend festzulegen.
- **Handbuch fortschreiben:** Jede Änderung an Bedienung oder Administration ergänzt im selben Commit `docs/BENUTZERHANDBUCH.md` bzw. `docs/ADMINISTRATION.md` (TA-H03). Beide erscheinen in der Anwendung unter sys → Info → Handbuch; `CHANGELOG.md` speist die Software-Info.
