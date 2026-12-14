# Offene Entscheidungen – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (0.1.0) |
| Zweck | Punkte, die der Auftraggeber entscheidet. Bis dahin arbeitet die Entwicklung mit dem genannten **Vorschlag**. Entscheidungen der VAMIREO-Familie (TA-OE-01 bis TA-OE-12) stehen in den Technischen Anforderungen VAMIREO §17 und gelten hier unverändert. |

Status: **offen** · **vorgeschlagen** (Vorschlag umgesetzt, Bestätigung fehlt) · **entschieden**

| ID | Thema | Vorschlag / Annahme für die Entwicklung | Entscheidet | Spätestens | Status |
|---|---|---|---|---|---|
| OE-01 | Fachliche Freigabe des Pflichtenhefts v1.1 („Erweiterter Entwurf zur fachlichen Freigabe“) | Umsetzung von Phase 1 auf Grundlage des Entwurfs | Auftraggeber | vor Phase 2 | offen |
| OE-02 | Konkrete Rechte und Sichtbarkeit je Rolle (Personalabteilung, Bereichsleitung, Datenschutz, Betriebsarzt, Arbeitsschutz); Beteiligung von Datenschutz und Interessenvertretung | Standardrollen laut `ROLLEN_RECHTE.md` §4; Bereichsleitung sieht nur den Handlungsstatus bei Pflichtvorsorge; Datenschutz liest Katalog und Audit-Protokoll | Datenschutz / Personalabteilung / Interessenvertretung | vor Produktivbetrieb | vorgeschlagen |
| OE-03 | Tatsächliche Tätigkeitsprofile, Gefährdungsbeurteilungen, Vorsorgekatalog und anlassbezogene Fristen | Keine Katalogdaten im Auslieferungszustand; Pflege durch die Personalabteilung mit Betriebsarzt und Arbeitsschutz. Beispieldaten nur über `hr-cli seed-demo` (nicht in Produktion) | Personalabteilung / Betriebsarzt / Arbeitsschutz | vor Produktivbetrieb | offen |
| OE-04 | Importquelle und führende Personal-ID; Format der CSV-Datei | CSV mit Semikolon oder Komma, UTF-8; Spaltenzuordnung in der Oberfläche; führend ist die Personalnummer | Personalabteilung / IT | vor Produktivbetrieb | vorgeschlagen |
| OE-05 | Aufbewahrungs- und Löschfristen (Vorsorgekartei nach Beschäftigungsende, Angebotsschreiben, Versandnachweise, Rückmeldungen, Audit, Exporte, Backups) | Noch keine automatische Löschung in 0.1.0; Löschkonzept in Phase 5 | Datenschutz / Personalabteilung | Phase 5 | offen |
| OE-06 | Navigationsfarbe der Anwendung (TA-F01) | „Pflaume“ `#3b2455`, unterscheidbar von Petrol (recruiting) und Lebenshilfe-Blau; Kontraste in `ARCHITEKTUR.md` §7. Bitte in die Liste der vergebenen Farben in VAMIREO.sys (TA §16.2) aufnehmen | Auftraggeber | vor Produktivbetrieb | vorgeschlagen |
| OE-07 | Virenprüfung und Ablage von Dateien | Kein ClamAV-Dienst in 0.1.0, weil keine Dateien gespeichert werden (CSV-Import wird nur als Text gelesen). Mit dem Upload von Vorsorgebescheinigungen (Phase 3) kommt die Virenprüfung wie in VAMIREO.recruiting hinzu | IT | Phase 3 | vorgeschlagen |
| OE-08 | Nachweisarten für die Quittierung durch die Personalabteilung | „Vorsorgebescheinigung“ und „sonstiger Nachweis“ (mit optionaler Bezeichnung, z. B. Ablageort); keine medizinischen Inhalte | Personalabteilung / Datenschutz | vor Produktivbetrieb | vorgeschlagen |
| OE-09 | Zugang externer Betriebsärzte | Personenbezogene lokale Konten oder AD-Konten in der Zugangsgruppe, zugeordnet zu einem Betriebsarztdienst mit Ende der Beauftragung; Zugriff nur auf Fälle des Dienstes | IT / Datenschutz | vor Produktivbetrieb | vorgeschlagen |
| OE-10 | Konto für den internen Arbeitsschutz | Eigene Rolle „Interner Arbeitsschutz“ mit Katalog und aggregierter Jahresvorschau, ohne Personenbezug und ohne Quittierungsrechte; alternativ dokumentiert die Personalabteilung die Abstimmung | Auftraggeber | Phase 4 | vorgeschlagen |
| OE-11 | Erinnerungen: Empfänger und Wochenmail | Zusammengefasste Benachrichtigung in der Anwendung je zuständiger Person (90/60/30 Tage je Maßnahme änderbar, Überfälligkeit, Zustellfehler); montags E-Mail mit Zählwerten, unter sys → Einstellungen abschaltbar | Personalabteilung | vor Produktivbetrieb | vorgeschlagen |
| OE-12 | Bedeutung von „demnächst fällig“ (gelbe Ampel) | Fälligkeit innerhalb der größten Erinnerungsstufe der Maßnahme (Standard 90 Tage) | Personalabteilung | vor Produktivbetrieb | vorgeschlagen |
| OE-13 | Fällt ein Profilwechsel auf einen Tag in der Vergangenheit: Umgang mit unbekannter Historie | Klärfall „Historie unbekannt“; die Personalabteilung klärt (bisherige Vorsorge erfassen oder „keine bisherige Vorsorge“ bestätigen). Es wird keine Erledigung angenommen | Personalabteilung | vor Produktivbetrieb | vorgeschlagen |
| OE-14 | Mobile Bereitstellung, Gültigkeit der QR-Referenzen, Bescheinigungsprozess | PWA der Anwendung (bereits installierbar), Kamera-Scanner in Phase 3; Gültigkeitsdauer administrierbar, Vorschlag 90 Tage | Auftraggeber / Datenschutz | Phase 3 | offen |
| OE-15 | Versandweg und Briefpapier | Einzelversand per E-Mail über das SMTP der Anwendung, Papierübergabe dokumentierbar; Briefpapier je Einheit/Standort | Personalabteilung / Datenschutz | Phase 2 | offen |
| OE-16 | Datenschutz-Folgenabschätzung, Verzeichnis der Verarbeitungstätigkeiten, Informationspflichten | Durch den Verantwortlichen vor Produktivbetrieb; die Anwendung liefert die Beschreibung der Verarbeitung (`DATENSCHUTZ.md`) | Datenschutz | vor Produktivbetrieb | offen |
| OE-17 | AD-Zugangsgruppe, LDAP-Server, Zertifikate; SMTP-Verbindung | Wie in VAMIREO.recruiting: eine Gruppe (Vorschlag `VAMIREO-hr`), LDAPS mit Zertifikatsprüfung; Einrichtung in der Installation, nicht im Repository | IT | vor Produktivbetrieb | offen |
