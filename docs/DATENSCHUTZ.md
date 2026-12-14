# Datenschutz – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Stand | 14.12.2026 (Version 0.4.0) |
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
| Durchführung | Datum, Herkunft (Betriebsarzt am Arbeitsplatz oder mobil, Personalabteilung), Bezug zum Schreiben, Nachweisart, ärztliches Folgedatum, Bescheinigungsstatus | **Diagnosen, Befunde, Laborwerte, Impfstatus, Impfpasskopien, Eignungsbewertungen, medizinische Freitexte** |
| Termine | Tag, Uhrzeit, Ort, Dienst, Zuordnung zu Fällen, Status je Anlass (geplant, wahrgenommen, nicht wahrgenommen, abgesagt), organisatorischer Änderungsgrund | Gründe für Nichtwahrnehmung, medizinische Angaben |
| Schreiben | Art, Anlässe, Termin, Rückmeldefrist, eingefrorenes PDF mit Name, Anschrift und Anlass, E-Mail-Betreff und -Text, Zustellweg, Zeitpunkte, Übergabe, Rückläufer- und Storno-Hinweis (organisatorisch) | Gesundheitsangaben, Diagnosen |
| Vorsorgebescheinigung (Datei) | arbeitgeberseitige Bescheinigung nach § 6 Abs. 3 Nr. 3 ArbMedVV als PDF oder Bild; bei Entfernen als Fehlablage nur Zeitpunkt, Person und Grund | **Befunde, Atteste, ärztliche Unterlagen**, Kamera- und Ortsangaben (EXIF werden entfernt) |
| QR-Code | nur Prüfwert (SHA-256) einer zufälligen Kennung je Schreiben, Ausgabe- und Sperrzeitpunkt, Sperrgrund (organisatorisch) | Personenbezug im Code selbst; Kamerabilder |
| Jahresplanung | Planeinträge (Tag/Zeitraum, Dienst, Standort, Bereich, Maßnahme, Kapazität, organisatorischer Hinweis), Abstimmungen (Beteiligte, Datum, Weg, organisatorische Rückmeldung; bei externer Abstimmung Name und Art), Vorschläge mit Begründung, Änderungshistorie | **Personen** im Plan, medizinische Inhalte |
| Benutzer | Konto, Rollen, Anmeldungen, Audit-Einträge | – |

Die Schnittstelle lehnt Eingaben mit zusätzlichen, nicht vorgesehenen Feldern ab (z. B. „befund“, „grund“).

## 3. Schutzmaßnahmen (umgesetzt bis 0.4.0)

- Rollen- und objektbezogene Rechte nach dem Minimalprinzip; Administration ohne Zugriff auf Vorsorgedaten; Bereichsleitungen nur mit Handlungsstatus bei Pflichtvorsorge; Betriebsärzte nur für Fälle des eigenen Dienstes und bis zum Ende der Beauftragung (`ROLLEN_RECHTE.md`).
- Vergabe von Rechten mit Zugriff auf Vorsorgedaten nur mit Begründung; jede Vergabe und jeder Entzug im Audit-Protokoll.
- Protokollierung des Öffnens einer Fallakte, fachlicher Änderungen, Quittierungen und Berichtigungen. Das Audit-Protokoll enthält Referenzen, keine Inhalte, und ist durch eine Hash-Kette gegen Veränderung gesichert.
- Benachrichtigungen und Erinnerungs-E-Mails ohne Namen und ohne Vorsorgeanlässe.
- Berichtigungen ohne Löschen: alte Angaben bleiben als „ersetzt“ sichtbar.
- Keine externen Dienste, keine Webfonts, kein CDN; Betrieb vollständig in der eigenen Infrastruktur.
- Verschlüsselte Übertragung über den externen Reverse-Proxy (TLS); Sitzungs-Cookies `Secure`, `HttpOnly`, `SameSite=Strict`; Geheimnisse verschlüsselt in der Datenbank.
- In der App-Version (PWA) werden keine Personendaten auf dem Gerät zwischengespeichert.
- **Schreiben (ab 0.2.0):** kein automatischer Versand; jedes Schreiben wird von der Personalabteilung geprüft und freigegeben. Pflicht- und Angebotsvorsorge in getrennten Schreiben. PDF-Dateinamen und Referenzen enthalten weder Namen noch Anlass. Das Abrufen eines freigegebenen PDFs wird protokolliert. Im Versandprotokoll sieht die Administration bei Schreiben weder Empfänger noch Betreff.
- **E-Mail-Versand:** Schreiben gehen nur an die hinterlegte dienstliche Adresse. Die mitgelieferten Vorlagen nennen den konkreten Anlass nur im PDF-Anhang, nicht im Betreff oder E-Mail-Text (die Personalabteilung kann das in eigenen Vorlagen ändern). Ob der Versand per E-Mail für Vorsorgeanlässe zulässig ist oder nur Papier genutzt wird, entscheidet der Verantwortliche (OE-15).
- **Hochgeladene Dateien** werden vor dem Speichern auf Schadsoftware geprüft; der Virenscanner läuft im eigenen Netz und überträgt keine Dateien nach außen.
- **QR-Code (ab 0.3.0):** Der Code ist eine zufällige, nicht sprechende Kennung ohne Namen, Anlass oder Zugangsberechtigung. Gespeichert wird nur ein Prüfwert. Auflösung nur nach Anmeldung und nur für Betriebsärzte des zuständigen Dienstes; für alle anderen sieht ein gültiger Code aus wie ein unbekannter (A19). Gültigkeit begrenzt (Standard Termin + 90 Tage), automatische Sperre bei Storno und Ersatz, Sperre von Hand. Testvorschauen tragen einen festen Vorschau-Code, der nie quittiert.
- **Mobile Quittierung:** Angezeigt werden nur Name, Personalnummer, Termin und die Anlässe des eigenen Dienstes – keine Anschrift, keine E-Mail-Adresse, keine Angaben aus anderen Anlässen. Der Scan allein bestätigt nichts; jeder Anlass wird ausdrücklich ausgewählt. Kamerabilder werden nur im Arbeitsspeicher des Geräts ausgewertet und weder gespeichert noch übertragen; die Erkennung läuft vollständig im Browser ohne externen Dienst.
- **Jahresplanung (ab 0.4.0):** Der Plan enthält keine Personen. Die Auswertung (Fälligkeit, Abdeckung, Durchführung, Lücken) gibt nur Anzahlen je Monat, Dienst, Standort und Maßnahme aus und ist nur mit dem Recht „Aggregierte Planungsübersicht“ abrufbar; die Bereichsleitung und der Datenschutz haben es in den Standardrollen nicht. Vorschläge der Bereichsleitung sind auf den eigenen Bereich begrenzt; sie sieht nur ihre eigenen Vorschläge. Abstimmungen, Rückmeldungen und Vorschläge sind als organisatorisch gekennzeichnet; die Oberfläche weist auf das Verbot medizinischer Inhalte hin.
- **Bescheinigungen:** Abruf nur durch die Personalabteilung, jeder Abruf protokolliert; der hochladende Betriebsarzt kann die Datei danach nicht mehr abrufen. Fotos werden neu kodiert, Metadaten (EXIF, z. B. Ort und Gerät) entfallen. Fehlabgelegte Befunde werden über „Als Fehlablage entfernen“ sofort inhaltlich gelöscht (§9).

## 4. Noch offen (spätere Phasen)

- Lösch- und Aufbewahrungskonzept, Auszug der Vorsorgekartei beim Ausscheiden, Export für Behörden (Phase 5, OE-05).
- Anlassbezogenes, protokolliertes Lesen für die Rolle Datenschutz (Phase 5).
- Aufbewahrungsdauer der Schreiben, Versandnachweise und hochgeladenen Bescheinigungen (OE-05).
- Nutzung privater Geräte durch externe Betriebsärzte für die mobile Quittierung (OE-14).
- Kleine Zählwerte in aggregierten Auswertungen (z. B. „1“ in einem Monat und Standort) können in kleinen Einheiten Rückschlüsse auf Personen zulassen. Eine Mindestgröße für die Anzeige ist nicht umgesetzt (OE-23).
