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

## 3. Schutzmaßnahmen (umgesetzt bis 0.6.0)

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

- **Berichte und Exporte (ab 0.5.0):** Berichte zeigen nur den eigenen Geltungsbereich. Personenbezogene Berichte erfordern ein eigenes Recht; die Angebotsübersicht, die Jahresvorschau, die Bereichsübersicht und der Jahresplan enthalten nur Anzahlen bzw. organisatorische Angaben. Rückmeldungen zu Angeboten (Teilnahme, Ablehnung) erscheinen in keinem Bericht. Jeder Download (CSV, XLSX, PDF) wird mit Format, Filtern und Zeilenzahl protokolliert, ohne Inhalte. Exportdateien werden nicht auf dem Server gespeichert; Tabellenzellen werden gegen Formel-Ausführung in Tabellenprogrammen geschützt. PDF-Exporte mit Personenbezug tragen den Hinweis „Vertraulich“.
- **Datensicherung (ab 0.6.0):** Sicherungen sind mit AES-256-GCM verschlüsselt (Schlüssel `backup_key`, getrennt vom Master-Key und von den Sicherungen aufzubewahren) und werden nach dem Schreiben vollständig geprüft. Die Wiederherstellung meldet alle Benutzer ab, wiederholt alle im Löschjournal verzeichneten Löschungen und prüft die Hash-Kette des Audit-Protokolls. Gelöschte Personen bleiben in älteren Sicherungen enthalten, bis diese nach der festgelegten Aufbewahrung entfernt werden (OE-27).
- **Auszug und Behördenexport:** Der Auszug für die beschäftigte Person enthält Anlässe, Durchführungen (ohne Befunde) und Angebote einschließlich ihrer eigenen Rückmeldungen; der Export für eine Behörde nur mit Angabe von Behörde und Aktenzeichen und ohne Rückmeldungen. Gespeichert wird nur ein Nachweis (Art, Zweck, Person, Zeitpunkt, SHA-256-Prüfsumme), nicht die Datei.

## 4. Lösch- und Aufbewahrungskonzept (ab 0.5.0)

| Kategorie | Vorschlag (Entwurf, OE-05) | Beginn | Löschung |
|---|---|---|---|
| Vorsorgekartei (Stammdaten, Anlässe, Quittierungen, Angebote, Bescheinigungen, Schreiben einer Person) | 3 Monate | Beschäftigungsende | nach Löschprüfung durch die Personalabteilung, nie automatisch |
| Inhalt von Schreiben (PDF, E-Mail-Text und -Anhang) | 36 Monate | Versand, Übergabe oder Storno | täglich automatisch; der Versandnachweis bleibt |
| Schreiben und Versandnachweise | 60 Monate | Versand, Übergabe oder Storno | täglich automatisch; der Angebotsnachweis in der Kartei bleibt |
| Dateien von Bescheinigungen | 0 = mit der Kartei | Hochladen | mit der Kartei bzw. nach eigener Frist täglich |
| Protokolle des CSV-Imports | 3 Monate | Import | täglich automatisch |

- **Wirksamkeit:** Fristen sind nach der Installation Entwürfe und werden **nicht** angewendet. Erst die Freigabe durch eine zweite Person (Rolle Datenschutz) macht sie wirksam; jede Änderung setzt die Frist wieder auf Entwurf.
- **Löschprüfung (§9):** Vor der Löschung der Kartei prüft das System: Beschäftigung beendet, Frist freigegeben und abgelaufen, Auszug übergeben oder Verzicht dokumentiert, keine offene nachgehende Vorsorge, keine Löschsperre, keine offenen Schreiben, keine künftigen Termine. Die Personalabteilung löscht nach Bestätigung mit der Personalnummer – das System entscheidet nicht selbst.
- **Löschsperre:** für abweichende Aufbewahrungspflichten (z. B. laufendes Verfahren) mit Grund und Prüfdatum, ohne medizinische Angaben.
- **Löschprotokoll:** Zeitpunkt, Kategorie, Regel, Anzahl gelöschter Datensätze und interne Kennung – ohne Namen und Personalnummer. Lesbar für Personalabteilung und Datenschutz, nicht für die Administration.
- **Datensicherungen:** Nach einer Rücksicherung wiederholt `hr-cli reapply-deletions` alle Löschungen aus dem Löschjournal; das Journal liegt in einem eigenen Volume außerhalb der Datenbanksicherung (`ADMINISTRATION.md`).
- **Audit-Protokoll:** Einträge enthalten nur Kennungen und bleiben nach der Löschung bestehen (Nachweis der Löschung); Bereinigung nach der Frist unter sys → Einstellungen.

## 5. Betroffenenrechte und Prüfeinsicht

- **Auskunft und Auszug:** Der Auszug der Vorsorgekartei (PDF) dient auch der Auskunft nach Art. 15 DSGVO; ergänzend liefert das Audit-Protokoll die Empfänger (Versand) und Zugriffe.
- **Berichtigung:** über die Fachdienste (Berichtigung als neuer Eintrag, alte Angabe sichtbar).
- **Löschung:** über die Löschprüfung nach Fristablauf; vorher nur, wenn keine Aufbewahrungspflicht entgegensteht (Entscheidung des Verantwortlichen, OE-05).
- **Prüfeinsicht des Datenschutzes:** Die Rolle Datenschutz liest keine Fälle, sondern nimmt Einsicht in die Kartei einer einzelnen Person über die exakte Personalnummer und einen Anlass (mindestens 5 Zeichen, optional Aktenzeichen). Jede Einsicht wird protokolliert; das Einsichtsprotokoll zeigt keine Namen und ist für die Personalabteilung sichtbar.

## 6. Noch offen

- Konkrete Aufbewahrungsfristen und deren Freigabe (OE-05); Mindestgröße für Zählwerte in Berichten ohne Personenbezug (OE-23).
- Inhalt des Auszugs und Umfang des Behördenexports (OE-25).
- Häufigkeit, Speicherort und Aufbewahrung der Datensicherungen sowie Verwahrung des Sicherungsschlüssels (OE-27).
- Nutzung privater Geräte durch externe Betriebsärzte für die mobile Quittierung (OE-14).
- Kleine Zählwerte in aggregierten Auswertungen (z. B. „1“ in einem Monat und Standort) können in kleinen Einheiten Rückschlüsse auf Personen zulassen. Eine Mindestgröße für die Anzeige ist nicht umgesetzt (OE-23).
