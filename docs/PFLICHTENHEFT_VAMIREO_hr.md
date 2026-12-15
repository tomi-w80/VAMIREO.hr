# Pflichtenheft – VAMIREO.hr
## Modul Arbeitsmedizinische Vorsorge und Gesundheitsangebote

**Auftraggeber:** Lebenshilfe Harzkreis-Quedlinburg gGmbH  
**Version:** 1.1 – Erweiterter Entwurf zur fachlichen Freigabe  
**Stand:** 14.12.2026  
**Umsetzung:** Claude Code  
**Bereitstellung:** Eigenständige Docker-Instanz der VAMIREO-Produktfamilie

## 1. Zielsetzung und Abgrenzung

VAMIREO.hr ist als eigenständige, modular erweiterbare Personalverwaltungsanwendung zu entwickeln. Das erste Modul verwaltet arbeitsmedizinische Vorsorgeanlässe, Impfangebote und weitere betriebliche Gesundheitsangebote. Die Personalabteilung soll jederzeit erkennen können, welche Maßnahmen für welche Beschäftigten erforderlich, anzubieten, fällig oder überfällig sind, und personalisierte Einladungen erstellen, versenden und nachweisen können.

Die Anwendung ist eine organisatorische Arbeitgeber-Vorsorgekartei, keine elektronische Patientenakte. Sie stellt keine Diagnosen und trifft keine arbeitsmedizinischen Entscheidungen. Die fachliche Festlegung der Vorsorgeanlässe und Fristen erfolgt anhand der Gefährdungsbeurteilung unter Einbeziehung der zuständigen Fachpersonen. Eignungsuntersuchungen und gesetzliche Immunitätsnachweise außerhalb der ArbMedVV sind nicht Bestandteil des ersten Moduls und dürfen nicht mit Vorsorge verwechselt werden.

Die Anwendung orientiert sich optisch an der bestehenden VAMIREO-Familie. Technische Architektur, LDAP/AD, SMTP, Datenbank, Deployment, Backups, Sicherheitskonfiguration und Schnittstellen werden in einem gesonderten technischen Markdown-Dokument spezifiziert. Dieses Dokument definiert ausschließlich fachliche Anforderungen und die fachlich notwendige eigenständige Bereitstellung.

## 2. Begriffe und Maßnahmentypen

| Typ | Verpflichtung des Arbeitgebers | Teilnahme |
|---|---|---|
| Pflichtvorsorge | Vor Tätigkeitsaufnahme und fristgerecht veranlassen | Teilnahme erforderlich; körperliche/klinische Untersuchungen nicht gegen den Willen des Beschäftigten |
| Angebotsvorsorge (Pflichtangebot) | Persönlich und regelmäßig anbieten, auch nach Ablehnung | Freiwillig, ohne Nachteile bei Annahme oder Ablehnung |
| Freiwilliges betriebliches Gesundheitsangebot | Nach betrieblicher Festlegung | Freiwillig |
| Wunschvorsorge | Bei gesetzlichen Voraussetzungen auf Wunsch ermöglichen | Freiwillig, auf Initiative der beschäftigten Person |

Nachgehende Vorsorge muss als besondere Form der Angebotsvorsorge separat gekennzeichnet und bei Ende der Exposition bzw. Beschäftigung gesondert behandelt werden können. Impfangebote sind als Maßnahme bzw. Bestandteil einer Vorsorge abbildbar; eine Pflichtvorsorge macht eine Impfung nicht automatisch verpflichtend. Impfstatus, Immunitätsbefunde und Impfdokumentationen werden in diesem Modul nicht erfasst.

## 3. Stammdaten und fachliche Beziehungen

### 3.1 Beschäftigte (MUSS)

- Eindeutige Personalnummer bzw. externe ID, Vorname, Nachname, optionale Anrede, dienstliche E-Mail, optional erforderliche Postanschrift.
- Organisationseinheit, Standort, Beschäftigungsbeginn und -ende, Status (geplant, aktiv, ausgeschieden); bei Bedarf Beginn und Ende der konkreten Tätigkeit/Exposition getrennt vom Arbeitsvertrag.
- Zuordnung zu einem oder mehreren Tätigkeitsprofilen mit Gültigkeit von/bis; eine primäre Zuordnung kann zur Orientierung gekennzeichnet werden.
- Manuelle Anlage, Änderung, CSV-Import mit Vorschau, Spaltenzuordnung, Dublettenprüfung, Fehlerprotokoll und Aktualisierung anhand eindeutiger ID. Kein unbeabsichtigtes Überschreiben der Vorsorgehistorie.
- Mitarbeitende ohne Tätigkeitsprofil, ohne Kontaktmöglichkeit oder mit fehlendem Tätigkeitsbeginn werden als Klärfälle ausgewiesen.

### 3.2 Organisationseinheiten und Tätigkeitsprofile (MUSS)

Organisationseinheiten (z. B. Kita, Verwaltung, Metall, Holz, Pflege, Küche, Hauswirtschaft, Fahrdienst) und Tätigkeitsprofile sind unabhängig voneinander zu verwalten. Ein Profil kann bereichsübergreifend genutzt werden, z. B. Bildschirmtätigkeit oder Feuchtarbeit. Die vom Auftraggeber genannten fachlichen Rollen werden als Tätigkeitsprofile umgesetzt; sie verleihen keine Benutzerrechte.

- Profile: Name, Beschreibung, aktive Gültigkeit, optional Referenz/Version der Gefährdungsbeurteilung, fachliche Freigabe.
- Profil–Maßnahme: n:m; eine Maßnahme kann mehreren Profilen zugeordnet werden, ein Profil mehreren Maßnahmen.
- Beschäftigte–Profil: n:m; Mehrfachzuordnung ist verbindlicher Bestandteil der ersten Version.
- Benutzer–Organisationseinheit: Bereichsleitung darf nur explizit zugewiesene Einheiten sehen.
- Beim Wechsel eines Profils bleiben bisherige Nachweise erhalten, soweit die Aufbewahrung zulässig ist. Neue Anforderungen werden anhand des neuen Tätigkeitsbeginns ermittelt. Wegfallende Anforderungen sind zu beenden, nicht blind zu löschen; nachgehende Vorsorge ist gesondert zu prüfen.

### 3.3 Maßnahmenkatalog (MUSS)

Je Maßnahme sind zu pflegen: eindeutiger Code, Titel, Kurzbeschreibung, Anlass/Gefährdung, Typ, optional Rechtsgrundlage und Bezug zur Gefährdungsbeurteilung, erste und zweite Frist, Wiederholungsintervall, Vorlaufzeit für Erinnerungen, zuständiger arbeitsmedizinischer Dienst, Vorlage, Gültigkeitszeitraum, Freigabestatus. Optional eine Kennzeichnung als Impfangebot oder sonstiges Gesundheitsangebot. Die Zuordnung zum Profil kann spezifische, fachlich freigegebene kürzere Fristen und den Typ enthalten.

Maßnahmen sind versionierbar, deaktivierbar und historisch nachvollziehbar. Änderungen wirken nachvollziehbar auf offene Fälle, nicht rückwirkend auf versendete Schreiben oder abgeschlossene Nachweise. Eine Prüfung der betroffenen Beschäftigten vor Aktivierung neuer Regeln ist erforderlich.

Die Katalogeinträge sind keine pauschalen Rechtsvorgaben für Berufsgruppen. Die tatsächliche Gefährdungsbeurteilung entscheidet über die Zuordnung und Einstufung.

### 3.4 Individuelle Vorsorgefälle (MUSS)

Aus aktiven Profilzuordnungen entstehen personenbezogene Anforderungen je eindeutigem Vorsorgeanlass. Mehrfachzuordnungen dürfen keine Doppeleinladungen erzeugen. Unterschiedliche Typen/Fristen für denselben Anlass werden als fachliche Konflikte angezeigt; bei bestätigter Gleichartigkeit gilt die strengere Anforderung und kürzeste maßgebliche Frist. Verschiedene rechtliche Zwecke dürfen nicht zusammengelegt werden. HR kann individuelle Anlässe ergänzen, insbesondere bei Wunschvorsorge, geänderter Gefährdung oder anlassbezogener Vorsorge. Abweichungen sind zu begründen, freizugeben und dürfen keine gesetzlichen Verpflichtungen außer Kraft setzen.

## 4. Benutzerrollen und Berechtigungen (MUSS)

| Funktion | Orga-Administrator | Datenschutz | Personalabteilung | Bereichsleitung | Betriebsarzt | Interner Arbeitsschutz |
|---|---|---|---|---|---|---|
| Benutzer, Rechte, Organisationsstruktur | Ja | Nein | Nein | Nein | Nein | Nein |
| Tätigkeitsprofile/Maßnahmen/Vorlagen pflegen | Nein | Prüfbezogen lesen | Ja | Vorschläge | Fachliche Vorschläge | Fachliche Vorschläge |
| Beschäftigtendaten und Profilzuordnung pflegen | Nein | Prüfbezogen lesen | Ja | Eigener Bereich, Vorschläge | Nein | Nein |
| Personenbezogene Fristen und Vorsorgekartei | Nein | Anlassbezogen protokolliert lesen | Ja | Nur notwendige Organisationsinformationen | Nur zugewiesene Vorsorgefälle, erforderliche Daten | Nein |
| Einladungen erstellen/freigeben/versenden | Nein | Nein | Ja | Nein | Nein | Nein |
| Angebotsnachweis und Rückmeldung pflegen | Nein | Nein | Ja | Nein | Nein | Nein |
| Tatsächliche Durchführung/Teilnahme quittieren und berichtigen | Nein | Nein | Ja, auf Nachweisgrundlage | Nein | Ja, für zugewiesene Fälle | Nein |
| Ärztliches Folgedatum dokumentieren | Nein | Nein | Ja, aus ärztlichem Nachweis | Nein | Ja, für zugewiesene Fälle | Nein |
| Jahresplanung bearbeiten | Nein | Prüfbezogen lesen | Ja | Vorschläge eigener Bereich | Vorschläge/fachliche Abstimmung | Vorschläge/fachliche Abstimmung |
| Jahresplanung betrieblich freigeben | Nein | Nein | Ja | Nein | Nein | Nein |
| Termine einsehen | Nein | Prüfbezogen | Ja | Eigener Bereich, notwendige Angaben | Eigene Termine und Fälle | Organisatorische, möglichst aggregierte Übersicht |
| Audit und Datenschutzprozesse | Technische Protokolle ohne fachliche Inhalte | Prüfen/Lesen | Fachliche Protokolle und Ausführung | Nein | Eigene Quittierungen | Nein |
| Auswertungen/Exporte | Keine Personaldaten standardmäßig | Zweckgebunden | Ja | Eigener Bereich, datensparsam | Nur eigene erforderliche Nachweise | Aggregierte Planungsdaten |

Mehrere Benutzerrollen sind zulässig; Rechte sind nach dem Minimalprinzip zu erteilen. Eine administrative Rolle erhält nicht automatisch Einsicht in Vorsorgedaten. Die Bereichsleitung sieht grundsätzlich keine Ablehnungsentscheidungen bei freiwilliger Vorsorge, Vorsorgebescheinigungen oder individuelle medizinische Angaben. Bei Pflichtvorsorge kann bei entsprechender Zuständigkeit ein notwendiger Handlungsstatus angezeigt werden, ohne medizinische Bewertung. Datenschutz erhält keine pauschale Vollzugriffs- oder Bearbeitungsberechtigung. Der interne Arbeitsschutzbeauftragte wird als gesonderte, datensparsame Planungsrolle vorgeschlagen; falls er kein Benutzerkonto benötigt, wird seine Abstimmung durch HR dokumentiert. Er erhält niemals Quittierungsrechte. Betriebsärztliche Konten sind personenbezogen, auf zugewiesene Dienste/Fälle begrenzt und bei Ende der Beauftragung zu sperren. Konkrete Sichtbarkeit wird vor Einführung mit Datenschutz und ggf. Interessenvertretung freigegeben.

Die Quittierung und Berichtigung tatsächlich durchgeführter Maßnahmen ist ausschließlich der Personalabteilung und dem zuständigen Betriebsarzt vorbehalten. Diese Einschränkung gilt auch für Sammelbearbeitung, Importe, mobile Anwendung und sämtliche direkten Zugriffe; ein Orga-Administrator darf sie nicht über administrative Funktionen umgehen. HR darf nur anhand eines geeigneten Durchführungsnachweises quittieren; die ärztliche Bestätigung wird als solche getrennt ausgewiesen. Eine Einladung, Terminbuchung oder Rückmeldung ist keine Durchführungsquittierung.

## 5. Fristenmanagement (MUSS)

### 5.1 Fristregeln

- Erste Pflicht-/Angebotsvorsorge innerhalb des Dreimonatsfensters vor Tätigkeitsaufnahme veranlassen/anbieten; Pflichtvorsorge muss vor Tätigkeitsaufnahme stattgefunden haben.
- Zweite Vorsorge nach AMR 2.1 abhängig vom Anlass: im Regelfall spätestens zwölf Monate nach Tätigkeitsaufnahme, für bestimmte sensibilisierende/toxische Expositionen bzw. Feuchtarbeit sechs Monate, bestimmte Auslandsaufenthalte 24 Monate.
- Weitere Vorsorge im Regelfall spätestens 36 Monate nach der vorherigen Vorsorge bzw. dem vorherigen Angebot, wenn ausgeschlagen; kürzere fachlich vorgegebene Fristen, ärztlich angegebene Folgefristen und Sonderregeln berücksichtigen. Bei mehreren Anlässen die besondere AMR-Regel zur kürzesten Frist beachten und gemeinsame Termine anstreben.
- Individuelle ärztliche Folgedaten sind ohne medizinische Begründung zu erfassen; eine spätere individuelle Angabe darf eine verbindliche Maximalfrist nicht automatisch verlängern. Bei unklaren oder widersprüchlichen Daten Klärfall erzeugen.
- Ablehnung oder fehlende Antwort beendet niemals die Pflicht zum erneuten Angebot. Das erneute Angebot wird fristgerecht auf Grundlage der maßgeblichen Angebots- bzw. Tätigkeitsdaten eingeplant; keine Antwort ist keine dokumentierte Ablehnung.
- Getrennte Daten für gesetzlich/betrieblich maßgebliche Fälligkeit, nächstes Angebot, geplanten Termin, letzte tatsächliche Angebotsunterbreitung, letzte nachgewiesene Teilnahme und ärztliches Folgedatum. Eine versendete Einladung zu Pflichtvorsorge ist keine Teilnahme.
- Terminverschiebung, Urlaub, Krankheit oder fehlende Erreichbarkeit setzen gesetzliche Fristen nicht automatisch aus. Überschreitungen bleiben sichtbar.
- Bei fehlenden Alt-Nachweisen und unklaren Startdaten keine fiktiven Erledigungen oder angenommenen Fristen erzeugen; Klärfall mit Handlungsbedarf.
- Wiedervorlagen und Erinnerungen, z. B. 90/60/30 Tage vor Fälligkeit (konfigurierbar), bei Überschreitung und fehlgeschlagenem Versand. Fristberechnung bei relevanter Datenänderung und regelmäßig automatisch aktualisieren.
- Fristberechnung muss mit Quelle und Berechnungsweg angezeigt werden. Das System unterstützt die fachliche Prüfung, ersetzt sie nicht.

### 5.2 Beispiel Bildschirmtätigkeit

Beispiel: Tätigkeitsbeginn 01.02.2027, erstes Angebot am 15.01.2027, zweite Angebotsrunde spätestens 01.02.2028. Wird das zweite Angebot am 01.02.2028 ausgeschlagen, ist bei unveränderten Voraussetzungen und ohne kürzere Frist die nächste Angebotsrunde spätestens am 01.02.2031 fällig. Ein ärztlich oder aufgrund der Gefährdungsbeurteilung früher erforderlicher Termin hat Vorrang. Bei anderer Vorgeschichte ist neu zu berechnen.

## 6. Dashboard der Personalabteilung (MUSS)

- Kennzahlen und filterbare Arbeitslisten für fällige Erstvorsorgen, demnächst fällige Angebote/Pflichtvorsorgen, überfällige Fälle, offene Rückmeldungen, geplante Termine, fehlende Teilnahmebescheinigungen, fehlgeschlagene Zustellungen und Stammdaten-/Regelkonflikte.
- Standardzeiträume 30/60/90 Tage; Filter nach Einheit, Standort, Beschäftigtem, Typ, Anlass, Frist, Status und Dienstleister.
- Suche, Sortierung, Mehrfachauswahl und Sammelbearbeitung; pro Person einzeln adressierte Angebote erstellen.
- Fälligkeitsampel mit beschriftetem Status: grün = aktuell kein Fristbedarf, gelb = demnächst fällig, rot = überfällig, grau = ungeklärt; separat unterscheiden, ob ein Angebot dokumentiert oder eine Pflichtteilnahme nachgewiesen ist.
- Jahresvorschau sowie Anzahl anstehender Maßnahmen je Monat und Bereich, ohne unnötige personenbezogene Details; direkter Einstieg in die bearbeitbare Jahresplanung.
- Arbeitslisten für neu eingegangene ärztliche Quittierungen, ausstehende Bescheinigungen und notwendige Korrekturen.

## 7. Terminverwaltung und Einladungsworkflow (MUSS)

Arbeitsmedizinische Dienste werden mit Name, Kontakt, Praxisanschrift und optional verschiedenen Untersuchungsorten verwaltet. Termine enthalten Datum, Uhrzeit, Ort, Dienst, optional Kapazität und zugewiesene Beschäftigte/Anlässe. Eine Angebotsunterbreitung muss auch ohne bereits festgelegten Termin möglich sein, einschließlich Anleitung zur Terminvereinbarung. Mehrere Vorsorgeanlässe sollen in einem Termin gebündelt werden können; individuelle Fälligkeiten und Nachweise bleiben erhalten. Terminüberschneidungen und Kapazitätskonflikte werden angezeigt.

Ablauf: automatische Vorschlagsliste → HR-Auswahl → Termin/Ort oder Terminvereinbarungsweg → Vorlagenauswahl → personalisierte Vorschau → HR-Freigabe → einzelner E-Mail-Versand oder dokumentierte Papierübergabe → Zustell-/Angebotsnachweis → Rückmeldung/Termin → tatsächliche Teilnahme und Vorsorgebescheinigung → Folgefrist.

Angebots-, Termin- und Nachweisstatus werden getrennt geführt:

- Angebot: erforderlich, Entwurf, freigegeben, versandt, anders nachweislich übermittelt, Versandfehler; Rückmeldung separat: offen, angenommen, abgelehnt.
- Termin: nicht geplant, geplant, verschoben, abgesagt, nicht wahrgenommen, wahrgenommen.
- Durchführung: offen, durch Betriebsarzt quittiert oder durch HR auf Nachweisgrundlage quittiert; nachvollziehbare Berichtigung. Nachweis der Vorsorgebescheinigung separat: ausstehend, vorhanden, geprüft; Datum, Anlass und ärztliche Folgefrist. Nur berechtigte Quittierungen ändern den Durchführungsstatus.
- Pflichtvorsorge darf weder durch Einladungsversand noch durch Ablehnung als erledigt gelten. Bei ausstehender Teilnahme wird HR auf erforderlichen Handlungsbedarf hingewiesen.
- Absagen, Änderungsmitteilungen und Erinnerungen werden versioniert und dokumentiert. Erinnerungen auf ein abgelehntes aktuelles freiwilliges Angebot sollen unterbleiben; das neue periodische Angebot bleibt bestehen.

### 7.1 Anpassbare Jahresplanung (MUSS)

- Rollierende Jahresvorschau aus tatsächlichen Fälligkeiten, zusätzlich frei wählbare Kalenderjahre und Monats-/Quartalsansichten. Fälligkeit, Plantermin und tatsächliche Durchführung getrennt anzeigen.
- HR kann Vorschläge übernehmen, verschieben, zusammenfassen, aufteilen oder manuell ergänzen; Planung nach Standort, Fachbereich, Maßnahme, Betriebsarzt und Kapazität. Serien von Praxistagen, Zeitfenster und Ersatztermine abbilden.
- Gemeinsame Abstimmung der Jahresplanung mit Betriebsarzt und internem Arbeitsschutzbeauftragten. Beide können im Rahmen ihrer Berechtigungen Vorschläge und organisatorische Rückmeldungen abgeben; alternativ dokumentiert HR die externe Abstimmung. Keine medizinischen Freitextdaten.
- Planstatus Entwurf, in Abstimmung, abgestimmt, freigegeben und geändert. Abstimmungsdatum, Beteiligte, Versionsstand und organisatorische Änderungen protokollieren. Betriebliche Freigabe durch HR erst nach dokumentierter Abstimmung mit beiden Beteiligten; dringende Einzelmaßnahmen dürfen dadurch nicht verzögert werden.
- Freigegebener Plan bleibt jederzeit anpassbar, mit Änderungshistorie und erneuter Abstimmung bei wesentlichen Änderungen. Bei bereits versandten Einladungen kontrollierte Änderungsmitteilung; keine stillschweigende Umbuchung.
- Gesetzliche/ärztliche Fälligkeiten bleiben unabhängig von Planänderungen bestehen. Konflikte und überfällige Fälle werden deutlich angezeigt; frühere Termine und unterjährige Neueinstellungen oder Profilwechsel jederzeit einplanbar. Kein Zwang, auf den nächsten Jahresplan zu warten.
- Jahresplan als PDF/CSV/XLSX exportierbar, für Arbeitsschutz grundsätzlich aggregiert. Kapazitäten, Anzahl Beschäftigte und Maßnahmen separat zählen; personenbezogene Terminlisten nur für dazu berechtigte Rollen.

### 7.2 Mobile Quittierung durch Betriebsarzt (MUSS)

Ziel ist eine schnelle, datensparsame Bestätigung in der Praxis per Smartphone oder Tablet. Eine mobil optimierte, installierbare Web-App (PWA) mit Kamera-QR-Reader wird als bevorzugte fachliche Umsetzung vorgeschlagen; native App und technische Details sind separat festzulegen. Die Desktop-Quittierung bleibt verfügbar.

1. Beim Erzeugen des Einladungsschreibens wird ein individueller QR-Code für die Einladung generiert. Bei mehreren Anlässen führt er zu einer gezielten Auswahl der zugehörigen Fälle.
2. Der Betriebsarzt meldet sich mit seinem persönlichen berechtigten Konto an und scannt den QR-Code in der mobilen Anwendung. Alternativ kann die Einladung über eine Referenz oder die eigene Terminliste gesucht werden.
3. Nach Berechtigungsprüfung erscheinen nur erforderliche Angaben: Name, erforderliches Identitätsmerkmal (z. B. Personalnummer), Termin, zugeordnete Anlässe und Status. Identität mit der anwesenden Person abgleichen.
4. Der Arzt wählt die tatsächlich durchgeführten Vorsorgeanlässe einzeln aus, bestätigt das tatsächliche Datum (heute vorbelegt, korrigierbar) und erfasst je Anlass das ärztlich angegebene Folgedatum bzw. eine fachlich zulässige Angabe ohne Folgedatum. Nicht durchgeführte Anlässe bleiben offen. Keine Diagnosen, Befunde, Impfstatus oder medizinischen Freitexte.
5. Eine ausdrückliche Bestätigung speichert die Quittierung mit Zeitpunkt, Benutzer, Herkunft und Bezug zur Einladung. Der bloße Scan löst keine Erledigung aus. Doppelte Scans und Wiederholungen dürfen keine doppelte Quittierung erzeugen.
6. HR erhält die aktualisierte Arbeitsliste und kann den Nachweis prüfen sowie die Vorsorgekartei und Folgefristen aktualisieren. HR kann alternativ eine externe Bescheinigung erfassen und darauf gestützt quittieren. Korrekturen erfolgen nachvollziehbar mit organisatorischem Grund und alter/neuer Angabe; keine unprotokollierte Löschung oder Überschreibung.

Der QR-Code enthält ausschließlich eine nicht sprechende, widerrufbare Referenz, keine personenbezogenen Daten, Vorsorgeanlässe oder Zugangsberechtigung. Ein Scan ohne Anmeldung oder durch eine fremde Praxis darf keine personenbezogenen Inhalte offenlegen. Gültigkeit und Zuordnung werden geprüft; ersetzte/annullierte Einladungen können gesperrt werden. Gültigkeitsdauer muss administrierbar sein; bei abgelaufenen Codes bleibt die autorisierte Suche möglich. Keine Kameraaufnahmen dauerhaft speichern. Bei Verbindungsfehler keine Erfolgsmeldung oder scheinbare Quittierung; kontrollierter erneuter Versuch.

Die digitale Quittierung ersetzt nicht automatisch die nach § 6 Abs. 3 Nr. 3 ArbMedVV erforderliche ärztliche Vorsorgebescheinigung für Beschäftigte und Arbeitgeber. Die App muss die Erfassung bzw. den Upload der arbeitgeberseitigen Bescheinigung und ihren getrennten Nachweisstatus unterstützen. Eine rechtlich und fachlich freigegebene digitale Bescheinigungserstellung kann gesondert vorgesehen werden; bis dahin bleibt der bestehende Bescheinigungsprozess erhalten. Bei sonstigen Gesundheitsangeboten darf nur ein erforderlicher, datenschutzrechtlich freigegebener organisatorischer Teilnahme-/Durchführungsnachweis erfasst werden, insbesondere kein Impfstatus.

## 8. Dokumentvorlagen, Briefpapier und Versand (MUSS)

### 8.1 PDF-Briefpapier

Upload eines oder mehrerer PDF-Briefpapiere (DIN A4) mit Name, Gültigkeit und Zuordnung zu Organisationseinheit bzw. Standort. Einstellbare Adress- und Textbereiche, Ränder, erste/Folgeseiten, Vorschau, Seitenumbrüche und mehrseitige Schreiben. Briefpapier dient als Hintergrund und wird in das finale PDF eingebunden. Alte Schreiben behalten ihre ursprüngliche Version. QR-Code und Referenz müssen in Vorschau und Druck ausreichend lesbar sein; Testvorschauen dürfen keine produktive Quittierung auslösen.

### 8.2 Textvorlagen

Frei editierbare, formatierbare Vorlagen für Angebotsvorsorge, Pflichtvorsorge, freiwillige Angebote, Wunschvorsorge, Erinnerungen, Terminänderungen und Absagen. Getrennte Vorlagen für PDF-Inhalt, E-Mail-Betreff und E-Mail-Text. Standardvorlagen je Typ und optionale Überschreibungen je Maßnahme/Standort. Vorlagenfreigabe und Versionierung. Variablen werden in einem Auswahlmenü erklärt und eingefügt.

Beispielvariablen (fachliche Namen; technische Syntax separat festlegbar):

| Variable | Bedeutung |
|---|---|
| `{{anrede}}` | Personalisierte Anrede |
| `{{mitarbeiter.vorname}}`, `{{mitarbeiter.nachname}}` | Beschäftigter |
| `{{mitarbeiter.personalnummer}}` | Interne ID, nur bei Bedarf ausgeben |
| `{{mitarbeiter.anschrift}}` | Postanschrift, falls nötig |
| `{{bereich.name}}`, `{{standort.name}}` | Organisatorische Zuordnung |
| `{{massnahme.name}}`, `{{massnahme.typ}}` | Anlass und Kategorie |
| `{{massnahme.gefaehrdung}}`, `{{massnahme.rechtsgrundlage}}` | Fachliche Begründung |
| `{{massnahmen.liste}}` | Mehrere Anlässe im selben Schreiben |
| `{{termin.datum}}`, `{{termin.uhrzeit}}`, `{{termin.ort}}` | Terminangaben |
| `{{termin.vereinbarungsweg}}` | Anleitung ohne festen Termin |
| `{{betriebsarzt.name}}`, `{{betriebsarzt.kontakt}}` | Arbeitsmedizinischer Dienst |
| `{{rueckmeldung.bis}}`, `{{rueckmeldung.kontakt}}` | Organisatorische Rückmeldung |
| `{{absender.name}}`, `{{absender.kontakt}}`, `{{datum.heute}}` | Absender und Dokumentdatum |
| `{{einladung.qr_code}}` | QR-Code als Grafik mit konfigurierbarer Position/Größe |
| `{{einladung.referenz}}` | Nicht sprechende Referenz für autorisierte manuelle Suche |

Bedingte Textabschnitte für Termine mit/ohne Uhrzeit oder festem Termin und Listen für gebündelte Anlässe. Pflichtvariablen prüfen, unbekannte/fehlende Variablen vor Versand melden und blockieren; optionale Abschnitte sauber ausblenden. Bei gesetzlicher Angebotsvorsorge müssen die AMR-5.1-Inhalte in der freigegebenen Vorlage enthalten sein: gesetzlicher Angebotsgrund, Gefährdung, Nachteilsfreiheit, Kostenfreiheit, reguläre Arbeitszeit, Vorsorgebescheinigung und Terminvereinbarungsweg. Die fachliche Freigabe ist nicht durch bloße Textprüfung ersetzbar.

### 8.3 Versand und Nachweis

Personalisierte PDF-Erzeugung, Einzel- und Serienversand mit separater E-Mail je Beschäftigtem, Vorschau/Test an autorisierte Adresse, Druck/Download für Beschäftigte ohne E-Mail. Keine Offenlegung über CC-Verteiler. Betreff und Dateiname datensparsam gestalten. Sicheren Übermittlungsweg entsprechend Datenschutzfreigabe wählen. Pro Schreiben: Empfänger, Kanal, Zeitpunkt, verwendete Vorlage/Version, PDF, Bearbeiter, Versandstatus und ggf. dokumentierter Übergabenachweis. SMTP-Annahme ist keine Garantie für Zustellung/Lesen; Rückläufer und Fehler als offene Klärfälle kennzeichnen, erneuter Versand kontrolliert ohne unbeabsichtigte Duplikate. Kein unbeaufsichtigter Versand in Version 1; automatische Vorschläge, menschliche Freigabe.

### 8.4 Beispielvorlage Angebotsvorsorge

> {{anrede}},
>
> auf Grundlage Ihrer Tätigkeit und der zugehörigen Gefährdungsbeurteilung bieten wir Ihnen die arbeitsmedizinische Vorsorge „{{massnahme.name}}“ an. Dieses Angebot erfolgt aufgrund unserer gesetzlichen Verpflichtung nach § 5 ArbMedVV. Anlass ist {{massnahme.gefaehrdung}}.
>
> Ihre Teilnahme ist freiwillig. Aus Ihrer Entscheidung entstehen Ihnen keine Nachteile. Für Sie fallen keine Kosten an; die Vorsorge soll in der Regel während Ihrer Arbeitszeit stattfinden. Die ärztliche Schweigepflicht bleibt gewahrt. Sie und der Arbeitgeber erhalten eine Vorsorgebescheinigung ohne medizinische Befunde.
>
> Termin: {{termin.datum}}, {{termin.uhrzeit}}, {{termin.ort}}. Für die Terminvereinbarung bzw. Rückfragen: {{termin.vereinbarungsweg}} / {{betriebsarzt.kontakt}}.
>
> Freundliche Grüße, {{absender.name}}

Die Vorlage ist ein Entwurf, muss vor Aktivierung betrieblich angepasst und geprüft werden. Ohne festen Termin wird der Terminabschnitt durch die Vereinbarungsanleitung ersetzt.

## 9. Vorsorgekartei, Historie und Datenschutz (MUSS)

- Digitale Vorsorgekartei nach § 3 Abs. 4 ArbMedVV: ob, wann und aus welchem Anlass eine Vorsorge stattgefunden hat; ergänzend organisatorisch erforderliche Daten und Folgedatum aus der Vorsorgebescheinigung.
- Quittierungshistorie mit tatsächlichem Datum, Anlass, berechtigtem Benutzer, Erfassungszeitpunkt, Herkunft (Betriebsarzt mobil/Desktop oder HR), Nachweisstatus und protokollierten Berichtigungen; kein medizinischer Befund.
- Angebotshistorie getrennt von tatsächlichen Teilnahmen, einschließlich Ablehnung ohne Begründung, Versand und Wiederholungsfristen. Keine Erfassung von Ablehnungsgründen.
- Optionaler, zugriffsbeschränkter Upload ausschließlich arbeitgeberseitig bestimmter Vorsorgebescheinigungen; kein allgemeiner medizinischer Dokumentenupload. Versehentlich eingegangene Befunde sind nach festgelegtem Verfahren zu separieren und zu löschen.
- Keine Diagnosen, Laborwerte, Krankheitsdaten, Medikation, Impfpasskopien, Impfstatus oder ärztlichen Befundberichte. Keine Eignungsbewertungen. Keine medizinischen Freitextfelder.
- Protokollierung fachlich relevanter Änderungen, Freigaben, Exporte, Zugriffe auf schutzbedürftige Daten und Löschvorgänge; zweckgebundene Einsicht. Protokolle dürfen kein paralleles dauerhaftes Personaldatenarchiv bilden.
- Beim Ausscheiden personenbezogenen Auszug der Vorsorgekartei für den Beschäftigten bereitstellen; Export für zuständige Behörde bei entsprechender Anordnung. Angaben der Vorsorgekartei nach Beschäftigungsende löschen, sofern keine abweichenden Rechtsvorschriften oder anerkannten Regeln entgegenstehen. Nachgehende Vorsorge und spezielle Aufbewahrungspflichten vor Löschung separat prüfen.
- Separates, freizugebendes Lösch-/Aufbewahrungskonzept für Angebotsschreiben, Versandnachweise, Rückmeldungen, Auditdaten, Exporte und Backups; keine pauschale unbegrenzte Archivierung. Berichtigungs-, Auskunfts- und Löschprozesse unterstützen.
- Zweckbindung, Datensparsamkeit und rollenbasierter Zugriff. Rechtsgrundlagen (insbesondere DSGVO Art. 5, 6, 9 sowie ggf. § 26 BDSG), Schutzmaßnahmen, Verzeichnis der Verarbeitungstätigkeiten, Informationspflichten und Erforderlichkeit einer Datenschutz-Folgenabschätzung vor Produktivbetrieb durch Verantwortlichen/Datenschutz prüfen. Keine pauschale Berufung auf eine Beschäftigteneinwilligung.

## 10. Berichte und Exporte (MUSS)

CSV/XLSX für autorisierte HR-Auswertungen, PDF für personenbezogene Vorsorgekartei und behördliche Anforderung. Auswertungen: offene und überfällige Pflichtvorsorge, fristgerechte Angebotsunterbreitung, noch offene Angebotsfälle, Terminplanung und Jahresvorschau. Auswertungen über Annahme/Ablehnung ausschließlich zweckgebunden und nicht zur Leistungs-/Verhaltenskontrolle; Bereichsberichte grundsätzlich aggregiert bzw. auf organisatorisch erforderliche Informationen beschränkt. Keine Rankings oder Nachteile aufgrund freiwilliger Teilnahme.

## 11. Abnahmekriterien

| ID | Testfall | Erwartetes Ergebnis |
|---|---|---|
| A01 | Maßnahme wird zwei Profilen zugeordnet; Beschäftigter hat beide Profile | Nur ein Fall je identischem Anlass; strengere bestätigte Frist berücksichtigt |
| A02 | Neueinstellung mit Bildschirmtätigkeit | Erstangebot vor Beginn und zweite Frist ab Tätigkeitsbeginn korrekt |
| A03 | Zweites Angebot abgelehnt | Folgeangebot wird trotz Ablehnung erzeugt; kein medizinischer Grund gespeichert |
| A04 | Pflichtvorsorge-Einladung versandt | Teilnahme bleibt offen; Fälligkeit wird nicht durch Versand als erfüllt markiert |
| A05 | Arzt gibt kürzere Folgefrist vor | Frühere maßgebliche Fälligkeit wird berechnet |
| A06 | Profilwechsel mit neuen Gefährdungen | Neue Fälle; bisherige Nachweise erhalten, nicht mehr erforderliche Fälle beendet |
| A07 | Serienversand an fünf Beschäftigte | Fünf separat adressierte, personalisierte PDFs; Versandnachweis pro Person |
| A08 | Fehlende Pflichtvariable oder ungeklärte Adresse | Versand blockiert und Fehler angezeigt; alternative Übergabe möglich |
| A09 | Mailversand schlägt fehl / Rückläufer | Klärfall bleibt offen; kontrollierter erneuter Versand |
| A10 | Bereichsleitung öffnet fremden Bereich oder Ablehnungsdetails | Zugriff verweigert; auch über Exporte und direkte Aufrufe |
| A11 | Briefpapier/Vorlage nach Versand geändert | Historisches PDF unverändert abrufbar, solange zulässig |
| A12 | Beschäftigung endet | Auszug bereitgestellt; Löschprozess mit Prüfung von Ausnahmen/nachgehender Vorsorge |
| A13 | Zwei Anlässe in einem Termin | Ein Termin, getrennte Anlass-/Nachweisverwaltung |
| A14 | Beschäftigter ohne bekannte Historie | Klärfall statt fiktiver Erledigung |
| A15 | Individuelles Wunschvorsorge-Anliegen | HR kann ohne automatische Profilzuordnung organisatorischen Fall anlegen |
| A16 | Administrator ohne HR-Rolle | Kein Standardzugriff auf personenbezogene Vorsorgekartei |
| A17 | Pflichtvorsorge wird abgesagt oder Termin überschritten | Handlungsbedarf bleibt sichtbar; keine automatische Fristverlängerung |
| A18 | Betriebsarzt scannt gültigen QR-Code und bestätigt einen Anlass | Nur zugewiesener Fall wird quittiert; Datum, Folgedatum, Bearbeiter und Herkunft nachvollziehbar |
| A19 | QR-Code ohne Anmeldung, durch fremde Praxis oder unberechtigte Rolle aufgerufen | Keine Offenlegung personenbezogener Daten und keine Quittierung |
| A20 | QR-Code wird mehrfach gescannt oder Verbindung unterbrochen | Kein Doppelabschluss; keine Bestätigung ohne erfolgreiche Speicherung |
| A21 | Einladung mit drei Anlässen, nur zwei durchgeführt | Zwei einzeln quittiert, dritter offen; getrennte Fristen |
| A22 | Bereichsleitung, Datenschutz, Arbeitsschutz oder Orga-Admin versucht Quittierung über Oberfläche, Import oder direkten Zugriff | Aktion verweigert; keine Statusänderung |
| A23 | HR erfasst externe Bescheinigung oder berichtigt Quittierung | Nachweisgrundlage, Quelle und Änderungsverlauf dokumentiert |
| A24 | Jahresplan wird mit Arzt und Arbeitsschutz abgestimmt und freigegeben | Beteiligte, Stand, Datum, Freigabe und Planhistorie sichtbar |
| A25 | HR verschiebt Termin hinter gesetzliche Fälligkeit | Fälligkeit unverändert, Konflikt sichtbar; rechtzeitige Alternative möglich |
| A26 | Neueinstellung nach Freigabe der Jahresplanung | Unterjährige Aufnahme mit rechtzeitiger Vorsorge möglich |
| A27 | Ärztliche Quittierung ohne Vorsorgebescheinigung | Teilnahmequittierung sichtbar, Bescheinigungsnachweis bleibt separat offen |
| A28 | Arbeitsschutz exportiert Jahresplan | Nur freigegebene organisatorische/aggregierte Daten, keine Ablehnungen oder personenbezogene Vorsorgehistorie |
| A29 | Einladung mit QR-Code ersetzt oder widerrufen | Alter Code nicht mehr quittierbar, autorisierte Suche bzw. neue Einladung möglich |

## 12. Priorisierung und offene Freigabeentscheidungen

**Version 1 (MUSS):** Stammdaten/CSV, Tätigkeitsprofile, Maßnahmenkatalog, Kategorien, Fälligkeitslogik, Dashboard, Dienstleister und Termine, Vorlagen/PDF-Briefpapier, Versand mit Freigabe, Vorsorgekartei, Rollen/Rechte, Audit, Exporte, Löschprozesse und Abnahmetests. Verbindlich übernommen sind alle Erweiterungen aus Punkt 10 der ursprünglichen Konzeptübersicht: Mehrfachprofile, CSV-Import, individuelle Fristen, Wunschvorsorge und nachgehende Vorsorge, gemeinsame Termine, Vorlagen-/Schreiben-Versionierung, Audit, automatische Wiedervorlagen und Jahresübersicht. Zusätzlich verpflichtend: anpassbare abgestimmte Jahresplanung, Betriebsarzt-Rolle und mobile QR-Quittierung mit den beschriebenen Schutzmaßnahmen.

**Später (KANN):** Mitarbeiterportal mit freiwilliger Rückmeldung, Kalenderintegration, HR-Stammdatenschnittstelle, weitere HR-Module. Nicht Bestandteil des Erstauftrags ohne explizite Freigabe.

Vor Implementierung bzw. Produktivfreigabe zu bestätigen: tatsächliche Tätigkeitsprofile/Gefährdungsbeurteilungen, Vorsorgekatalog und anlassbezogene Fristen mit Betriebsarzt/Arbeitsschutz; konkrete HR-/Leitungs-/Datenschutzrechte; Versandweg und Briefpapier; Aufbewahrungs-/Löschfristen; Importquelle und führende Personal-ID. Mehrfachprofile, manuelle Versandfreigabe, Trennung von Organisationseinheit und Tätigkeitsprofil, Wunschvorsorge und nachgehende Vorsorge sind Bestandteil des Auftrags. Vor Produktivfreigabe zusätzlich abzustimmen: Zugang für externe Betriebsärzte, mobile Bereitstellung (PWA/native App), Gültigkeit der QR-Referenzen, Bescheinigungsprozess und tatsächlicher Kontobedarf des Arbeitsschutzbeauftragten. Die vorgeschlagene Planungsrolle und HR-Freigabe konkretisieren den gewünschten Abstimmungsprozess.

## 13. Fachliche Referenzen

- [ArbMedVV – vollständige Verordnung](https://www.gesetze-im-internet.de/arbmedvv/BJNR276810008.html), insbesondere §§ 2–6 und Anhang.
- [§ 6 ArbMedVV – Pflichten des Arztes bzw. der Ärztin](https://www.gesetze-im-internet.de/arbmedvv/__6.html).
- [AMR 2.1 – Fristen](https://www.baua.de/DE/Angebote/Regelwerk/AMR/AMR-2-1).
- [AMR 5.1 – Anforderungen an das Angebot](https://www.baua.de/DE/Angebote/Regelwerk/AMR/AMR-5-1).
- [AMR-Regelwerk der BAuA](https://www.baua.de/DE/Angebote/Regelwerk/AMR/AMR), insbesondere AMR 6.3 und 14.3.

Dieses Pflichtenheft ist ein fachlicher Entwurf und keine abschließende Rechts- oder Datenschutzprüfung. Vor Produktivbetrieb sind die anlassbezogenen Regeln und betrieblichen Prozesse verbindlich freizugeben.
