# Benutzerhandbuch – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.6.3 (Phase 6) |
| Stand | 15.12.2026 |
| Zielgruppe | Personalabteilung, Bereichsleitungen, Betriebsärztinnen und Betriebsärzte, interner Arbeitsschutz, Datenschutz |
| Umfang | Anmeldung und Oberfläche, Vorsorgefälle mit Fristen und Arbeitslisten, Angebote und Veranlassungen, Quittierung durch Personalabteilung und Betriebsarzt, Beschäftigte und CSV-Import, Katalog, Status für Bereichsleitungen, Jahresvorschau, Jahresplanung mit Abstimmung und Freigabe, Termine, Textvorlagen, PDF-Briefpapier, Schreiben mit Einzel- und Serienversand, Papierübergabe, Rückläufer, Terminänderungen, QR-Code in Schreiben, mobile Quittierung (Scan, Referenzsuche, Terminliste), Upload der Vorsorgebescheinigung, Auswertungen und Exporte (CSV, XLSX, PDF), Export des Jahresplans, Auszug der Vorsorgekartei, Behördenexport, Aufbewahrungsfristen, Löschprüfung, Prüfeinsicht des Datenschutzes |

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
- **Fragezeichen „?“:** Hilfe zur aktuellen Seite. Ein Klick öffnet das Handbuch an dem Abschnitt, der die Seite beschreibt; der Name des Abschnitts steht im Tooltip.
- **Glocke:** Benachrichtigungen; eine rote Zahl zeigt ungelesene Einträge. Ein Klick öffnet die letzten Benachrichtigungen, z. B. die tägliche Erinnerung an anstehende Fristen, mit Link zur passenden Arbeitsliste. Benachrichtigungen enthalten keine Namen.
- **Zahnrad:** Benutzereinstellungen (siehe 1.2),
- **Profilbild und Name:** Benutzermenü mit Benutzereinstellungen, Wechsel zwischen hellem und dunklem Design und Abmelden.

Menüs der Kopfzeile schließen mit der Escape-Taste oder einem Klick daneben.

**Seitennavigation**

- Oben der **Anwendungsumschalter**: „hr“ ist der fachliche Bereich, „sys“ die Verwaltung. In „sys“ sehen alle die Gruppe **Info** mit Software-Info und Handbuch (siehe 1.3); Verwaltungsseiten nur mit dem jeweiligen Recht. Hat die Administration weitere VAMIREO-Anwendungen hinterlegt, erscheinen sie als Links.
- Darunter die Menüpunkte, je nach Recht: **Übersicht**, die Gruppen **Vorsorge** (Vorsorgefälle, Status meines Bereichs, Beschäftigte, Import) und **Katalog** (Maßnahmen, Tätigkeitsprofile, Betriebsarztdienste, Standorte), **Termine und Schreiben** (Schreiben, Termine, Textvorlagen, Briefpapier), **Betriebsarzt** und **Planung** (Jahresplanung, Jahresvorschau). Gruppen lassen sich per Klick auf- und zuklappen; die Gruppe der aktuellen Seite ist aufgeklappt. Der aktuelle Eintrag ist farbig hinterlegt und links markiert.
- Auf schmalen Bildschirmen (Smartphone) ist die Navigation eingeklappt und öffnet sich über die Schaltfläche „Navigation“ links in der Kopfzeile.

### 1.2 Benutzereinstellungen

Über das Zahnrad oder das Benutzermenü erreichbar:

- **Profil:** Name, Benutzername, E-Mail-Adresse und Kontotyp. Bei Unternehmenskonten kommen Name und E-Mail-Adresse aus dem Active Directory.
- **Profilbild:** freiwillig, PNG, JPG oder WEBP bis 1 MB. Das Bild wird vor dem Speichern auf Viren geprüft; ist die Prüfung gerade nicht erreichbar, versuchen Sie es später erneut. Es erscheint in Ihrer Kopfzeile und ist für andere Mitarbeitende sichtbar. Ohne Bild werden Ihre Initialen angezeigt. „Bild entfernen“ löscht es vollständig.
- **Darstellung:** helles oder dunkles Design. Die Einstellung gilt für diesen Browser. Kopfzeile und Seitennavigation bleiben immer im VAMIREO-Design.
- **Passwort ändern** (nur lokale Konten) und **Zwei-Faktor-Anmeldung**.
- **Benachrichtigungen per E-Mail:** Für einzelne Benachrichtigungsarten können Sie zusätzlich eine E-Mail erhalten – derzeit für **„Versandfehler bei Schreiben“**. Die E-Mail enthält wie die Glocke keine Namen, nur den Hinweis und einen Link. Voraussetzung ist eine E-Mail-Adresse in Ihrem Konto.

### 1.3 Software-Info und Handbuch

Unter **sys → Info**, für alle angemeldeten Personen:

- **Software-Info:** installierte Version, aktueller Entwicklungsstand und was sich in jeder Version geändert hat (neueste Version aufgeklappt).
- **Handbuch:** dieses Benutzerhandbuch mit Inhaltsverzeichnis zum Springen. Das Handbuch passt immer zur installierten Version. Wer Rechte im Verwaltungsbereich „sys“ hat (z. B. Benutzer, Rollen oder Audit-Protokoll), sieht zusätzlich das Administrationshandbuch als zweiten Reiter.
  - **Hilfe zur Seite:** Das „?“ in der Kopfzeile führt von jeder Seite direkt zum passenden Abschnitt.
  - **Suchen:** Das Feld „Im Handbuch suchen“ durchsucht die Handbücher, die Sie sehen dürfen, gleichzeitig. Mehrere Wörter müssen alle im selben Abschnitt vorkommen; Groß- und Kleinschreibung spielt keine Rolle. Die Trefferliste zeigt Abschnitt, Handbuch und einen Ausschnitt mit hervorgehobenem Suchwort; ein Klick springt zum Abschnitt, gegebenenfalls auch in das Administrationshandbuch.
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

Die Startseite zeigt unter **„Vorsorge auf einen Blick“** die Ampelverteilung und Kennzahlen mit direktem Sprung in die Arbeitslisten: Überfällig, Demnächst fällig, Erstvorsorge offen, Klärfälle, Offene Rückmeldungen, Bescheinigung ausstehend, Regelkonflikte, Nachgehende Vorsorge sowie Beschäftigte mit Klärungsbedarf. Mit **30 / 60 / 90 Tage** wählen Sie das Zeitfenster für „demnächst fällig“. Mit dem Recht für Schreiben kommen **Termin erforderlich**, **Schreiben im Entwurf** und **Versandklärung** hinzu (Abschnitt 10).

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

Quittierungen erscheinen als Zeitleiste mit Herkunft (Betriebsarzt, Betriebsarzt (mobil) oder Personalabteilung), Erfassungszeitpunkt, bearbeitender Person und – wenn über ein Schreiben quittiert – dessen Referenz („Schreiben K7QF-2MXA“). Der **Bescheinigungsstatus** wird getrennt geführt: *ausstehend* → **„Bescheinigung liegt vor“** → **„Als geprüft markieren“**. Eine ärztliche Quittierung ohne Bescheinigung bleibt in der Arbeitsliste „Bescheinigung ausstehend“.

**Bescheinigung als Datei** (Recht „Vorsorgebescheinigungen hochladen, ansehen und als Fehlablage entfernen“):

- **„Bescheinigung hochladen (PDF, JPEG, PNG)“** unter der Quittierung, höchstens 10 MB, PDF bis 10 Seiten. Jede Datei wird vor der Annahme auf Schadsoftware geprüft; ist die Prüfung nicht erreichbar, wird der Upload abgelehnt. Fotos werden neu gespeichert – Kamera- und Ortsangaben (EXIF) werden dabei entfernt. Der Status springt auf *vorhanden*; prüfen Sie die Bescheinigung und setzen Sie **„Als geprüft markieren“**.
- Auch der Betriebsarzt kann zu seiner eigenen Quittierung eine Bescheinigung hochladen (z. B. als Foto am Smartphone). Er kann sie danach nicht mehr abrufen.
- **„Bescheinigung ansehen“** öffnet die Datei; jeder Abruf wird protokolliert.
- **„Als Fehlablage entfernen“** mit Grund (z. B. „ärztlicher Befund statt Bescheinigung“): Der Dateiinhalt wird sofort gelöscht, nur Zeitpunkt, Person und Grund bleiben. Der Status geht auf *ausstehend* zurück; danach kann die richtige Bescheinigung hochgeladen werden. Solange eine Datei hinterlegt ist, kann der Status nicht von Hand auf *ausstehend* gesetzt werden.
- Hochgeladen werden darf ausschließlich die **arbeitgeberseitige Vorsorgebescheinigung** (§ 6 Abs. 3 Nr. 3 ArbMedVV) – keine Befunde, Atteste oder ärztlichen Unterlagen.

**Berichtigen oder zurücknehmen:** mit organisatorischem Grund. Die alte Angabe bleibt als „ersetzt“ sichtbar; nichts wird gelöscht. Die Personalabteilung kann auch ärztliche Quittierungen berichtigen; ihre Berichtigung wird als Eintrag der Personalabteilung mit Nachweisgrundlage gespeichert. Der Betriebsarzt kann Einträge der Personalabteilung nicht berichtigen.

## 5. Beschäftigte

**Vorsorge → Beschäftigte**

- **Person anlegen:** Personalnummer (eindeutig), Anrede, Vor- und Nachname, dienstliche E-Mail, Postanschrift (falls nötig), Organisationseinheit, Standort, Beschäftigungsbeginn und -ende. Fehlende Kontaktmöglichkeit oder fehlendes Tätigkeitsprofil werden als Klärungsbedarf angezeigt.
- **Profil zuordnen:** freigegebenes Tätigkeitsprofil und **Beginn der Tätigkeit** wählen. Die Fälle entstehen sofort. Liegt der Beginn in der Vergangenheit, entsteht der Klärfall „Historie unbekannt“. **Beenden** einer Zuordnung (letzter Tag der Tätigkeit) beendet Fälle, die nur aus diesem Profil kamen; bisherige Nachweise bleiben erhalten, nachgehende Vorsorge wird als „nachgehend“ weitergeführt.
- **Individuellen Fall anlegen:** für Wunschvorsorge, geänderte Gefährdung oder anlassbezogene Vorsorge ohne Profil. Ein Anlass (Begründung) ist Pflicht – organisatorisch, nicht medizinisch.
- **Beschäftigungsende eintragen:** Mit dem Status „ausgeschieden“ werden offene Fälle beendet.
- **Auszug der Vorsorgekartei:** Unten auf der Seite der Person (Abschnitt 13.1). Bei ausgeschiedenen Personen führt ein Verweis zur Löschprüfung.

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
- Oben rechts: **„QR-Code scannen“** und **„Meine Termine“** führen zur mobilen Quittierung (7.1).

### 7.1 Mobil quittieren (Smartphone oder Tablet)

**Betriebsarzt → QR-Code scannen** – am besten in der als App installierten Anwendung (1.4). Drei Wege zum Schreiben:

| Ansicht | So geht's |
|---|---|
| **QR-Code scannen** | Kamerazugriff erlauben und den QR-Code oben rechts auf dem Schreiben in den Rahmen halten. Kamerabilder werden nur im Gerät ausgewertet und nie gespeichert oder übertragen; übertragen wird allein die erkannte Kennung. Der Code der **Vorschau** („VORSCHAU“-Aufdruck) wird erkannt, kann aber nichts quittieren. |
| **Referenz** | Die Referenz steht unter dem QR-Code (z. B. `K7QF-2MXA`; Groß-/Kleinschreibung und Bindestrich egal). Funktioniert auch, wenn der QR-Code abgelaufen oder gesperrt ist. |
| **Meine Termine** | Termine Ihrer Dienste an einem Tag (heute vorbelegt) mit den eingeplanten Personen; der Name führt zum Schreiben. |

Ist die Kamera-App des Telefons verwendet worden, öffnet der Link im QR-Code die Anwendung direkt; ohne Anmeldung erscheint zuerst die Anmeldeseite.

**Quittieren:**

1. Es erscheinen Name, Personalnummer (zum Abgleich der Identität), Termin und die Anlässe des Schreibens, für die **Ihr** Dienst zuständig ist. Anschrift, E-Mail oder andere Personaldaten werden nicht angezeigt. Ist das Schreiben unbekannt oder einer anderen Praxis zugeordnet, lautet die Meldung nur „Schreiben nicht gefunden“.
2. **Jeden durchgeführten Anlass einzeln ankreuzen.** Nichts ist vorausgewählt; der Scan allein bestätigt nichts. Nicht angekreuzte Anlässe bleiben offen und behalten ihre eigene Frist.
3. Je Anlass ggf. **Durchgeführt am** ändern (heute vorbelegt) und **„Früheren nächsten Termin festlegen“**.
4. **„‹n› ausgewählte(n) Anlass/Anlässe bestätigen“.** Die Erfolgsmeldung „Gespeichert: …“ erscheint erst, wenn der Server gespeichert hat. Bei Verbindungsabbruch erscheint „Keine Verbindung – nicht bestätigt“; **„Erneut senden“** erzeugt keinen doppelten Eintrag. Ein zweiter Scan desselben Codes zeigt bereits quittierte Anlässe als *quittiert*.
5. Optional unter dem quittierten Anlass: **„Bescheinigung fotografieren oder hochladen“** – nur die arbeitgeberseitige Vorsorgebescheinigung, keine Befunde.

**QR-Code abgelaufen oder gesperrt:** Über den Code ist keine Quittierung mehr möglich. Die Seite verweist auf die Suche über die Referenz und die Terminliste; dort bleibt die Quittierung möglich.

## 8. Status meines Bereichs (Bereichsleitung)

**Vorsorge → Status meines Bereichs** zeigt offene **Pflichtvorsorge** in den Ihnen zugewiesenen Organisationseinheiten: Name, Einheit, Maßnahme, Fälligkeit, Ampel, den nächsten geplanten Termin (nur das Datum) und ob Handlungsbedarf besteht. Angebotsvorsorge, Ablehnungen, Bescheinigungen und medizinische Angaben sehen Sie bewusst nicht. Unter **Beschäftigte** sehen Sie die Stammdaten Ihres Bereichs.

## 9. Jahresvorschau und Jahresplanung

### 9.1 Jahresvorschau

**Planung → Jahresvorschau** zeigt die anstehenden Maßnahmen je Monat und Bereich als **Zählwerte** – ohne Namen, Ablehnungen oder Vorsorgehistorie. Sie dient der Planung von Untersuchungstagen und ist auch für den internen Arbeitsschutz freigegeben. Gesetzliche Fälligkeiten bleiben unabhängig davon bestehen. Über **Zur Jahresplanung** gelangen Sie direkt in die bearbeitbare Planung.

### 9.2 Jahresplanung – Überblick

**Planung → Jahresplanung** enthält einen Plan je Kalenderjahr. Ein Plan besteht aus **Planeinträgen** – keine Personen, keine medizinischen Angaben:

- **Praxistag:** ein Tag (optional mit Uhrzeit, Ort, Kapazität), an dem ein Betriebsarztdienst Vorsorge anbietet.
- **Zeitfenster:** ein Zeitraum, in dem Vorsorge stattfinden soll, ohne festen Tag.
- **Ersatztermin:** ein weiterer Tag, der einen bestehenden Praxistag ersetzt oder ergänzt (z. B. für Verhinderte).

Jeder Eintrag kann auf einen **Standort**, einen **Bereich** und eine **Maßnahme** eingeschränkt werden; ohne Angabe gilt er für alle.

Der Plan hat einen **Status** und einen **Stand** (Versionsnummer):

| Status | Bedeutung |
|---|---|
| Entwurf | Die Personalabteilung bereitet den Plan vor. |
| In Abstimmung | Betriebsarzt und Arbeitsschutz werden beteiligt; mindestens eine Zustimmung fehlt. |
| Abgestimmt | Beide Beteiligten haben dem aktuellen Stand zugestimmt; die Freigabe ist möglich. |
| Freigegeben | Die Personalabteilung hat den aktuellen Stand betrieblich freigegeben. |
| Geändert | Ein freigegebener Plan wurde danach geändert; der geänderte Stand ist noch nicht wieder freigegeben. |

Wurde einem Stand zugestimmt oder wurde er freigegeben, eröffnet die nächste Änderung automatisch einen **neuen Stand**. So bleibt nachvollziehbar, worauf sich jede Zustimmung bezieht.

### 9.3 Planen (Personalabteilung)

- **Jahresplan anlegen:** Kalenderjahr wählen. Je Jahr gibt es einen Plan.
- **Eintrag anlegen:** Art, Dienst, Datum bzw. Zeitraum, optional Uhrzeit, Ort, Standort, Bereich, Maßnahme, Kapazität und ein organisatorischer Hinweis. Für Praxistage kann eine **Serie** angelegt werden (wöchentlich, alle zwei Wochen oder monatlich, 2 bis 52 Termine innerhalb des Planjahres).
- **Ändern** und **Entfällt** (mit Grund) – entfallene Einträge bleiben sichtbar („Entfallene Einträge zeigen“).
- **Aufteilen:** Ein Zeitfenster wird an einem Tag geteilt; bei einem Praxistag entsteht ein weiterer Tag, auf den ein Teil der Kapazität übergeht.
- **Zusammenfassen:** Weitere Einträge derselben Art und desselben Dienstes gehen im gewählten Eintrag auf; die Kapazitäten werden addiert. Einträge mit Termin können nicht zusammengefasst werden.
- **Ersatztermin:** legt einen Ersatztermin zum gewählten Praxistag an.
- **Ansicht:** Liste, nach Monaten oder nach Quartalen.

### 9.4 Fälligkeit, Planung und Durchführung

Mit dem Recht „Aggregierte Planungsübersicht“ sehen Sie unter dem Plan je Monat getrennt:

- **Fällig** – Vorsorgefälle mit Fälligkeit im Monat,
- **Rechtzeitig abgedeckt** – davon mit Termin oder passendem Planeintrag vor der Fälligkeit; **davon terminiert** – mit Termin,
- **Nicht abgedeckt**, **Praxistage**, **Plankapazität** und **Durchgeführt** (Quittierungen im Monat).

Ein Planeintrag deckt einen Fall ab, wenn Dienst, Standort, Bereich und Maßnahme passen und der Eintrag zwischen Beginn des Vorlaufs der Maßnahme (frühestens heute) und der Fälligkeit liegt. Die Kapazität der Praxistage wird in der Reihenfolge der Fälligkeiten verteilt; in der Spalte Kapazität sehen Sie die voraussichtliche Auslastung („3 / 10“).

Unter **Konflikte und Lücken** stehen – nur als Anzahl – Fälle ohne passenden Planeintrag, Fälle, für die die Kapazität nicht reicht, Termine nach der Fälligkeit und Fälle ohne zugeordneten Dienst. **Einplanen** öffnet einen vorbefüllten Eintrag (Zeitfenster bis zur frühesten Fälligkeit), den Sie anpassen können. Überfällige Fälle werden gesondert gezählt: Planen Sie sie direkt unter **Termine** ein.

**Die Fälligkeiten selbst ändern sich durch den Plan nie.** Das System zeigt Lücken und Konflikte, es entscheidet nichts.

### 9.5 Abstimmung und Freigabe

1. **Abstimmung beginnen** (Personalabteilung) – der Plan geht in „In Abstimmung“.
2. **Betriebsarzt** und **Arbeitsschutz** erklären mit ihrem eigenen Konto **Abstimmung erklären**: „Zugestimmt“ oder „Organisatorische Rückmeldung“ (dann mit kurzer Beschreibung), jeweils mit Datum.
3. Findet die Abstimmung außerhalb von VAMIREO.hr statt (Besprechung, E-Mail, Telefon), erfasst die Personalabteilung sie mit **Externe Abstimmung erfassen**: beteiligte Person, Art der Abstimmung, Datum.
4. **Freigeben** ist erst möglich, wenn beide Beteiligten dem Stand seit der letzten wesentlichen Änderung zugestimmt haben. Die Gründe, warum die Freigabe noch nicht möglich ist, stehen unter „Abstimmung“. Wer selbst mit dem eigenen Konto als Beteiligte zugestimmt hat, kann nicht freigeben (Vier-Augen-Prinzip).

Sichtbar bleiben jederzeit: Beteiligte, Datum und Weg der Abstimmung, Stand, Freigabe mit Datum und Person sowie die **Änderungshistorie**.

### 9.6 Änderungen nach der Freigabe

Ein freigegebener Plan bleibt jederzeit änderbar; er steht dann auf „Geändert“.

- Bei jeder Änderung können Sie angeben, ob sie **wesentlich** ist. Ohne Angabe gilt der Vorschlag des Systems: neue und entfallene Einträge, Aufteilen, Zusammenfassen sowie Änderungen an Art, Datum, Dienst, Standort, Bereich oder Maßnahme gelten als wesentlich; Uhrzeit, Ort, Kapazität und Hinweis nicht.
- Nach einer **wesentlichen** Änderung ist vor der nächsten Freigabe eine erneute Zustimmung beider Beteiligten nötig. Nach einer unwesentlichen Änderung kann sofort erneut freigegeben werden.
- **Dringende Einzelmaßnahmen werden nicht verzögert:** Einträge eines einmal freigegebenen Plans sind sofort nutzbar, auch wenn der geänderte Stand noch nicht wieder freigegeben ist. Termine für einzelne Personen legen Sie zudem jederzeit direkt unter **Termine** an.
- **Unterjährige Neueinstellungen** und Profilwechsel erscheinen sofort in der Auswertung als Lücke und können ohne Warten auf den nächsten Jahresplan eingeplant werden.

### 9.7 Termine aus dem Plan

Nach der ersten Freigabe legt **Termin anlegen** zu einem Praxistag oder Ersatztermin einen Termin unter **Termine** an (Recht „Termine anlegen“ erforderlich). Ort ist der Ort des Eintrags, sonst der Standort. Personen ordnen Sie dort wie gewohnt zu.

Ändern Sie danach Datum, Uhrzeit, Ort oder Dienst des Eintrags, wird der Termin mitgeändert. Sind Personen zugeordnet, ist ein Grund Pflicht; zu bereits übermittelten Schreiben entstehen **Änderungsmitteilungen als Entwurf** – es gibt keine stillschweigende Umbuchung. **Entfällt** sagt den Termin ab; zu übermittelten Schreiben entstehen Absagen als Entwurf. Eine Person wird nie automatisch auf einen anderen Termin umgebucht: Sagen Sie die alte Zuordnung ab und ordnen Sie die Person dem Ersatztermin zu.

### 9.8 Vorschläge (Betriebsarzt, Arbeitsschutz, Bereichsleitung)

Mit **Vorschlag einreichen** (oder **Vorschlag** an einem Eintrag) schlagen Sie einen neuen Eintrag, eine Änderung oder einen Entfall vor – mit organisatorischer Begründung, ohne Personen oder medizinische Inhalte. Die **Bereichsleitung** reicht Vorschläge nur für den eigenen Bereich ein und sieht nur ihre eigenen Vorschläge.

Die Personalabteilung **entscheidet**: übernehmen und den Plan automatisch anpassen, als übernommen markieren (wenn sie den Plan selbst angepasst hat) oder nicht übernehmen (mit Begründung). Jede Entscheidung steht in der Änderungshistorie.

### 9.9 Jahresplan exportieren

Im Abschnitt **Export** eines Jahresplans laden Sie den **freigegebenen Stand** als PDF, Excel (XLSX) oder CSV herunter – Betriebsarzt und Arbeitsschutz ebenso wie die Personalabteilung (A28). Der Export enthält die Planeinträge und Zählwerte je Monat, aber keine Personen. Änderungen nach der Freigabe erscheinen erst nach der nächsten Freigabe. Die Personalabteilung kann zusätzlich den **aktuellen Arbeitsstand** exportieren; er ist im Dokument als nicht freigegeben gekennzeichnet. Vor der ersten Freigabe gibt es keinen Export des freigegebenen Stands.

## 10. Termine und Schreiben

Einladungen, Angebote und Terminmitteilungen erstellt VAMIREO.hr als PDF-Schreiben. **Nichts wird automatisch verschickt:** Das System schlägt vor, die Personalabteilung wählt aus, prüft und gibt frei (Pflichtenheft §8.3).

### 10.1 Termine

**Termine und Schreiben → Termine** (Recht „Termine einsehen“; Anlegen und Ändern mit „Termine verwalten“)

- **Termin anlegen:** Betriebsarztdienst, Datum, Beginn und Ende, Ort, optional Standort, Kapazität und eine organisatorische Notiz. Keine medizinischen Angaben.
- **Anlässe zuordnen:** In der Terminansicht über **„Fälle zuordnen“** nach Person oder Maßnahme suchen. Ein Termin kann mehrere Anlässe derselben Person bündeln; jeder Anlass wird später getrennt quittiert. Liegt der Termin nach der Fälligkeit, erscheint der Hinweis „Termin nach Fälligkeit“.
- **Status je Anlass:** geplant, Termin geändert, wahrgenommen, nicht wahrgenommen, abgesagt. „Nicht wahrgenommen“ und „abgesagt“ bringen den Fall in die Arbeitsliste **Termin erforderlich** (Vorsorgefälle).
- **Ändern oder absagen** verlangt einen Grund; jede Änderung steht im Änderungsverlauf. Hängen an dem Termin schon Schreiben, gilt:
  - Entwürfe zeigen automatisch den neuen Stand.
  - Freigegebene, noch nicht übermittelte Schreiben gehen zurück in den Entwurf und müssen neu freigegeben werden.
  - Zu bereits übermittelten Schreiben legt VAMIREO.hr je Person eine **Terminänderung** bzw. **Terminabsage** als Entwurf an – mit altem und neuem Termin. Diese Entwürfe gibt die Personalabteilung frei wie jedes andere Schreiben.
- Personen, deren Fälle außerhalb Ihres Geltungsbereichs liegen, sehen Sie nicht; die Belegung zählt sie trotzdem mit.

### 10.2 Schreiben erstellen (Vorschlagsliste)

**Termine und Schreiben → Schreiben** (Recht „Schreiben erstellen“)

1. Die **Vorschlagsliste** zeigt Fälle, die in den nächsten 30/60/90 Tagen fällig sind und für die noch kein offenes Schreiben und kein Angebot seit der letzten Durchführung vorliegt. Filter: Zeitraum, Organisationseinheit. Die Spalte **Zustellweg** zeigt „E-Mail“, „Papier (keine E-Mail)“ oder **„Adresse fehlt“**.
2. Personen ankreuzen (oder **Alle auswählen**) und **„Entwürfe anlegen“**. Im Dialog wählen Sie Zustellweg (automatisch, E-Mail, Papier), bei Bedarf die Art des Schreibens, einen **Termin** und die **Rückmeldefrist**.
3. Je Person und Art entsteht **ein** Entwurf; mehrere Anlässe derselben Person werden gebündelt. Pflichtvorsorge und Angebotsvorsorge kommen immer in getrennte Schreiben. Übersprungene Fälle (z. B. beendet, bereits offenes Schreiben) stehen mit Grund im Ergebnis.

Die Arbeitslisten oben: **Offen** (alles noch nicht Übermittelte), **Entwurf**, **Freigegeben**, **Versandklärung**, **Übermittelt**, **Storniert**, **Alle**. Die Spalte **Referenz** (z. B. `K7QF-2MXA`) ist eine nicht sprechende Kennung; sie steht im Dateinamen des PDF statt Name oder Anlass.

### 10.3 Prüfen, freigeben, versenden

In der Ansicht eines Schreibens:

- **Prüfung:** Rot markierte Punkte verhindern die Freigabe: keine gültige E-Mail-Adresse beim E-Mail-Weg, keine freigegebene Vorlage, fehlende Werte für Variablen der Vorlage (z. B. Termindaten, wenn kein Termin gewählt ist), ein abgesagter Termin oder ein inzwischen beendeter Fall. Gelbe Hinweise blockieren nicht, z. B. eine unvollständige Postanschrift beim Papierweg (dann nur zur persönlichen Übergabe geeignet).
- **PDF-Vorschau öffnen** zeigt das Schreiben (mit Aufdruck „VORSCHAU“) mit den echten Daten; **„Zustellweg und Frist ändern“** passt Weg, Rückmeldefrist und Briefpapier an.
- **Freigeben:** PDF, E-Mail-Betreff und E-Mail-Text werden **eingefroren**. Enthält die Vorlage den QR-Code, erhält das Schreiben dabei einen neuen, zufälligen QR-Code (gespeichert wird nur ein Prüfwert; der Code selbst steht nur im PDF). Spätere Änderungen an Vorlage, Briefpapier oder Stammdaten ändern ein freigegebenes Schreiben nicht mehr. Das eingefrorene PDF ist über **„Freigegebenes PDF öffnen“** abrufbar; jeder Abruf wird protokolliert.
- **Per E-Mail versenden:** Die E-Mail mit dem PDF im Anhang geht über die Versandwarteschlange. Sobald der Mailserver sie angenommen hat, steht das Schreiben auf **Versandt** und das Angebot bzw. die Einladung ist beim Fall dokumentiert. Schlägt der Versand endgültig fehl, landet das Schreiben in **Versandklärung**, und Sie erhalten eine Benachrichtigung.
- **Papier:** Freigegebene Papierschreiben in der Liste ankreuzen und **„‹Anzahl› Papier-Schreiben drucken“** – es entsteht ein PDF, in dem jedes Schreiben auf einem neuen Blatt beginnt (Duplexdruck). Danach je Schreiben **„Übergabe erfassen“** mit Datum und Weg (per Post bzw. Hauspost oder persönlich). Erst damit gilt das Schreiben als übermittelt.
- **Serienversand:** In der Liste mehrere Entwürfe oder freigegebene Schreiben ankreuzen und **„Prüfen, freigeben und versenden“**. Jedes Schreiben wird einzeln geprüft; Schreiben mit Problemen bleiben stehen, die übrigen gehen hinaus. Das Ergebnis listet beides. Papierschreiben werden dabei nur freigegeben; die Übergabe erfassen Sie wie oben.

### 10.4 Versandklärung, Rückläufer, Storno

- **Versandklärung:** Nach einem Versandfehler **„Erneut per E-Mail senden“** (z. B. nach Korrektur der E-Mail-Adresse) oder alternativ **„Übergabe erfassen“** auf Papier.
- **Rückläufer erfassen:** Kommt ein Brief oder eine E-Mail nachträglich als unzustellbar zurück, kurz beschreiben, was zurückkam (keine Gesundheitsangaben). Das Schreiben geht in die Versandklärung, und der Angebotsnachweis beim Fall wird zurückgenommen – das Angebot gilt erst nach erneuter Übermittlung als erfolgt.
- **Stornieren** ist bis zur Übermittlung möglich, mit organisatorischem Grund (z. B. „doppelt angelegt“). Ein bereits übermitteltes Schreiben kann nicht storniert werden; bei Terminänderungen entsteht stattdessen eine Änderungsmitteilung (10.1).

### 10.4a QR-Code eines Schreibens

In der Ansicht eines freigegebenen Schreibens zeigt **QR-Code** den Zustand:

| Zustand | Bedeutung |
|---|---|
| *gültig* (bis Datum) | Betriebsarzt kann über den Code quittieren. Gültig bis Termin (bzw. Freigabe, falls später) plus die unter sys → Einstellungen festgelegten Tage (Standard 90). |
| *abgelaufen* | Keine Quittierung über den Code; Referenzsuche und Terminliste bleiben möglich. |
| *gesperrt* (mit Zeitpunkt und Grund) | Automatisch bei Storno, bei Freigabe einer Änderungsmitteilung oder Absage (der Code des ersetzten Schreibens), wenn ein Schreiben nach einer Terminänderung zurück in den Entwurf geht – oder von Hand. |

**„QR-Code sperren“** (Recht „Schreiben freigeben und versenden“) mit organisatorischem Grund, z. B. „Schreiben verloren“. Die Sperre ist endgültig; ein neuer Code entsteht nur mit einem neuen Schreiben.

### 10.5 Textvorlagen

**Termine und Schreiben → Textvorlagen** (Recht „Textvorlagen pflegen“; Freigabe mit „Textvorlagen freigeben“)

- Es gibt Vorlagen für Angebotsvorsorge, Pflichtvorsorge, freiwilliges Angebot, Wunschvorsorge, Erinnerung, Terminänderung und Terminabsage. Die mitgelieferten Standardtexte sind **Entwürfe**: Bitte inhaltlich prüfen, an Ihr Unternehmen anpassen und freigeben. Ohne freigegebene Vorlage kann kein Schreiben dieser Art freigegeben werden.
- Jede Vorlage besteht aus **PDF-Inhalt**, **E-Mail-Betreff** und **E-Mail-Text**. Variablen in doppelten geschweiften Klammern (z. B. `{{mitarbeiter.nachname}}`, `{{termin.datum}}`, `{{massnahmen.liste}}`) stehen rechts unter „Verfügbare Variablen“. Unbekannte Variablen werden beim Speichern abgewiesen.
- **`{{einladung.qr_code}}`** setzt den QR-Code zur mobilen Quittierung auf die erste Seite des PDFs – an die im Briefpapier festgelegte Stelle, mit der Referenz darunter. Die Variable erzeugt im Text selbst nichts; sie ist nur im PDF-Inhalt erlaubt (nicht in E-Mails) und in allen Standardvorlagen außer der Terminabsage enthalten. Die Vorschau zeigt einen Vorschau-Code, der nie quittieren kann.
- **Vorschau** mit fiktiven Beispieldaten, wahlweise auf einem bestimmten Briefpapier.
- **Fassungen:** Änderungen entstehen immer als neue Fassung im Entwurf. Die Freigabe macht sie unveränderlich; die bisher gültige Fassung wird „ersetzt“. Bei **Angebotsvorsorge** muss die Freigabe bestätigen, dass die Inhalte nach **AMR 5.1** enthalten sind (Angebotsgrund, Gefährdung, Nachteilsfreiheit, Kostenfreiheit, Arbeitszeit, Bescheinigung, Weg zur Terminvereinbarung).
- **Eigene Vorlagen** für eine bestimmte Maßnahme und/oder einen Standort: VAMIREO.hr nimmt immer die spezifischste freigegebene Vorlage (Maßnahme und Standort vor Maßnahme vor Standort vor allgemein). Eine Vorlage, die schon verwendet wurde, kann nur deaktiviert, nicht gelöscht werden.
- **Absender und Rückmeldung:** Absendername, Kontakt, Kontakt für Rückmeldungen und die Standard-Rückmeldefrist (1–90 Tage) gelten für alle Schreiben.

### 10.6 Briefpapier

**Termine und Schreiben → Briefpapier** (Recht „Textvorlagen pflegen“)

- Hochladen als **PDF**, DIN A4, höchstens 5 MB und zwei Seiten (Seite 1 für die erste Seite, Seite 2 für Folgeseiten). Verschlüsselte PDFs werden abgewiesen. Jede Datei wird vor der Annahme auf Schadsoftware geprüft; ist die Prüfung nicht erreichbar, wird der Upload abgelehnt.
- **Gültigkeit:** allgemein, für eine Organisationseinheit (gilt auch für untergeordnete Einheiten) oder einen Standort, optional mit Zeitraum. Es gilt das spezifischste aktive Briefpapier.
- **Layout** (Millimeter, nach DIN 5008 Form B vorbelegt): Lage des Anschriftfelds, Seitenränder, oberer und unterer Rand für erste Seite und Folgeseiten sowie Lage (links, oben) und Kantenlänge (18–40 mm, Standard 25 mm) des QR-Codes auf der ersten Seite. Wählen Sie eine freie Stelle des Briefpapiers mit weißem Hintergrund. Die **Vorschau** zeigt ein Beispielschreiben auf dem Briefpapier.
- Ohne Briefpapier werden Schreiben ohne Hintergrund erzeugt. Die kleine Rücksendeangabe über dem Anschriftfeld kommt in jedem Fall aus Name und Anschrift des Unternehmens unter **sys → Organisation**.

## 11. Hinweise zum Datenschutz

- Erfassen Sie nur organisatorische Angaben. Medizinische Inhalte gehören nicht in VAMIREO.hr – auch nicht in Begründungen oder Nachweisbezeichnungen.
- Ablehnungen werden ohne Grund dokumentiert und dürfen nicht zu Nachteilen führen.
- Jede fachliche Änderung und jedes Öffnen einer Fallakte wird protokolliert, ebenso das Abrufen eines freigegebenen Schreibens.
- Schreiben enthalten keine Diagnosen oder Befunde. Gründe bei Storno, Rückläufer und Terminänderung sind rein organisatorisch.
- Der QR-Code enthält keine personenbezogenen Daten, keine Anlässe und keine Zugangsberechtigung. Wer ihn scannt, sieht nur nach Anmeldung und nur als zuständiger Betriebsarzt etwas.
- Die Jahresplanung enthält keine Personen. Abstimmungen, Rückmeldungen und Vorschläge sind rein organisatorisch.
- Hochgeladen wird nur die arbeitgeberseitige Vorsorgebescheinigung. Versehentlich hochgeladene Befunde sofort als **Fehlablage entfernen** (4.3) – der Inhalt wird dabei gelöscht.

## 12. Auswertungen und Exporte

**Auswertung und Datenschutz → Auswertungen**

1. **Bericht** wählen. Angeboten werden nur Berichte, für die Sie das Recht haben:
   - **Offene und überfällige Pflichtvorsorge** und **Noch offene Angebotsfälle** – mit Namen, Personalnummer, Bereich, Fälligkeit und Status (Personalabteilung).
   - **Fristgerechte Angebotsunterbreitung** – je Maßnahme die Anzahl fristgerecht, demnächst fällig, überfällig und Klärfall sowie die im Zeitraum unterbreiteten Angebote; ohne Namen und **ohne Rückmeldungen**.
   - **Terminplanung** – Termine mit Kapazität und Belegung; Teilnehmerlisten mit Namen nur für die Personalabteilung (Häkchen „Teilnehmerlisten mit Namen aufnehmen“).
   - **Jahresvorschau** – fällige Anlässe je Monat und Maßnahme, nur Anzahlen.
   - **Bereichsübersicht Pflichtvorsorge** – je Organisationseinheit Beschäftigte und Handlungsbedarf, ohne Namen. Die Bereichsleitung sieht nur ihren Bereich.
2. **Filter** setzen (je nach Bericht Zeitraum, Organisationseinheit, Maßnahme, Kalenderjahr). Die Vorschau aktualisiert sich sofort.
3. **Herunterladen** als PDF, Excel (XLSX) oder CSV. Die Datei enthält dieselben Angaben wie die Vorschau und auf einem eigenen Blatt bzw. im Kopf die Filter und den Stand.

Jeder Download wird protokolliert (Bericht, Format, Filter, Zeilenzahl). Dateien mit Personenbezug tragen den Hinweis „Vertraulich“; verwenden Sie sie nur für die jeweilige Aufgabe und löschen Sie sie danach. Ob Angebote angenommen oder abgelehnt wurden, steht in keinem Bericht.

CSV-Dateien sind für Excel vorbereitet (Semikolon, UTF-8). Werte, die mit `=`, `+`, `-` oder `@` beginnen, werden mit einem vorangestellten Apostroph geschützt.

## 13. Auszug, Aufbewahrung und Löschung

### 13.1 Auszug der Vorsorgekartei (Personalabteilung)

Auf der Seite einer Person unter **Auszug der Vorsorgekartei**:

- **Auszug erstellen (PDF):** für die beschäftigte Person, z. B. beim Ausscheiden oder auf Anfrage. Enthält Stammdaten, Anlässe, durchgeführte Vorsorge (ohne Befunde) und Angebote mit der eigenen Rückmeldung der Person.
- **Verzicht dokumentieren:** wenn die Person keinen Auszug möchte – mit Vermerk, wann und wie der Verzicht erklärt wurde.
- **Export für Behörde:** nur auf Anordnung, mit Behörde und Aktenzeichen. Enthält keine Rückmeldungen zu Angeboten.

Gespeichert wird nur ein Nachweis (Zeitpunkt, Art, Person, Prüfsumme), nicht die Datei.

### 13.2 Aufbewahrungsfristen

**Auswertung und Datenschutz → Aufbewahrung und Löschung**

Die Tabelle zeigt je Kategorie Frist, Beginn, Grundlage und Status. Fristen im Status **Entwurf** sind Vorschläge und werden **nicht angewendet**.

- **Ändern** (Personalabteilung): Monate und Grundlage. Danach ist die Frist wieder ein Entwurf.
- **Freigeben** (Datenschutz): macht die Frist wirksam. Wer zuletzt geändert hat, kann nicht freigeben.
- Freigegebene Fristen für Schreiben, Versandnachweise, Bescheinigungen und Importprotokolle werden jeden Morgen automatisch angewendet. Die Vorsorgekartei wird nie automatisch gelöscht (13.3).
- **Weitere Speicherorte** nennt Audit-Protokoll, Benachrichtigungen, Exporte und Datensicherungen mit ihrer Regelung.
- Das **Löschprotokoll** zeigt jede Löschung mit Umfang, aber ohne Namen.

### 13.3 Löschprüfung (Personalabteilung)

**Auswertung und Datenschutz → Löschprüfung** listet ausgeschiedene Beschäftigte, standardmäßig nur die mit abgelaufener Frist. In der Detailansicht prüft das System:

1. Beschäftigung beendet
2. Frist für die Vorsorgekartei freigegeben
3. Frist abgelaufen
4. Auszug übergeben oder Verzicht dokumentiert
5. keine nachgehende Vorsorge mehr offen (sonst den Anlass nach Klärung beenden)
6. keine Löschsperre
7. keine Schreiben in Bearbeitung oder im Versand
8. keine künftigen Termine

Sind alle Punkte erfüllt, erscheint **Vorsorgekartei löschen**. Zur Bestätigung geben Sie die Personalnummer ein. Gelöscht werden Stammdaten, Anlässe, Quittierungen, Angebote, Bescheinigungen und Schreiben der Person; das lässt sich nicht rückgängig machen.

**Löschsperre setzen:** bei einer abweichenden Aufbewahrungspflicht (z. B. laufendes Verfahren), mit Grund und Datum der erneuten Prüfung. **Aufheben** mit Begründung.

## 14. Prüfeinsicht (Datenschutz)

**Auswertung und Datenschutz → Prüfeinsicht**

Die Rolle Datenschutz sieht keine Fälle und keine Listen. Für eine konkrete Prüfung (z. B. Auskunftsersuchen, Beschwerde, Kontrolle) nehmen Sie Einsicht in die Kartei **einer** Person:

1. **Personalnummer** genau eingeben.
2. **Anlass** angeben (mindestens 5 Zeichen), optional ein **Aktenzeichen**.
3. **Einsicht nehmen:** Die Kartei erscheint lesend.

Jede Einsicht wird mit Anlass protokolliert. Das **Protokoll der Prüfeinsichten** sehen Datenschutz und Personalabteilung; es nennt keine Namen der eingesehenen Personen. Außerdem gibt der Datenschutz die Aufbewahrungsfristen frei (13.2) und liest das Löschprotokoll.
