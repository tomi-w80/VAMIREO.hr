# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.
Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [Semantic Versioning](https://semver.org/lang/de/). Vor 1.0.0 entspricht die Minor-Version der abgeschlossenen Entwicklungsphase (`0.<Phase>.<Korrektur>`).

## [Unveröffentlicht]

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
