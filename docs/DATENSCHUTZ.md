# Datenschutz – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (Version 0.1.0) |
| Zweck | Beschreibung der Verarbeitung als Grundlage für Verzeichnis der Verarbeitungstätigkeiten, Informationspflichten und Datenschutz-Folgenabschätzung. **Keine Rechtsprüfung** – diese obliegt dem Verantwortlichen (Pflichtenheft §9, `OFFENE_ENTSCHEIDUNGEN.md` OE-16). |

## 1. Zweck der Verarbeitung

Organisatorische Vorsorgekartei des Arbeitgebers nach § 3 Abs. 4 ArbMedVV: ob, wann und aus welchem Anlass eine arbeitsmedizinische Vorsorge angeboten, veranlasst und durchgeführt wurde, sowie die daraus folgenden Fristen. Die Anwendung ist **keine Patientenakte** und trifft keine arbeitsmedizinischen Entscheidungen.

## 2. Verarbeitete Daten

| Kategorie | Daten | Nicht erfasst |
|---|---|---|
| Beschäftigte | Personalnummer, Anrede, Name, dienstliche E-Mail, Postanschrift (optional), Organisationseinheit, Standort, Beschäftigungsbeginn/-ende, Status | private Kontaktdaten |
| Tätigkeit | Zuordnung zu Tätigkeitsprofilen mit Beginn und Ende | – |
| Vorsorgefälle | Anlass (Maßnahme), Art, Fristen, Ampel, Klärfälle, individuelle Begründung (organisatorisch) | medizinische Begründungen |
| Angebote | Datum, Weg, Rückmeldung (offen/angenommen/abgelehnt) | **Ablehnungsgründe** |
| Durchführung | Datum, Herkunft (Betriebsarzt/Personalabteilung), Nachweisart, ärztliches Folgedatum, Bescheinigungsstatus | **Diagnosen, Befunde, Laborwerte, Impfstatus, Impfpasskopien, Eignungsbewertungen, medizinische Freitexte** |
| Benutzer | Konto, Rollen, Anmeldungen, Audit-Einträge | – |

Die Schnittstelle lehnt Eingaben mit zusätzlichen, nicht vorgesehenen Feldern ab (z. B. „befund“, „grund“).

## 3. Schutzmaßnahmen (umgesetzt in 0.1.0)

- Rollen- und objektbezogene Rechte nach dem Minimalprinzip; Administration ohne Zugriff auf Vorsorgedaten; Bereichsleitungen nur mit Handlungsstatus bei Pflichtvorsorge; Betriebsärzte nur für Fälle des eigenen Dienstes und bis zum Ende der Beauftragung (`ROLLEN_RECHTE.md`).
- Vergabe von Rechten mit Zugriff auf Vorsorgedaten nur mit Begründung; jede Vergabe und jeder Entzug im Audit-Protokoll.
- Protokollierung des Öffnens einer Fallakte, fachlicher Änderungen, Quittierungen und Berichtigungen. Das Audit-Protokoll enthält Referenzen, keine Inhalte, und ist durch eine Hash-Kette gegen Veränderung gesichert.
- Benachrichtigungen und Erinnerungs-E-Mails ohne Namen und ohne Vorsorgeanlässe.
- Berichtigungen ohne Löschen: alte Angaben bleiben als „ersetzt“ sichtbar.
- Keine externen Dienste, keine Webfonts, kein CDN; Betrieb vollständig in der eigenen Infrastruktur.
- Verschlüsselte Übertragung über den externen Reverse-Proxy (TLS); Sitzungs-Cookies `Secure`, `HttpOnly`, `SameSite=Strict`; Geheimnisse verschlüsselt in der Datenbank.
- In der App-Version (PWA) werden keine Personendaten auf dem Gerät zwischengespeichert.

## 4. Noch offen (spätere Phasen)

- Lösch- und Aufbewahrungskonzept, Auszug der Vorsorgekartei beim Ausscheiden, Export für Behörden (Phase 5, OE-05).
- Anlassbezogenes, protokolliertes Lesen für die Rolle Datenschutz (Phase 5).
- Upload arbeitgeberseitiger Vorsorgebescheinigungen mit Verfahren für versehentlich eingegangene Befunde (Phase 3).
