# Benutzerhandbuch – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.1.0 (Phase 1) |
| Stand | 14.12.2026 |
| Zielgruppe | Personalabteilung, Bereichsleitungen, Betriebsärztinnen und Betriebsärzte, interner Arbeitsschutz |
| Umfang | Anmeldung und Oberfläche, Vorsorgefälle mit Fristen und Arbeitslisten, Angebote und Veranlassungen, Quittierung durch Personalabteilung und Betriebsarzt, Beschäftigte und CSV-Import, Katalog, Status für Bereichsleitungen, Jahresvorschau |

Administrative Einstellungen beschreibt `ADMINISTRATION.md`. Beide Handbücher sind in der Anwendung unter **sys → Info → Handbuch** abrufbar und werden mit jeder Version fortgeschrieben.

## 1. Anmeldung und Startseite

- Die interne Oberfläche ist unter `https://<Adresse>/app/` erreichbar. Auf der Anmeldeseite wählen Sie **Unternehmenskonto** (Ihr Windows-/Active-Directory-Konto) oder **Lokales Konto** (nur für ausdrücklich eingerichtete Konten, z. B. Notfall-Administration).
- **Windows-Anmeldung (wenn eingerichtet):** Auf dem Terminalserver und auf PCs der Domäne werden Sie ohne Passworteingabe angemeldet – entweder sofort beim Öffnen der Seite oder über die Schaltfläche **„Mit Windows-Anmeldung anmelden“**. Klappt das nicht (z. B. auf einem privaten Gerät), melden Sie sich wie gewohnt mit Benutzername und Passwort an. Nach dem Abmelden bleiben Sie im selben Browserfenster abgemeldet, bis Sie die Schaltfläche wieder nutzen.
- **Administrationskonten** sind immer lokale Konten und melden sich immer mit Zwei-Faktor-Anmeldung an.
- Was Sie sehen, hängt von Ihren Rollen und deren Geltungsbereich ab. Ein neues Konto hat zunächst keine Rechte; die Rollen vergibt die Administration.
- Die **Startseite** (Übersicht) zeigt Ihre Rollen und – für die Personalabteilung – Kennzahlen und Arbeitslisten (Abschnitt 3).
- Nach 30 Minuten ohne Aktivität werden Sie automatisch abgemeldet (Standardwert).

### 1.1 Aufbau der Oberfläche

Die Oberfläche folgt dem Design der übrigen VAMIREO-Anwendungen.

**Kopfzeile**

- links das Logo (führt zur Übersicht), in der Mitte der Name des Unternehmens,
- **Glocke:** Benachrichtigungen; eine rote Zahl zeigt ungelesene Einträge. Ein Klick öffnet die letzten Benachrichtigungen, z. B. die tägliche Erinnerung an anstehende Fristen, mit Link zur passenden Arbeitsliste. Benachrichtigungen enthalten keine Namen.
- **Zahnrad:** Benutzereinstellungen (siehe 1.2),
- **Profilbild und Name:** Benutzermenü mit Benutzereinstellungen, Wechsel zwischen hellem und dunklem Design und Abmelden.

Menüs der Kopfzeile schließen mit der Escape-Taste oder einem Klick daneben.

**Seitennavigation**

- Oben der **Anwendungsumschalter**: „hr“ ist der fachliche Bereich, „sys“ die Verwaltung. In „sys“ sehen alle die Gruppe **Info** mit Software-Info und Handbuch (siehe 1.3); Verwaltungsseiten nur mit dem jeweiligen Recht. Hat die Administration weitere VAMIREO-Anwendungen hinterlegt, erscheinen sie als Links.
- Darunter die Menüpunkte, je nach Recht: **Übersicht**, die Gruppen **Vorsorge** (Vorsorgefälle, Status meines Bereichs, Beschäftigte, Import) und **Katalog** (Maßnahmen, Tätigkeitsprofile, Betriebsarztdienste, Standorte), **Betriebsarzt** und **Jahresvorschau**. Gruppen lassen sich per Klick auf- und zuklappen; die Gruppe der aktuellen Seite ist aufgeklappt. Der aktuelle Eintrag ist farbig hinterlegt und links markiert.
- Auf schmalen Bildschirmen (Smartphone) ist die Navigation eingeklappt und öffnet sich über die Schaltfläche „Navigation“ links in der Kopfzeile.

### 1.2 Benutzereinstellungen

Über das Zahnrad oder das Benutzermenü erreichbar:

- **Profil:** Name, Benutzername, E-Mail-Adresse und Kontotyp. Bei Unternehmenskonten kommen Name und E-Mail-Adresse aus dem Active Directory.
- **Profilbild:** freiwillig, PNG, JPG oder WEBP bis 1 MB. Es erscheint in Ihrer Kopfzeile und ist für andere Mitarbeitende sichtbar,. Ohne Bild werden Ihre Initialen angezeigt. „Bild entfernen“ löscht es vollständig.
- **Darstellung:** helles oder dunkles Design. Die Einstellung gilt für diesen Browser. Kopfzeile und Seitennavigation bleiben immer im VAMIREO-Design.
- **Passwort ändern** (nur lokale Konten) und **Zwei-Faktor-Anmeldung**.

### 1.3 Software-Info und Handbuch

Unter **sys → Info**, für alle angemeldeten Personen:

- **Software-Info:** installierte Version, aktueller Entwicklungsstand und was sich in jeder Version geändert hat (neueste Version aufgeklappt).
- **Handbuch:** dieses Benutzerhandbuch und das Administrationshandbuch, jeweils mit Inhaltsverzeichnis zum Springen. Das Handbuch passt immer zur installierten Version.
  - **Suchen:** Das Feld „Im Handbuch suchen“ durchsucht beide Handbücher gleichzeitig. Mehrere Wörter müssen alle im selben Abschnitt vorkommen; Groß- und Kleinschreibung spielt keine Rolle. Die Trefferliste zeigt Abschnitt, Handbuch und einen Ausschnitt mit hervorgehobenem Suchwort; ein Klick springt zum Abschnitt, auch in das andere Handbuch.
  - **Drucken:** Die Schaltfläche **Drucken** öffnet den Druckdialog des Browsers. Gedruckt wird nur der Text des gewählten Handbuchs, ohne Navigation, Suche und Inhaltsverzeichnis, mit der Versionsnummer oben. Über „Als PDF speichern“ im Druckdialog entsteht eine PDF-Datei.
- **Update-Mitteilung per E-Mail:** Nach jedem Update erhalten Sie einmal eine E-Mail „VAMIREO.hr ‹Version›: Neuerungen“ mit denselben Änderungen wie in der Software-Info – sofern für Ihr Konto eine E-Mail-Adresse hinterlegt ist. Die Administration kann diese Mitteilungen abschalten.

### 1.4 Als App installieren

VAMIREO.hr lässt sich wie eine App auf dem Computer, Smartphone oder Tablet installieren. Sie startet dann in einem eigenen Fenster mit eigenem Symbol. Inhalt, Rechte und Anmeldung sind dieselben wie im Browser.

| Gerät | So geht es |
|---|---|
| Windows (Edge, Chrome) | Benutzermenü (Profilbild oben rechts) → **„Als App installieren“**. Alternativ im Browsermenü „Apps“ → „Diese Website als App installieren“. Die App erscheint im Startmenü. |
| Android (Chrome) | Benutzermenü → **„Als App installieren“** oder Browsermenü (⋮) → „App installieren“. |
| iPhone und iPad (Safari) | Teilen-Symbol → **„Zum Home-Bildschirm“**. Apple bietet dafür keine Schaltfläche in der Anwendung an. |

**Gut zu wissen:**
- Die App braucht eine Verbindung zum Server (im Firmennetz bzw. über VPN). Ohne Verbindung erscheint die Seite „Keine Verbindung“. Beschäftigten- und Vorsorgedaten werden aus Datenschutzgründen nie auf dem Gerät gespeichert.
- Nach einem Update erscheint oben im Inhalt der Hinweis **„Version … ist verfügbar“**. „Jetzt neu laden“ übernimmt die neue Version.
- Deinstallieren wie jede andere App (Windows: Einstellungen → Apps; Smartphone: Symbol lange drücken).

## 2. Grundbegriffe

VAMIREO.hr ist die organisatorische **Vorsorgekartei** des Arbeitgebers. Sie zeigt, welche arbeitsmedizinische Vorsorge für wen erforderlich, anzubieten, fällig oder überfällig ist. Sie ist **keine Patientenakte**: Diagnosen, Befunde, Impfstatus, Ablehnungsgründe und medizinische Freitexte werden nirgends erfasst.

| Begriff | Bedeutung |
|---|---|
| Maßnahme | ein Vorsorgeanlass aus dem Katalog, z. B. Bildschirmarbeit oder Feuchtarbeit, mit Art und Fristen |
| Art | **Pflichtvorsorge** (Teilnahme vor Tätigkeitsbeginn erforderlich), **Angebotsvorsorge** (regelmäßig anbieten, auch nach Ablehnung), **Wunschvorsorge** (auf Wunsch der Person), **freiwilliges Gesundheitsangebot**. Nachgehende Vorsorge ist als besondere Angebotsvorsorge gekennzeichnet. |
| Tätigkeitsprofil | bündelt die Maßnahmen einer Tätigkeit (z. B. „Bildschirmtätigkeit“). Eine Person kann mehrere Profile haben. Profile verleihen keine Benutzerrechte. |
| Vorsorgefall | die Anforderung einer Maßnahme für eine Person. Je Person und Maßnahme gibt es höchstens **einen** offenen Fall – auch wenn mehrere Profile dieselbe Maßnahme enthalten. |
| Angebot / Veranlassung | dokumentierte Unterbreitung (bei Pflichtvorsorge: Veranlassung) mit Datum und Weg |
| Quittierung | Bestätigung der **tatsächlichen Durchführung** – nur durch Personalabteilung (mit Nachweis) oder Betriebsarzt |
| Klärfall | Daten fehlen oder sind widersprüchlich; die Anwendung nimmt dann keine Frist an |

**Ampel** (immer mit Text): **grün** – aktuell kein Fristbedarf · **gelb** – demnächst fällig (innerhalb der größten Erinnerungsstufe der Maßnahme, Standard 90 Tage) · **rot** – überfällig · **grau** – ungeklärt.

**Fristen** (AMR 2.1, Pflichtenheft §5): Erstvorsorge vor Tätigkeitsbeginn (anbieten im Vorlauf, Standard drei Monate davor); zweite Vorsorge spätestens nach der zweiten Frist der Maßnahme (Regelfall 12 Monate) ab Tätigkeitsbeginn; danach spätestens nach dem Wiederholungsintervall (Regelfall 36 Monate) ab der letzten Vorsorge **oder dem letzten Angebot, auch wenn es abgelehnt wurde**. Ein früherer ärztlicher Folgetermin hat Vorrang; ein späterer verlängert die Frist nicht. Bei Pflichtvorsorge zählt nur die quittierte Teilnahme – eine Einladung oder Ablehnung erfüllt sie nie. Jede Fallakte zeigt die Berechnung Schritt für Schritt.

## 3. Übersicht (Personalabteilung)

Die Startseite zeigt unter **„Vorsorge auf einen Blick“** die Ampelverteilung und Kennzahlen mit direktem Sprung in die Arbeitslisten: Überfällig, Demnächst fällig, Erstvorsorge offen, Klärfälle, Offene Rückmeldungen, Bescheinigung ausstehend, Regelkonflikte, Nachgehende Vorsorge sowie Beschäftigte mit Klärungsbedarf. Mit **30 / 60 / 90 Tage** wählen Sie das Zeitfenster für „demnächst fällig“.

## 4. Vorsorgefälle

**Vorsorge → Vorsorgefälle**

- **Arbeitslisten** oben: Alle offenen, Überfällig, Demnächst fällig, Erstvorsorge, Klärfälle, Rückmeldung offen, Bescheinigung ausstehend, Regelkonflikte, Nachgehend, Beendet.
- **Filter:** Suche (Name, Personalnummer), Organisationseinheit, Maßnahme, Art, Ampel.
- **Sammelbearbeitung:** Fälle ankreuzen und **„Angebot bzw. Veranlassung dokumentieren“** wählen. Für jede Person entsteht ein eigener Eintrag. Beendete Fälle werden übersprungen und gemeldet.

### 4.1 Die Fallakte

Ein Klick auf den Namen öffnet den Fall. Das Öffnen wird im Audit-Protokoll festgehalten.

- **Frist:** Fälligkeit, Ampel, Phase (Erst-, Zweit-, weitere Vorsorge), letzte Angebotsunterbreitung, letzte nachgewiesene Teilnahme, ärztliches Folgedatum und Wunschtermin – jeweils getrennt.
- **Nachvollziehbare Berechnung:** die Rechenschritte mit Quelle (Maßnahme, Profil, Angebot, Quittierung).
- **Hinweise oben:**
  - *Regelkonflikt:* Mehrere Profile geben für dieselbe Maßnahme unterschiedliche Art oder Fristen vor. Bis zur Bestätigung gilt die strengste Regel; **„Strengste Regel bestätigen“** übernimmt sie. Sind die Anlässe tatsächlich verschieden, gehört eine eigene Maßnahme in den Katalog.
  - *Vorsorgehistorie unbekannt:* Die Tätigkeit begann vor der Erfassung. Frühere Nachweise als Quittierung erfassen (4.3), dann **„Historie ist geklärt“**. Ohne Nachweis gilt die Vorsorge als offen.
  - *Klärungsbedarf:* z. B. fehlender Tätigkeitsbeginn oder ein ärztliches Folgedatum, das nicht nach der Durchführung liegt.
- **Falldaten bearbeiten:** Beginn der Tätigkeit, Wunsch- bzw. früherer Zieltermin, zuständiger Betriebsarztdienst. **Fall beenden** mit Grund (z. B. Anlass entfällt); beendete Fälle bleiben sichtbar.

### 4.2 Angebote und Veranlassungen

Unter **Angebote** (bei Pflichtvorsorge: **Veranlassungen**) Datum und Weg (E-Mail, Papier, persönlich, sonstig) eintragen und **dokumentieren**. Die Rückmeldung (offen, angenommen, abgelehnt) wird je Eintrag gesetzt – **ohne Grund**. Keine Antwort ist keine Ablehnung. Ein abgelehntes Angebot zählt als unterbreitet; das nächste Angebot wird trotzdem fristgerecht fällig. Falsche Einträge lassen sich mit Grund **stornieren**; sie bleiben durchgestrichen sichtbar.

Einladungsschreiben, Termine und E-Mail-Versand aus der Anwendung folgen in einer späteren Version. Bis dahin dokumentieren Sie hier, wann und wie das Angebot unterbreitet wurde.

### 4.3 Durchführung quittieren (Personalabteilung)

**„Durchführung quittieren“** nur auf Grundlage eines Nachweises:

| Feld | Hinweis |
|---|---|
| Durchgeführt am | tatsächliches Datum (nicht in der Zukunft) |
| Nachweis | Vorsorgebescheinigung oder sonstiger Nachweis |
| Bezeichnung des Nachweises | optional, z. B. Ablageort – keine medizinischen Inhalte |
| Nächster Termin laut Betriebsarzt | „Keine Angabe – regelhafte Frist gilt“ oder ein Datum aus der Bescheinigung |

Quittierungen erscheinen als Zeitleiste mit Herkunft (Betriebsarzt / Personalabteilung), Erfassungszeitpunkt und bearbeitender Person. Der **Bescheinigungsstatus** wird getrennt geführt: *ausstehend* → **„Bescheinigung liegt vor“** → **„Als geprüft markieren“**. Eine ärztliche Quittierung ohne Bescheinigung bleibt in der Arbeitsliste „Bescheinigung ausstehend“.

**Berichtigen oder zurücknehmen:** mit organisatorischem Grund. Die alte Angabe bleibt als „ersetzt“ sichtbar; nichts wird gelöscht. Die Personalabteilung kann auch ärztliche Quittierungen berichtigen; ihre Berichtigung wird als Eintrag der Personalabteilung mit Nachweisgrundlage gespeichert. Der Betriebsarzt kann Einträge der Personalabteilung nicht berichtigen.

## 5. Beschäftigte

**Vorsorge → Beschäftigte**

- **Person anlegen:** Personalnummer (eindeutig), Anrede, Vor- und Nachname, dienstliche E-Mail, Postanschrift (falls nötig), Organisationseinheit, Standort, Beschäftigungsbeginn und -ende. Fehlende Kontaktmöglichkeit oder fehlendes Tätigkeitsprofil werden als Klärungsbedarf angezeigt.
- **Profil zuordnen:** freigegebenes Tätigkeitsprofil und **Beginn der Tätigkeit** wählen. Die Fälle entstehen sofort. Liegt der Beginn in der Vergangenheit, entsteht der Klärfall „Historie unbekannt“. **Beenden** einer Zuordnung (letzter Tag der Tätigkeit) beendet Fälle, die nur aus diesem Profil kamen; bisherige Nachweise bleiben erhalten, nachgehende Vorsorge wird als „nachgehend“ weitergeführt.
- **Individuellen Fall anlegen:** für Wunschvorsorge, geänderte Gefährdung oder anlassbezogene Vorsorge ohne Profil. Ein Anlass (Begründung) ist Pflicht – organisatorisch, nicht medizinisch.
- **Beschäftigungsende eintragen:** Mit dem Status „ausgeschieden“ werden offene Fälle beendet.

### 5.1 CSV-Import

**Vorsorge → Import** (nur mit globalem Geltungsbereich)

1. CSV-Datei wählen (UTF-8, Semikolon oder Komma, höchstens 2 MB bzw. 5 000 Zeilen).
2. **Vorschau erstellen:** Die Spalten werden anhand der Überschriften zugeordnet (z. B. „Personalnummer“, „Vorname“, „Nachname“, „E-Mail“, „Organisationseinheit“, „Standort“, „Eintritt“, „Austritt“, „Tätigkeitsprofile“ mit `;` getrennt, „Tätigkeitsbeginn“). Die Zuordnung lässt sich ändern.
3. Die Vorschau zeigt je Zeile: neu, aktualisiert, unverändert oder Fehler mit Feld und Meldung. Doppelte Personalnummern in der Datei werden als Fehler gemeldet.
4. **Fehlerfreie Zeilen übernehmen.** Vorhandene Personen werden über die Personalnummer aktualisiert; leere Zellen überschreiben nichts. Angebote und Quittierungen kann der Import nicht verändern.

## 6. Katalog

**Katalog** (lesen: alle mit Katalogrecht; pflegen: Personalabteilung)

- **Maßnahmen:** Code, Bezeichnung, Art, Gefährdung bzw. Anlass, Rechtsgrundlage, Bezug zur Gefährdungsbeurteilung, Vorlauf, zweite Frist, Wiederholung, Erinnerungen (Tage vor Fälligkeit, z. B. `90, 60, 30`), zuständiger Dienst, Gültigkeit, Kennzeichen nachgehende Vorsorge / Impfangebot / sonstiges Gesundheitsangebot. Neue Maßnahmen sind **Entwurf**. **Status** öffnet die Auswirkungsprüfung (betroffene Personen und Fälle) vor **Freigeben** oder **Deaktivieren**. Eine Änderung der Fristregeln erzeugt eine neue Fassung; bereits dokumentierte Angebote und Quittierungen bleiben unverändert.
- **Tätigkeitsprofile:** Name, Beschreibung, Bezug zur Gefährdungsbeurteilung, Gültigkeit. Maßnahmen hinzufügen, optional mit abweichender Art oder **kürzeren** Fristen. Erst **Freigeben** erzeugt Fälle für die zugeordneten Personen; vorher zeigt die Anwendung, wie viele betroffen sind.
- **Betriebsarztdienste:** Name, Kontakt, Praxisanschrift, Untersuchungsorte, Hinweise zur Terminvereinbarung. Unter **Konten** werden persönliche Konten mit der Rolle Betriebsarzt zugeordnet, mit **Ende der Beauftragung**.
- **Standorte:** Arbeitsorte der Beschäftigten.

Die Katalogeinträge sind keine pauschalen Rechtsvorgaben. Welche Maßnahme für welche Tätigkeit gilt, entscheidet die Gefährdungsbeurteilung.

## 7. Betriebsarzt

**Betriebsarzt** (nur mit der Rolle Betriebsarzt und Zuordnung zu einem Dienst)

- Die Liste zeigt offene Fälle **Ihrer** Dienste mit Name, Personalnummer (zum Abgleich der Identität), Maßnahme, Art, Fälligkeit und letzter Quittierung. **Person suchen** filtert nach Name oder Personalnummer.
- Im Fall: **Durchgeführt am** (heute vorbelegt), **Nächster Termin** („Keine Angabe – regelhafte Frist gilt“ oder ein Datum) und **„Durchführung bestätigen“**. Es gibt keine Felder für Diagnosen, Befunde oder Bemerkungen.
- Erst die Bestätigung speichert. Ein doppelter Klick oder eine Wiederholung nach Verbindungsabbruch erzeugt keine zweite Quittierung. Bei einem Fehler erscheint keine Erfolgsmeldung – bitte erneut versuchen.
- **Berichtigen** eigener Quittierungen mit Grund; die alte Angabe bleibt sichtbar.
- Die digitale Quittierung ersetzt nicht die Vorsorgebescheinigung nach § 6 Abs. 3 Nr. 3 ArbMedVV; deren Eingang erfasst die Personalabteilung.

## 8. Status meines Bereichs (Bereichsleitung)

**Vorsorge → Status meines Bereichs** zeigt offene **Pflichtvorsorge** in den Ihnen zugewiesenen Organisationseinheiten: Name, Einheit, Maßnahme, Fälligkeit, Ampel und ob Handlungsbedarf besteht. Angebotsvorsorge, Ablehnungen, Bescheinigungen und medizinische Angaben sehen Sie bewusst nicht. Unter **Beschäftigte** sehen Sie die Stammdaten Ihres Bereichs.

## 9. Jahresvorschau

**Jahresvorschau** zeigt die anstehenden Maßnahmen je Monat und Bereich als **Zählwerte** – ohne Namen, Ablehnungen oder Vorsorgehistorie. Sie dient der Planung von Untersuchungstagen und ist auch für den internen Arbeitsschutz freigegeben. Gesetzliche Fälligkeiten bleiben unabhängig davon bestehen. Die bearbeitbare, abgestimmte Jahresplanung mit Terminen folgt in einer späteren Version.

## 10. Hinweise zum Datenschutz

- Erfassen Sie nur organisatorische Angaben. Medizinische Inhalte gehören nicht in VAMIREO.hr – auch nicht in Begründungen oder Nachweisbezeichnungen.
- Ablehnungen werden ohne Grund dokumentiert und dürfen nicht zu Nachteilen führen.
- Jede fachliche Änderung und jedes Öffnen einer Fallakte wird protokolliert.
