# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.
Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [Semantic Versioning](https://semver.org/lang/de/). Vor 1.0.0 entspricht die Minor-Version der abgeschlossenen Entwicklungsphase (`0.<Phase>.<Korrektur>`).

## [Unveröffentlicht]

## [0.6.4] – 2026-12-15

### Behoben

- **Windows-Anmeldung bei vielen AD-Gruppen:** Der projekteigene Proxy wies Kerberos-Tickets über 8 KB mit Fehler 400 ab. Solche Tickets entstehen bei Personen in vielen AD-Gruppen. Er nimmt jetzt Header bis 64 KB an (Windows erzeugt höchstens 48 000 Byte). Ein externer Nginx davor braucht dieselbe Einstellung (`INSTALLATION.md` §3.5).

### Geändert

- Installationsanleitung: Aufbau mit externem Proxy auf einem anderen Rechner (`HR_HTTP_BIND`, `HR_TRUSTED_PROXIES`) und Hinweise zur Windows-Anmeldung über den Proxy.
- Administrationshandbuch: Keytab-Rechte und Neuerzeugung des Backends nach dem Ablegen der Keytab präzisiert.

## [0.6.3] – 2026-12-15

### Geändert

- **Virenprüfung für alle Uploads** (TA-X02): Auch das Logo der Anwendung und Profilbilder werden jetzt vor dem Speichern mit ClamAV geprüft, wie schon Briefpapier und Vorsorgebescheinigungen. Bei Befund wird die Datei abgewiesen und im Audit-Protokoll vermerkt (`config.logo.rejected`, `user.avatar.rejected`); ein vorhandenes Logo oder Profilbild bleibt. Ist der Virenscanner nicht erreichbar, wird der Upload abgelehnt statt ungeprüft angenommen.
- Die Virenprüfung aller Uploads läuft über eine gemeinsame Funktion, damit Verhalten und Meldungen überall gleich sind.

## [0.6.2] – 2026-12-15

### Hinzugefügt

- **Hilfe zur Seite:** Das „?“ in der Kopfzeile öffnet das Handbuch am Abschnitt, der die aktuelle Seite beschreibt (TA-H07). Ein automatischer Test stellt sicher, dass jede Seite einen Verweis hat und alle Verweise auf vorhandene Abschnitte zeigen.

### Geändert

- **Administrationshandbuch nur mit Sys-Rechten** (TA-H09): Konten ohne Recht im Verwaltungsbereich „sys“ sehen nur das Benutzerhandbuch; Reiter, Suchtreffer und Hilfe-Verweise des Administrationshandbuchs entfallen für sie.
- Audit-Protokoll und Systeminformationen werden erst beim Aufruf geladen; die Oberfläche startet dadurch etwas schneller.

## [0.6.1] – 2026-12-15

### Geändert

- **Standardport 8481 statt 8480.** 8480 ist der Standardport von VAMIREO.recruiting; beide Anwendungen laufen jetzt ohne Anpassung nebeneinander. Bestehende Installationen behalten den Port aus ihrer `.env`; wer dort noch `HR_HTTP_PORT=8480` stehen hat und Recruiting auf demselben Server betreibt, ändert den Wert und startet mit `docker compose up -d` neu (danach Ziel im externen Reverse-Proxy anpassen).
- `scripts/install.sh` prüft vor dem Start, ob der Port frei ist, und bricht sonst mit einem Hinweis ab, statt beim Start der Container zu scheitern.

## [0.6.0] – 2026-12-15

Phase 6 des Pflichtenhefts, Teil im Repository: **Betriebsskripte, verschlüsselte Datensicherung, automatisierter Wiederherstellungstest, Abnahmeprotokoll**. **Nicht produktionsbereit.** Die Abnahme in der Umgebung des Auftraggebers (Active Directory, Mailserver, Terminalserver, Smartphones, Druck, Last- und Penetrationstest) steht aus.

### Hinzugefügt

- **Installation** mit `scripts/install.sh`: prüft Docker, erzeugt Secrets und `.env`, baut und startet, legt den ersten Administrator an. `--test` richtet eine Testinstallation ohne TLS ein, `--demo` lädt fiktive Demodaten.
- **Verschlüsselte Datensicherung** mit `scripts/backup.sh`: Datenbank und Löschjournal, AES-256-GCM mit eigenem Schlüssel `backup_key`, im laufenden Betrieb, ohne Klartext auf der Platte; jede Sicherung wird nach dem Schreiben vollständig geprüft. `--keep` begrenzt die Zahl der Generationen.
- **Wiederherstellung** mit `scripts/restore.sh`: prüft die Sicherung vollständig, ersetzt die Datenbank, meldet alle Benutzer ab, ergänzt das Löschjournal, migriert, wiederholt alle Löschungen, prüft die Audit-Kette und gibt die Dauer aus. `--verify-only` prüft nur.
- **Update** mit `scripts/update.sh`: ergänzt fehlende Secrets, baut die Images, sichert den laufenden Stand und startet mit Datenbankmigration neu; Downgrades werden abgewiesen.
- **Deinstallation** mit `scripts/uninstall.sh`; `--purge` löscht zusätzlich alle Daten nach Eingabe des Projektnamens.
- **Wiederherstellungstest** `scripts/check-restore.sh` (nur Testumgebungen): manipulierte Sicherung, Datenbankverlust bei erhaltenem Löschjournal, Totalverlust; Vergleich aller Tabellen und gemessene Dauer. Läuft in der CI bei jedem Commit.
- **Abnahmeprotokoll** `docs/ABNAHMEPROTOKOLL.md` für die Prüfung in der Umgebung des Auftraggebers.
- `hr-cli backup-encrypt`, `backup-decrypt`, `journal-export`, `journal-import` und der Werkzeugdienst `backup-tool` (ohne Netz, nur mit `docker compose run`).

### Geändert

- `scripts/generate-secrets.sh` erzeugt zusätzlich `backup_key`. **Beim Update von 0.5.0** ergänzt `scripts/update.sh` ihn automatisch; wer von Hand aktualisiert, ruft vorher `scripts/generate-secrets.sh` auf, sonst startet Compose nicht.
- Das Löschjournal ist jetzt Teil jeder Sicherung (verschlüsselt). Eine Wiederherstellung ergänzt das vorhandene Journal nur und entfernt nie Einträge.
- Installationsanleitung und Administrationshandbuch (§15) beschreiben Sicherung, Wiederherstellung, Update und Deinstallation; neue offene Entscheidung OE-27 (Datensicherung).

## [0.5.0] – 2026-12-15

Phase 5 des Pflichtenhefts: **Berichte und Exporte, Auszug der Vorsorgekartei, Lösch- und Aufbewahrungskonzept, Prüfeinsicht des Datenschutzes**. **Nicht produktionsbereit.** Die Aufbewahrungsfristen sind Vorschläge und wirken erst nach Freigabe durch den Datenschutz; Abnahme in der Umgebung des Auftraggebers folgt in Phase 6.

### Hinzugefügt

- **Auswertungen** unter „Auswertung und Datenschutz → Auswertungen“ mit Vorschau und Download als PDF, Excel (XLSX) oder CSV:
  - offene und überfällige Pflichtvorsorge, noch offene Angebotsfälle (mit Personenbezug, Personalabteilung);
  - fristgerechte Angebotsunterbreitung je Maßnahme (ohne Namen, ohne Rückmeldungen);
  - Terminplanung mit Kapazität und Belegung, Teilnehmerlisten nur mit Recht für personenbezogene Berichte;
  - Jahresvorschau und Bereichsübersicht der Pflichtvorsorge (nur Anzahlen; Bereichsleitung nur für den eigenen Bereich).
- **Export des Jahresplans** (A28): freigegebener Stand für Personalabteilung, Betriebsarzt und Arbeitsschutz; aktueller Arbeitsstand für die Personalabteilung. Ohne Personenbezug.
- **Auszug der Vorsorgekartei** als PDF beim Ausscheiden oder auf Anfrage, **Verzicht** mit Vermerk, **Export für Behörden** mit Behörde und Aktenzeichen (ohne Rückmeldungen). Gespeichert wird nur ein Nachweis mit Prüfsumme.
- **Aufbewahrungsfristen** je Kategorie (Vorsorgekartei, Inhalt von Schreiben, Schreiben mit Versandnachweis, Bescheinigungsdateien, Importprotokolle) mit Freigabe im Vier-Augen-Prinzip; tägliche Anwendung freigegebener Fristen um 03:37 Uhr.
- **Löschprüfung** ausgeschiedener Beschäftigter (A12): Frist, Auszug oder Verzicht, nachgehende Vorsorge, Löschsperre, offene Schreiben und künftige Termine werden geprüft; die Personalabteilung löscht nach Bestätigung mit der Personalnummer. **Löschsperren** mit Grund und Prüfdatum.
- **Löschprotokoll** ohne Namen und **Löschjournal** im eigenen Volume `deletion_journal`; `hr-cli reapply-deletions` wiederholt Löschungen nach einer Rücksicherung, `hr-cli run-retention` wendet die Fristen von Hand an.
- **Prüfeinsicht** für die Rolle Datenschutz: Kartei einer Person über die Personalnummer, nur mit Anlass, jede Einsicht protokolliert; Einsichtsprotokoll für Personalabteilung und Datenschutz.

### Geändert

- Neue Navigationsgruppe „Auswertung und Datenschutz“; die Startseite verweist auf Auswertungen, Prüfeinsicht und die Freigabe der Fristen.
- Die Seite einer Person zeigt den Abschnitt „Auszug der Vorsorgekartei“ und bei ausgeschiedenen Personen einen Verweis zur Löschprüfung.
- Schreiben, deren Inhalt nach Fristablauf entfernt wurde, sind als solche gekennzeichnet; das PDF ist dann nicht mehr abrufbar.
- Standardrollen erhalten beim Update zusätzliche Rechte (vorhandene Rechte bleiben, selbst angelegte Rollen bleiben unverändert): Personalabteilung Berichte, Auszug, Behördenexport, Fristen ändern, Löschung, Planexport; Bereichsleitung Bereichsübersicht; Betriebsarzt und Arbeitsschutz Planexport; Datenschutz Freigabe der Fristen und Prüfeinsicht.
- Compose: neues Volume `deletion_journal` für Backend und Worker.

### Sicherheit

- Neun neue Rechte (`report.*`, `record.*`, `retention.*`, `deletion.execute`, `privacy.inspect`, `plan.export`). Die Vergabe der personenbezogenen Rechte erfordert eine Begründung; das Audit-Recht der Administration öffnet weder Berichte noch Lösch- oder Einsichtsprotokoll.
- Jeder Download wird mit Format, Filtern und Zeilenzahl protokolliert, ohne Inhalte. Tabellenzellen sind gegen Formel-Ausführung geschützt; Dateinamen enthalten keine Namen.
- Das Löschprotokoll kann von der Anwendung nur ergänzt, nicht geändert werden.


## [0.4.0] – 2026-12-14

Phase 4 des Pflichtenhefts: **Anpassbare Jahresplanung**. **Nicht produktionsbereit.** Exporte (auch des Jahresplans) und Löschkonzept folgen in Phase 5; der Test in der Umgebung des Auftraggebers steht aus.

### Hinzugefügt

- **Jahresplanung** unter „Planung → Jahresplanung“, ein Plan je Kalenderjahr:
  - Praxistage (auch als Serie: wöchentlich, alle zwei Wochen oder monatlich), Zeitfenster und Ersatztermine, jeweils mit Dienst und optional Standort, Bereich, Maßnahme und Kapazität.
  - Einträge ändern, entfallen lassen, aufteilen und zusammenfassen; Ansicht als Liste, nach Monaten oder nach Quartalen.
  - Planstatus Entwurf, in Abstimmung, abgestimmt, freigegeben und geändert, mit Stand (Versionsnummer) und vollständiger Änderungshistorie.
- **Abstimmung und Freigabe:** Betriebsarzt und Arbeitsschutz stimmen mit dem eigenen Konto zu oder geben eine organisatorische Rückmeldung; alternativ erfasst die Personalabteilung eine externe Abstimmung (Person, Art, Datum). Die Freigabe ist erst nach Zustimmung beider Beteiligten möglich.
- **Änderungen nach der Freigabe:** Jede Änderung kann als wesentlich oder unwesentlich eingestuft werden; ohne Angabe gilt ein Vorschlag des Systems. Nach wesentlichen Änderungen ist vor der nächsten Freigabe eine erneute Zustimmung nötig. Einträge eines freigegebenen Plans bleiben sofort nutzbar.
- **Vorschläge** von Betriebsarzt, Arbeitsschutz und Bereichsleitung (nur für den eigenen Bereich); die Personalabteilung übernimmt sie in den Plan, markiert sie als übernommen oder lehnt sie mit Begründung ab.
- **Auswertung** je Monat, getrennt nach Fälligkeit, rechtzeitiger Abdeckung, Terminen, Plankapazität und Durchführung, dazu Lücken, Kapazitätsengpässe, Termine nach der Fälligkeit und Überschneidungen – nur als Anzahlen. „Einplanen“ übernimmt eine Lücke als vorbefülltes Zeitfenster.
- **Termine aus dem Plan:** Nach der ersten Freigabe legt „Termin anlegen“ zu einem Praxistag einen Termin an. Spätere Änderungen am Eintrag ändern den Termin mit; zu bereits übermittelten Schreiben entstehen Änderungsmitteilungen bzw. Absagen als Entwurf.
- Die Jahresvorschau verweist direkt auf die Jahresplanung.

### Geändert

- Die Navigation fasst Jahresplanung und Jahresvorschau in der Gruppe „Planung“ zusammen.
- Standardrollen erhalten beim Update zusätzliche Rechte (vorhandene Rechte bleiben unverändert, selbst angelegte Rollen werden nicht verändert): Personalabteilung bearbeitet und gibt frei; Betriebsarzt und Arbeitsschutz lesen, schlagen vor und stimmen ab; Bereichsleitung liest und schlägt für den eigenen Bereich vor; Datenschutz liest. Der Betriebsarzt erhält zusätzlich die aggregierte Planungsübersicht (nur Anzahlen).

### Sicherheit

- Sechs neue Rechte `plan.*`. Abstimmen kann nur, wer das Abstimmungsrecht der jeweiligen Rolle hat; externe Abstimmungen erfasst nur die Personalabteilung. Wer selbst zugestimmt hat, kann denselben Stand nicht freigeben.
- Die Auswertung gibt keine Namen oder Personalnummern aus und ist nur mit der aggregierten Planungsübersicht abrufbar.
- Neue Einträge im Audit-Protokoll für alle Vorgänge an Jahresplänen (`plan.*`).

## [0.3.0] – 2026-12-14

Phase 3 des Pflichtenhefts: **Mobile Quittierung per QR-Code und Vorsorgebescheinigungen**. **Nicht produktionsbereit.** Freigegebene Jahresplanung, Exporte und Löschkonzept folgen in den Phasen 4 und 5; der Test mit echten Smartphones und gedruckten Schreiben steht aus.

### Hinzugefügt

- **QR-Code in Schreiben:** Mit der neuen Variable `{{einladung.qr_code}}` erhält ein Schreiben bei der Freigabe einen QR-Code auf der ersten Seite, mit der Referenz darunter. Lage und Größe stellen Sie im Briefpapier ein. Die Standardvorlagen enthalten den Code, außer der Terminabsage; bereits angepasste Vorlagen ergänzen Sie selbst.
  - Der Code ist eine zufällige Kennung ohne Namen oder Anlass. Gespeichert wird nur ein Prüfwert.
  - Gültig bis zum Termin plus 90 Tage; die Dauer lässt sich unter sys → Einstellungen ändern (7–730 Tage).
  - Gesperrt wird der Code automatisch bei Storno, bei Ersatz durch eine Änderungsmitteilung oder Absage und wenn ein Schreiben nach einer Terminänderung zurück in den Entwurf geht. Die Personalabteilung kann ihn zusätzlich von Hand sperren, z. B. wenn ein Schreiben verloren ging.
  - Vorschauen tragen einen festen Vorschau-Code, mit dem sich nichts quittieren lässt.
- **Mobile Quittierung für Betriebsärzte** unter „Betriebsarzt → QR-Code scannen“, für Smartphone und Tablet gestaltet:
  - Scanner mit der Kamera des Geräts. Die Bilder werden nur im Gerät ausgewertet und nicht gespeichert.
  - Suche über die Referenz des Schreibens; sie funktioniert auch bei abgelaufenem oder gesperrtem Code.
  - Eigene Terminliste je Tag.
  - Jeder durchgeführte Anlass wird einzeln ausgewählt; nicht ausgewählte bleiben offen. Eine Erfolgsmeldung erscheint erst, wenn gespeichert ist. Nach einem Verbindungsabbruch sendet „Erneut senden“, ohne einen doppelten Eintrag zu erzeugen.
- **Vorsorgebescheinigung als Datei** (PDF, JPEG oder PNG, höchstens 10 MB):
  - Hochladen in der Fallakte durch die Personalabteilung; der Betriebsarzt kann zu seiner eigenen Quittierung ein Foto hochladen.
  - Jede Datei wird auf Schadsoftware geprüft. Fotos werden ohne Kamera- und Ortsangaben gespeichert.
  - Ansehen nur durch die Personalabteilung, jeder Abruf wird protokolliert.
  - „Als Fehlablage entfernen“ löscht den Inhalt einer versehentlich hochgeladenen Datei, z. B. eines Befunds.
- In der Fallakte steht zu jeder Quittierung, über welches Schreiben sie erfolgte und ob sie mobil erfasst wurde.

### Geändert

- Eine zweite Quittierung desselben Falls für denselben Tag erzeugt keinen weiteren Eintrag mehr: Mit gleichen Angaben gilt sie als Wiederholung, mit abweichenden Angaben wird sie mit einem Hinweis auf „Berichtigen“ abgewiesen.
- Der Status „Bescheinigung ausstehend“ lässt sich nicht von Hand setzen, solange eine Datei hinterlegt ist.

### Behoben

- Briefpapier zwischen 2 und 5 MB wurde vom projekteigenen Proxy abgewiesen, obwohl die Anwendung 5 MB erlaubt. Der Beispielwert für den externen Reverse-Proxy in der Installationsanleitung ist entsprechend angehoben.

### Sicherheit

- Ein QR-Code oder eine Referenz zeigt nur nach Anmeldung und nur Betriebsärzten des zuständigen Dienstes etwas an. Für alle anderen sieht ein gültiger Code aus wie ein unbekannter. Angezeigt werden nur Name, Personalnummer, Termin und die Anlässe des eigenen Dienstes.
- Neues Recht „Vorsorgebescheinigungen hochladen, ansehen und als Fehlablage entfernen“. In den Standardrollen erhält es nur die Personalabteilung; die Vergabe erfordert eine Begründung.
- Die Kamera darf nur die Anwendung selbst nutzen (`Permissions-Policy: camera=(self)`); Mikrofon und Standort bleiben gesperrt.
- Neue Einträge im Audit-Protokoll für Ausgabe, Auflösung und Sperre von QR-Codes, Referenzsuchen und alle Vorgänge an Bescheinigungen.

### Technik

- QR-Erkennung im Browser mit der eingebauten Erkennung des Browsers bzw. der Bibliothek jsQR (Apache-2.0), ohne externen Dienst. Die Seiten der mobilen Quittierung werden erst beim Aufruf geladen.
- Bescheinigungen liegen wie Briefpapier und Schreiben in der Datenbank.
- Migration `20261214_0003_phase3_qr_bescheinigungen`.

## [0.2.0] – 2026-12-14

Phase 2 des Pflichtenhefts: **Termine, Textvorlagen und Schreiben**. **Nicht produktionsbereit.** Mobile Quittierung per QR-Code, Upload von Vorsorgebescheinigungen, freigegebene Jahresplanung sowie Exporte und Löschkonzept folgen in den Phasen 3 bis 5.

### Hinzugefügt

- **Termine:** Termine je Betriebsarztdienst mit Ort, Standort und Kapazität. Ein Termin kann mehrere Anlässe einer Person bündeln. Status je Anlass (geplant, wahrgenommen, nicht wahrgenommen, abgesagt). Hinweise bei Überschneidungen, überschrittener Kapazität und Terminen nach der Fälligkeit. Änderungen und Absagen nur mit Grund, mit Änderungsverlauf. Neue Arbeitsliste „Termin erforderlich“.
- **Textvorlagen** für Angebotsvorsorge, Pflichtvorsorge, freiwillige Angebote, Wunschvorsorge, Erinnerung, Terminänderung und Terminabsage:
  - Variablen und Vorschau mit Beispieldaten.
  - Fassungen mit fachlicher Freigabe. Bei Angebotsvorsorge muss die Freigabe bestätigen, dass die Inhalte nach AMR 5.1 enthalten sind.
  - Eigene Vorlagen je Maßnahme oder Standort.
  - Die mitgelieferten Texte sind Entwürfe und müssen vom Unternehmen angepasst und freigegeben werden.
- **PDF-Briefpapier** (erste Seite und Folgeseite) allgemein, je Organisationseinheit oder Standort, mit Gültigkeit und einstellbarem Layout. Jede Datei wird vor dem Speichern auf Schadsoftware geprüft.
- **Schreiben:**
  - Vorschlagsliste fälliger Fälle, aus der die Personalabteilung auswählt.
  - Ein Entwurf je Person und Art; mehrere Anlässe werden gebündelt.
  - Persönliche PDF-Vorschau und Prüfung vor der Freigabe, etwa auf fehlende E-Mail-Adresse, fehlende Vorlage oder abgesagten Termin.
  - Mit der Freigabe werden PDF, Betreff und Text eingefroren.
- **Versand:**
  - Einzeln oder als Serie per E-Mail mit PDF-Anhang, nur nach ausdrücklicher Freigabe.
  - Papierschreiben werden gesammelt gedruckt und ihre Übergabe dokumentiert.
  - Erst die Übermittlung gilt als Angebotsnachweis beim Fall.
- **Versandklärung und Rückläufer:** Fehlgeschlagene E-Mails landen in einer Arbeitsliste und lassen sich erneut senden oder auf Papier übergeben. Rückläufer nehmen den Angebotsnachweis zurück.
- **Terminänderung und Absage:** Zu bereits übermittelten Schreiben entsteht automatisch eine Änderungsmitteilung bzw. Absage als Entwurf. Noch nicht übermittelte Schreiben gehen zur erneuten Freigabe zurück.
- **Versandprotokoll** unter sys → Anbindungen → E-Mail-Versand mit Status, Versuchen und Fehlermeldung. Schreiben an Beschäftigte erscheinen dort ohne Namen und Betreff.
- **E-Mail zu Benachrichtigungen:** In den Benutzereinstellungen lässt sich je Benachrichtigungsart zusätzlich eine E-Mail einschalten, derzeit für Versandfehler bei Schreiben.
- **Anschrift des Unternehmens** unter sys → Organisation. Sie erscheint als Rücksendeangabe über dem Anschriftfeld.
- Übersicht der Personalabteilung mit „Termin erforderlich“, „Schreiben im Entwurf“ und „Versandklärung“. „Status meines Bereichs“ zeigt den nächsten Termin.

### Geändert

- Links sind im hellen Design etwas dunkler, damit sie auch auf hellgrauen Flächen den nötigen Kontrast haben.

### Sicherheit

- Neue Rechte für Termine, Schreiben, Versand, Textvorlagen und deren Freigabe. In den Standardrollen erhält sie nur die Personalabteilung; jede Aktion wird für den einzelnen Fall geprüft.
- Schreiben enthalten keine Diagnosen oder Befunde. Gründe für Storno, Rückläufer und Terminänderung sind rein organisatorisch.
- PDF-Dateinamen enthalten weder Namen noch Anlass, nur eine nicht sprechende Referenz. Das Abrufen eines freigegebenen Schreibens wird protokolliert.

### Technik

- Virenscanner ClamAV als eigener Dienst. Er darf nur für die Signaturaktualisierung ins Internet; ist er nicht erreichbar, werden Uploads abgelehnt.
- PDF-Erzeugung mit reportlab und pypdf, ohne externe Schriften.
- Briefpapier und freigegebene Schreiben liegen in der Datenbank und sind damit Teil jeder Datenbanksicherung.
- Migration `20261214_0002_phase2_schreiben`.
- Die Seiten „Termine und Schreiben“ werden erst beim Aufruf geladen.

## [0.1.0] – 2026-12-14

Erste Fassung von VAMIREO.hr mit dem Modul **Arbeitsmedizinische Vorsorge und Gesundheitsangebote** (Pflichtenheft v1.1, Phase 1). **Nicht produktionsbereit.** Terminverwaltung, Einladungsschreiben mit Briefpapier, mobile Quittierung per QR-Code, Upload von Vorsorgebescheinigungen, freigegebene Jahresplanung sowie Exporte und Löschkonzept folgen in den Phasen 2 bis 5 (siehe Entwicklungsplan).

### Hinzugefügt

- **Maßnahmenkatalog:** Pflicht-, Angebots- und Wunschvorsorge, Eignungsuntersuchungen und Gesundheitsangebote mit Fristen (erste, zweite und weitere Vorsorge, Vorlauf vor Tätigkeitsbeginn), Rechtsgrundlage und Freigabe. Vor einer Freigabe oder Deaktivierung zeigt die Anwendung, welche Beschäftigten betroffen sind.
- **Tätigkeitsprofile:** Gefährdungen eines Arbeitsplatzes werden als Profil mit Maßnahmen gebündelt und Beschäftigten zugeordnet, mit Beginn und Ende.
- **Betriebsärztliche Dienste:** Dienste mit zugeordneten Konten der Ärztinnen und Ärzte, jeweils mit Gültigkeit.
- **Beschäftigte:** Anlage, Änderung und Ausscheiden; Import aus einer CSV-Datei mit Vorschau, Spaltenzuordnung, Dublettenprüfung und Fehlerliste.
- **Vorsorgefälle:** Aus den Profilen entsteht je Person und Maßnahme genau ein Fall, auch wenn die Maßnahme in mehreren Profilen steckt. Widersprüchliche Vorgaben werden als Konflikt angezeigt; bis zur Klärung gilt die strengere Vorgabe. Individuelle Fälle (z. B. Wunschvorsorge) lassen sich ohne Profil anlegen.
- **Fristberechnung nach AMR 2.1:** Jede Fälligkeit wird mit Quelle und Rechenweg angezeigt. Fehlen Angaben, entsteht ein Klärfall statt einer angenommenen Frist. Eine kürzere ärztliche Folgefrist hat Vorrang, eine längere verlängert nicht.
- **Angebote und Veranlassungen** einzeln oder gesammelt dokumentieren; Rückmeldung (angenommen, abgelehnt ohne Angabe von Gründen), Storno.
- **Quittierung der Durchführung** durch die Personalabteilung (mit Nachweisgrundlage) oder durch den Betriebsarzt (nur Fälle des eigenen Dienstes, Seite „Betriebsarzt“). Doppelte Quittierung wird verhindert; Berichtigungen sind ein neuer Eintrag, der alte bleibt sichtbar. Die Vorsorgebescheinigung wird getrennt verfolgt.
- **Übersicht der Personalabteilung** mit Fälligkeiten in 30, 60 und 90 Tagen, Überfälligen, Klärfällen und Arbeitslisten.
- **Status meines Bereichs** für Bereichsleitungen: nur Handlungsbedarf, keine Ablehnungen oder ärztlichen Angaben.
- **Jahresvorschau** je Monat und Bereich, ohne Personenbezug.
- **Erinnerungen** 90, 60 und 30 Tage vor Fälligkeit und bei Überfälligkeit als Benachrichtigung in der Anwendung; montags zusätzlich eine Wochenübersicht per E-Mail an die Personalabteilung (unter sys → Einstellungen abschaltbar).
- **Rollen** Personalabteilung, Betriebsarzt, Bereichsleitung, Interner Arbeitsschutz und Datenschutz mit Geltungsbereich (gesamt oder Organisationseinheit).
- **Grundausstattung** nach den Technischen Anforderungen VAMIREO (Fassung 1.3): Kopfzeile, Navigation in der Farbe Pflaume, Bereich sys, Anmeldung mit AD (LDAP) und Windows-Anmeldung, lokale Konten mit Zwei-Faktor-Anmeldung, E-Mail-Versand, Benachrichtigungen, Software-Info, Changelog, durchsuchbare Handbücher, Installation als App.

### Sicherheit

- Administratorinnen und Administratoren erhalten keine fachlichen Rechte; Rollen mit Systemrechten können keine Quittierungsrechte enthalten.
- Die Vorsorgekartei speichert keine Diagnosen, Befunde, Ablehnungsgründe oder medizinischen Freitexte; solche Felder werden vom Server abgewiesen.
- Jede fachliche Aktion wird auf dem Server für das einzelne Objekt geprüft; außerhalb des eigenen Geltungsbereichs antwortet die Anwendung so, als gäbe es den Datensatz nicht.

### Technik

- Grundausstattung übernommen aus VAMIREO.recruiting 0.5.5 (TA-Z01); Recruiting-Fachteile entfernt.
- Kein ClamAV-Dienst, solange keine Dateien gespeichert werden (Abweichung zu TA-X02, OE-07).
- Gemeinsame Anmeldung über OpenID Connect (TA-SSO01 bis TA-SSO18) ist nicht umgesetzt (Abweichung, siehe Architektur §9).
- Umgebungsvariablen mit Präfix `HR_`, Kommandozeile `hr-cli`, Compose-Projekt `vamireo-hr`.
- Migration `20261214_0001_phase1_basis`.

### Dokumentation

- Pflichtenheft, Architektur, Datenmodell, Rollen und Rechte, Datenschutz, Installation, Administration, Benutzerhandbuch, Entwicklungsplan, offene Entscheidungen, Testplan, Testreport und Anforderungsmatrix für VAMIREO.hr neu erstellt.
