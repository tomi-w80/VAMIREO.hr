# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden hier dokumentiert.
Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [Semantic Versioning](https://semver.org/lang/de/). Vor 1.0.0 entspricht die Minor-Version der abgeschlossenen Entwicklungsphase (`0.<Phase>.<Korrektur>`).

## [Unveröffentlicht]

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
