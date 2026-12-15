# Administration – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.6.4 (Phase 6) |
| Stand | 15.12.2026 |
| Umfang | Bereich sys: Benutzer, Rollen, Organisation, Verzeichnisdienst und Windows-Anmeldung, E-Mail-Versand, E-Mail-Vorlagen, Einstellungen, Audit-Protokoll, Systeminformationen, Info. Einrichtung der Fachrollen für Personalabteilung, Bereichsleitungen, Betriebsärzte und Arbeitsschutz. |

Jede Änderung wird serverseitig geprüft und im Audit-Protokoll festgehalten. Installation und Betriebsbefehle: `INSTALLATION.md`.

## 0. Bereich „sys“

Alle Verwaltungs- und Konfigurationsseiten liegen im Bereich **sys** (Umschalter oben in der Seitennavigation). Die Gliederung folgt den Technischen Anforderungen VAMIREO:

| Gruppe | Seiten |
|---|---|
| Benutzer und Rechte | Benutzer, Rollen und Rechte |
| Organisation | Organisation (mit Logo der Anwendung) |
| Anbindungen | Verzeichnisdienst (LDAP) mit Windows-Anmeldung, E-Mail-Versand |
| Vorlagen | E-Mail-Vorlagen |
| System | Einstellungen, Audit-Protokoll, Systeminformationen |
| Info | Software-Info, Handbuch |

Jede Person sieht nur die Seiten, für die sie das Recht hat. Die Gruppe **Info** sehen alle angemeldeten Personen.

## 1. Grundsätze

- **Administratoren haben keine fachlichen Rechte.** Die Rolle „Orga-Administrator“ erlaubt die technische Verwaltung, aber keinen Zugriff auf Beschäftigte, Vorsorgefälle oder die Vorsorgekartei. Eine Rolle mit Administrationsrechten kann **keine Quittierungsrechte** erhalten; der Server weist das ab.
- **Neue Benutzer haben keine Rechte** – lokal angelegt oder bei der ersten LDAP-Anmeldung entstanden.
- **Keine Selbstvergabe.** Niemand kann sich selbst Rollen zuweisen oder eine Rolle ändern, die er selbst innehat.
- **Administration nur mit lokalen Konten.** Rollen mit Systemrechten lassen sich nur lokalen Konten zuweisen. So bleibt die Administration auch bei einem AD-Ausfall möglich.
- **Zwei-Faktor-Anmeldung für Administration immer an.** Wer Systemrechte hat, muss sie einrichten und kann sie nicht abschalten.
- **Genau eine AD-Gruppe** entscheidet, *ob* sich jemand anmelden darf. Rollen werden ausschließlich hier vergeben.
- **Interne Deaktivierung hat Vorrang** vor der AD-Gruppe und beendet laufende Sitzungen sofort.
- **Gleichzeitige Bearbeitung:** Haben zwei Personen denselben Datensatz geöffnet, wird die zweite Änderung abgewiesen („Der Datensatz wurde zwischenzeitlich geändert“). Seite neu laden und erneut ändern.

## 2. Benutzer

**sys → Benutzer und Rechte → Benutzer**

| Aktion | Hinweise |
|---|---|
| Lokales Konto anlegen | Benutzername, Vorname, Nachname, optional E-Mail, Startpasswort. Bei der ersten Anmeldung muss das Passwort geändert werden. |
| LDAP-Konten | Entstehen automatisch bei der ersten Anmeldung eines Mitglieds der Zugangsgruppe. Vorname, Nachname, Benutzername und E-Mail werden bei jeder Anmeldung aus dem AD aktualisiert; Rollen und Zuordnungen bleiben unberührt. |
| Deaktivieren / Aktivieren | Deaktivierung beendet alle Sitzungen des Kontos sofort. |
| Passwort zurücksetzen (lokal) | Setzt ein neues Startpasswort; das Konto muss es bei der nächsten Anmeldung ändern. Laufende Sitzungen werden beendet. |
| Zwei-Faktor-Anmeldung zurücksetzen | Für Personen, die Gerät und Wiederherstellungscodes verloren haben. |

**Passwortrichtlinie (lokale Konten):** mindestens 12 Zeichen, höchstens 256, mindestens 5 unterschiedliche Zeichen, nicht der Benutzername, keine verbreiteten Passwörter. Es gibt bewusst keine Pflicht zu Sonderzeichen (Empfehlung des BSI: Länge vor Komplexität).

**Sperre:** Nach mehreren Fehlversuchen wird ein lokales Konto vorübergehend gesperrt (Standard: 5 Versuche, 15 Minuten; einstellbar). Die Meldung bei der Anmeldung verrät nicht, ob ein Konto existiert.

**Letzter Administrator:** Es muss immer mindestens ein aktives, lokales Konto mit unbefristeter Benutzer- und Rollenverwaltung bestehen bleiben. Änderungen, die das verletzen würden (Rolle entziehen, Konto deaktivieren, Rechte aus der Rolle entfernen), werden abgewiesen. So bleibt die Anwendung auch bei einem AD-Ausfall verwaltbar.


## 3. Rollen und Rechte

**sys → Benutzer und Rechte → Rollen und Rechte** und **Benutzer → Rolle zuweisen**

### 3.1 Standardrollen

| Rolle | Zweck |
|---|---|
| Orga-Administrator | Benutzer, Rechte, Organisation, Anbindungen, Einstellungen, Audit lesen – kein Zugriff auf Vorsorgedaten |
| Personalabteilung | Stammdaten, Katalog, Fristen, Angebote, Quittierung auf Nachweisgrundlage, Vorsorgekartei, hochgeladene Vorsorgebescheinigungen, Termine und Schreiben (einschließlich QR-Code sperren), Dashboard, Jahresvorschau, Jahresplanung bearbeiten und freigeben, E-Mail-Vorlagen |
| Bereichsleitung | Beschäftigte des eigenen Bereichs und nur der Handlungsstatus bei Pflichtvorsorge – keine Angebotsvorsorge, keine Ablehnungen, keine Bescheinigungen; Jahresplanung lesen und Vorschläge für den eigenen Bereich |
| Betriebsarzt | Fälle des eigenen Betriebsarztdienstes quittieren und Folgedatum erfassen – am Arbeitsplatz oder mobil (QR-Code, Referenz, eigene Terminliste); Bescheinigung zur eigenen Quittierung hochladen, aber nicht abrufen; Jahresvorschau, Jahresplanung lesen, Vorschläge einreichen und als Betriebsarzt zustimmen |
| Interner Arbeitsschutz | Katalog und Jahresvorschau ohne Personenbezug; Jahresplanung lesen, Vorschläge einreichen und als Arbeitsschutz zustimmen; niemals Quittierungsrechte |
| Datenschutz | Katalog und Audit-Protokoll lesen und exportieren; Jahresplanung lesen (prüfbezogen); Aufbewahrungsfristen freigeben; Prüfeinsicht je Person mit Anlass; Lösch- und Einsichtsprotokoll lesen |

**Seit 0.5.0 (Berichte, Exporte, Löschkonzept):** Das Update ergänzt die Standardrollen: Personalabteilung `report.read`, `report.area`, `record.extract`, `record.authority`, `retention.manage`, `deletion.execute`, `plan.export`; Bereichsleitung `report.area` (Geltungsbereich der Zuweisung); Betriebsarzt und Arbeitsschutz `plan.export`; Datenschutz `retention.release` und `privacy.inspect`. Die Vergabe von `report.read`, `record.extract`, `record.authority`, `deletion.execute` und `privacy.inspect` an weitere Personen erfordert eine Begründung. Das Recht `audit.read` der Administration öffnet **nicht** das Lösch- und Einsichtsprotokoll.

**Seit 0.4.0 (Jahresplanung):** Das Update ergänzt die Standardrollen um die Rechte `plan.*` wie oben beschrieben; der Betriebsarzt erhält zusätzlich die aggregierte Planungsübersicht (nur Anzahlen). Die Ergänzung gilt für die Standardrollen auch dann, wenn Sie sie angepasst haben; vorhandene Rechte werden dabei nicht entfernt. Selbst angelegte Rollen werden nicht verändert – vergeben Sie die Rechte dort bei Bedarf selbst. Für Vorschläge der Bereichsleitung gilt der Geltungsbereich der Zuweisung (eigene Organisationseinheit). Die Rechte „Abstimmung als Betriebsarzt“ und „Abstimmung als Arbeitsschutz“ sollten nur Personen erhalten, die diese Funktion tatsächlich ausüben; wer selbst zustimmt, kann denselben Stand nicht freigeben.

Einzelrechte und Tabelle nach Pflichtenheft §4: `ROLLEN_RECHTE.md`. Eigene Rollen lassen sich aus den Einzelrechten zusammenstellen.

### 3.2 Geltungsbereich einer Zuweisung

| Geltungsbereich | Bedeutung |
|---|---|
| Global | alle Beschäftigten und Fälle |
| Organisationseinheit | die gewählte Einheit und alle untergeordneten Einheiten – für Bereichsleitungen |

Für Rollen mit Zugriff auf Vorsorgedaten (Personalabteilung, Betriebsarzt) ist eine **Begründung** Pflicht. Optional kann ein Ablaufdatum gesetzt werden. Vergabe und Entzug wirken bei der nächsten Anfrage der betroffenen Person.

### 3.3 Betriebsärztliche Konten einrichten

1. Konto anlegen (lokal) oder die Person sich einmal mit dem AD-Konto anmelden lassen.
2. Rolle **Betriebsarzt** zuweisen (Geltungsbereich „Global“, Begründung z. B. „Beauftragung Betriebsarztdienst …“).
3. Die Personalabteilung ordnet das Konto unter **Katalog → Betriebsarztdienste** dem zuständigen Dienst zu und trägt das **Ende der Beauftragung** ein. Erst damit sieht das Konto Fälle – und nur die des Dienstes. Nach dem eingetragenen Datum endet der Zugriff automatisch; zusätzlich das Konto deaktivieren.
4. Für die **mobile Quittierung** muss die Anwendung vom Smartphone oder Tablet aus erreichbar sein (WLAN bzw. VPN, siehe `INSTALLATION.md`). Die Kamera braucht eine verschlüsselte Verbindung (`https://`). Unter **sys → Einstellungen** sollte die öffentliche Adresse gesetzt sein, damit auch die Kamera-App des Telefons den QR-Code öffnen kann.

## 4. Organisation

**sys → Organisation**

- Baum aus Gesellschaften, Einrichtungen, Fachbereichen und Abteilungen (z. B. Kita, Verwaltung, Metall, Holz, Pflege, Küche). Zirkelbezüge werden abgewiesen. Beschäftigte werden diesen Einheiten zugeordnet; Bereichsleitungen erhalten ihre Rolle mit Geltungsbereich „Organisationseinheit“.
- Mitglieder mit Funktion (verantwortlich, Stellvertretung, zuständig, Mitarbeiter) dienen der Übersicht; Rechte entstehen daraus nicht.
- **Logo der Anwendung** (Recht `system.settings.manage`): erscheint oben links in der Kopfzeile. PNG, JPEG oder WebP bis 1 MB; Virenprüfung und Typprüfung nach Inhalt (13). **Entfernen** stellt das VAMIREO-Logo wieder her. Das VAMIREO.hr-Logo bleibt unabhängig davon in Software-Info, Handbuch und als App-Symbol sichtbar.
- **Name und Anschrift des Unternehmens** (Recht `system.settings.manage`): Name, Kurzname, Straße, PLZ, Ort, Telefon, E-Mail und Website. Name, Straße, PLZ und Ort bilden die Rücksendeangabe über dem Anschriftfeld aller PDF-Schreiben. Fehlt die Anschrift, enthält die Rücksendeangabe nur den Namen.
- Standorte (für Beschäftigte und Untersuchungsorte) pflegt die Personalabteilung unter **Katalog → Standorte**, nicht hier.

## 5. Verzeichnisdienst (LDAP/Active Directory)

**sys → Anbindungen → Verzeichnisdienst (LDAP).** Änderungen wirken sofort, ohne Neustart.

| Feld | Hinweis |
|---|---|
| Aktiviert | Ohne Aktivierung ist nur die lokale Anmeldung möglich. |
| Modus | Active Directory (Kontostatus über `userAccountControl`) oder generisches LDAP |
| Server | Ein oder mehrere Domänencontroller. Der Name muss zum Serverzertifikat passen. |
| Port / Verschlüsselung | LDAPS (636) oder STARTTLS (389). Unverschlüsselt ist nicht möglich. |
| Base-DN, Bind-DN, Bind-Passwort | Das Bind-Passwort wird verschlüsselt gespeichert und nie wieder angezeigt („gesetzt“/„nicht gesetzt“). Leer lassen = unverändert. |
| Benutzerfilter | Platzhalter `{username}`, z. B. `(&(objectClass=user)(sAMAccountName={username}))` |
| Zugangsgruppe (DN) | Die **eine** Gruppe, deren Mitglieder sich anmelden dürfen |
| Verschachtelte Gruppen | Standard aus. Im AD-Modus über `LDAP_MATCHING_RULE_IN_CHAIN`. |
| Attribute | Benutzername, stabile Verzeichnis-ID (AD: `objectGUID`), Vorname, Nachname, E-Mail |
| CA-Zertifikate | PEM, ein oder mehrere Zertifikate. Ungültige Eingaben werden abgewiesen. Eine Option zum Abschalten der Prüfung gibt es nicht. |
| Prüfintervall | Wie oft laufende LDAP-Sitzungen gegen das AD geprüft werden (Standard 300 s, 60–3600 s) |
| Zeitlimit | Verbindungs- und Antwortzeit je Anfrage (1–30 s) |

**Prüffunktionen** auf derselben Seite:

1. *Verbindung testen* – TLS-Aufbau, Zertifikat und Bind.
2. *Benutzer testen* – Sucht ein Konto und meldet Kontostatus und Gruppenmitgliedschaft; mit Passwort zusätzlich die Anmeldung.

**Verhalten im Betrieb:**

- Konto im AD deaktiviert oder aus der Gruppe entfernt → keine neue Anmeldung; bestehende Sitzungen enden spätestens nach dem Prüfintervall.
- AD nicht erreichbar → keine neue LDAP-Anmeldung; bestehende LDAP-Sitzungen werden nach Ablauf des Prüfintervalls gesperrt, bis das AD wieder antwortet. Lokale Konten (insbesondere der Administrator) funktionieren weiter.
- Es gibt keinen automatischen Rückfall von LDAP auf lokale Anmeldung. Die Kontoart wird auf der Anmeldeseite ausdrücklich gewählt.
- AD-Passwörter werden weder gespeichert noch protokolliert.

### 5.1 Windows-Anmeldung (Single Sign-on)

Auf den **Terminalservern** und auf PCs der Domäne meldet der Browser die Person mit ihrer Windows-Anmeldung an (Kerberos über „Negotiate“). Eine erneute Passworteingabe entfällt. Dafür braucht es keinen zusätzlichen Anmeldedienst; die Anwendung prüft das Kerberos-Ticket selbst.

**Was geprüft wird:** wie bei der Passwortanmeldung per LDAP – Konto aktiv und nicht abgelaufen, Mitglied der Zugangsgruppe, intern nicht deaktiviert. Neue Personen erhalten keine Rechte. Sitzungen aus der Windows-Anmeldung werden im selben Intervall gegen das AD nachgeprüft. **Voraussetzung ist deshalb eine funktionierende LDAP-Anbindung (Abschnitt 5).**

**Was nicht geht (bewusst):**
- Administration per Windows-Anmeldung: Systemrechte haben nur lokale Konten (Abschnitt 1).
- NTLM: Wird abgewiesen. Funktioniert Kerberos nicht (z. B. Aufruf über die IP-Adresse statt über den Namen), erscheint die normale Anmeldeseite.
- Jedes Ticket gilt nur einmal (Schutz vor Wiedereinspielen).

**Einrichtung durch die IT (einmalig):**

1. **DNS-Name festlegen**, unter dem alle die Anwendung aufrufen, z. B. `hr.firma.local`. Kerberos funktioniert nur über diesen Namen, nicht über die IP-Adresse und nicht über einen CNAME, der auf einen anderen Namen zeigt (dann den Ziel-A-Eintrag verwenden).
2. **Dienstkonto im AD anlegen**, z. B. `svc-hr-http`: ohne Anmelderechte an Rechnern, Passwort läuft nicht ab. Unter *Konto* „Dieses Konto unterstützt Kerberos AES 256-Bit-Verschlüsselung“ aktivieren.
3. **SPN eintragen** (auf einem DC, als Domänen-Administrator):
   `setspn -S HTTP/hr.firma.local FIRMA\svc-hr-http`
4. **Keytab erzeugen** (nur AES, kein RC4):
   `ktpass /princ HTTP/hr.firma.local@FIRMA.LOCAL /mapuser FIRMA\svc-hr-http /crypto AES256-SHA1 /ptype KRB5_NT_PRINCIPAL /pass * /out hr.keytab`
   `ktpass` setzt dabei das Passwort des Dienstkontos neu. Die Keytab ist ein Schlüssel: nur verschlüsselt übertragen und nicht aufbewahren, wo andere sie lesen können.
5. **Keytab auf dem Server ablegen** als `secrets/kerberos.keytab` mit denselben Rechten wie die übrigen Secrets (`chmod 644 secrets/kerberos.keytab`; geschützt ist sie durch das Verzeichnis `secrets/` mit `700`, der Dienst im Container läuft nicht als root). Danach das Backend neu erzeugen: `docker compose up -d --force-recreate backend`. Ein einfaches `docker compose up -d` reicht nicht, wenn die Datei ersetzt statt überschrieben wurde: Der Container sieht dann weiter die alte, leere Datei. Das Backend braucht für die Windows-Anmeldung keine Verbindung zu den Domänencontrollern; die Prüfung läuft allein mit der Keytab.
6. **sys → Anbindungen → Verzeichnisdienst (LDAP) → Windows-Anmeldung:** Realm eintragen (z. B. `FIRMA.LOCAL`), „Windows-Anmeldung einschalten“, speichern. Die Seite zeigt die Prinzipale und die Verschlüsselung der Keytab und nennt fehlende Voraussetzungen. Die Schlüssel selbst werden nie angezeigt.
7. **Browser auf den Terminalservern freigeben** (Gruppenrichtlinie), damit sie das Ticket senden:
   - **Edge und Chrome:** Richtlinie `AuthServerAllowlist` = `hr.firma.local` (Edge: *Microsoft Edge → HTTP-Authentifizierung*; Chrome: *Google Chrome → HTTP-Authentifizierung*). Alternativ die Adresse in die Zone „Lokales Intranet“ aufnehmen (*Internetsteuerung → Sicherheit → Site-zu-Zonen-Zuweisungsliste*, Wert 1).
   - **Firefox:** Richtlinie `Authentication → SPNEGO` = `hr.firma.local` (entspricht `network.negotiate-auth.trusted-uris`).

**Einstellungen:**

| Feld | Hinweis |
|---|---|
| Windows-Anmeldung einschalten | Aus = die Schaltfläche erscheint nicht, der Anmeldeendpunkt antwortet nicht. |
| Kerberos-Realm | Die Domäne in Großbuchstaben. Tickets aus anderen Realms werden abgewiesen. |
| Automatisch anmelden | An: Die Anmeldeseite versucht die Windows-Anmeldung sofort und leitet bei Erfolg direkt weiter. Aus: nur über die Schaltfläche „Mit Windows-Anmeldung anmelden“. Nach dem Abmelden wird im selben Browserfenster nicht automatisch neu angemeldet. |

Optional lässt sich in der `.env` mit `HR_KERBEROS_SERVICE_PRINCIPAL=HTTP/hr.firma.local@FIRMA.LOCAL` festlegen, dass nur genau dieser Prinzipal der Keytab angenommen wird.

**Fehlersuche:**
- *„Dieser Rechner hat kein Windows-Anmeldeticket gesendet“*: Browser-Richtlinie aus Schritt 7 fehlt, Aufruf nicht über den eingetragenen Namen, oder der Rechner ist nicht in der Domäne. Auf dem Terminalserver mit `klist` prüfen, ob ein Ticket für `HTTP/hr.firma.local` geholt wurde.
- *Windows-Anmeldung fehlgeschlagen*: Im Audit-Protokoll steht bei „Anmeldung fehlgeschlagen“ der Grund, z. B. `invalid_ticket` (Keytab passt nicht zum SPN oder die Schlüsselversion ist veraltet – nach erneutem `ktpass` die neue Keytab ablegen), `not_in_group`, `account_disabled`, `foreign_realm`, `ntlm_not_allowed`.
- *Fehler 400 „Request Header Or Cookie Too Large“* nur bei einzelnen Personen: Deren Ticket ist wegen vieler AD-Gruppen groß. Der projekteigene Proxy nimmt seit 0.6.4 bis 64 KB an; im externen Proxy ebenfalls `large_client_header_buffers 4 64k;` setzen (`INSTALLATION.md` §3.5).
- Die Uhrzeit von Server und Domänencontrollern darf höchstens 5 Minuten abweichen (NTP).


## 6. Einstellungen

**sys → System → Einstellungen**

| Einstellung | Standard | Hinweis |
|---|---|---|
| Abmeldung nach Inaktivität | 30 min | 5–480 min |
| Maximale Sitzungsdauer | 10 h | 1–24 h |
| Sperre lokaler Konten nach Fehlversuchen / Sperrdauer | 5 / 15 min | |
| Anmeldeversuche je IP-Adresse (15 Minuten) | 20 | |
| Öffentliche Adresse der Anwendung | leer | z. B. `https://hr.example.invalid`; Grundlage für Links in E-Mails und im QR-Code der Schreiben. Ohne Adresse enthalten E-Mails keinen Link, und QR-Codes lassen sich nur mit dem Scanner in der Anwendung lesen. |
| Gültigkeit der QR-Codes | 90 Tage | 7–730 Tage nach dem Termin (bzw. nach der Freigabe, falls später). Gilt sofort für alle Schreiben, auch bereits freigegebene. |
| Name des Unternehmens | Lebenshilfe Harzkreis-Quedlinburg gGmbH | Kopfzeile, Platzhalter `{{unternehmen}}` |
| VAMIREO-Anwendungen | leer | Name, Adresse (`http(s)://`) und Reihenfolge der Querverweise in der Seitennavigation; leer = keine Einträge. VAMIREO.hr funktioniert ohne die anderen Anwendungen. |
| Wöchentliche Wiedervorlage per E-Mail | an | Montags an die Personalabteilung, nur Anzahlen (überfällig, demnächst fällig, Klärfälle) – keine Namen, keine Anlässe |
| Gelesene Benachrichtigungen löschen nach | 90 Tagen | 7–730 Tage |
| Aufbewahrung des Audit-Protokolls | 24 Monate | Grundlage für `purge-audit-log` (siehe 7) |
| Update-Mitteilungen | an | siehe 12 |
| Akzentfarbe | `#0069b4` | Farbe von Schaltflächen und Links. Die Navigationsfarbe „Pflaume“ ist fest und nicht einstellbar (TA-F01). |

## 7. Audit-Protokoll

**sys → System → Audit-Protokoll** (Recht `audit.read`)

- Erfasst u. a. Anmeldungen und Fehlversuche, Rollenvergaben und -entzüge, Benutzer-, Organisations-, LDAP- und Einstellungsänderungen, Katalogänderungen und Freigaben, Quittierungen und Berichtigungen sowie jedes Öffnen einer Fallakte (`case.viewed`). Ab 0.3.0 zusätzlich: Ausgabe und Sperre von QR-Codes (`qr.issued`, `qr.revoked`), jeder aufgelöste QR-Code (`qr.resolved`) und jede Referenzsuche durch Betriebsärzte (`letter.looked_up`), Hochladen, Abrufen, Abweisen und Entfernen von Bescheinigungen (`certificate.uploaded`, `certificate.viewed`, `certificate.rejected`, `certificate.removed`).
- Einträge enthalten Akteur, Zeitpunkt, Aktion und Objektverweis, aber keine Passwörter und keine Inhalte aus Personen- oder Vorsorgedaten.
- Einträge sind durch eine Hash-Kette verknüpft. Die Datenbankrolle der Anwendung darf Einträge nur anlegen, nicht ändern oder löschen. Die Schaltfläche „Integrität prüfen“ prüft die Kette. Auf der Kommandozeile geht das mit `hr-cli verify-audit`.
- **Filter:** Aktion, Objekt-ID und Zeitraum (von/bis, Ortszeit Deutschland).
- **Export CSV** (Rechte `audit.read` und `audit.export`, ab Werk nur die Rolle Datenschutz): exportiert die gefilterten Einträge, ohne Zeitraum die letzten 90 Tage, höchstens 100 000 Zeilen. Der Export selbst wird als `audit.exported` protokolliert.
- **Aufbewahrung** : Einträge älter als die eingestellte Frist (Standard 24 Monate, siehe 6) entfernt der Befehl

  ```bash
  docker compose run --rm migrate hr-cli purge-audit-log --dry-run
  docker compose run --rm migrate hr-cli purge-audit-log
  ```

  `--dry-run` zeigt nur die Anzahl. Der Befehl braucht die Eigentümerrolle der Datenbank und läuft deshalb im Migrationscontainer. Er hinterlässt den Eintrag `audit.purged`; die Integritätsprüfung beginnt danach beim ältesten verbliebenen Eintrag. Die Löschung erfolgt bewusst manuell.


## 8. Systeminformationen

**sys → System → Systeminformationen** zeigt Version, Umgebung, Datenbankversion, Migrationsstand und die Erreichbarkeit von Redis, aber keine Zugangsdaten.

## 9. E-Mail-Versand (SMTP)

**sys → Anbindungen → E-Mail-Versand** (Recht `system.smtp.manage`, nur Administration)

| Feld | Hinweis |
|---|---|
| Server, Port | Mailserver des Auftraggebers |
| Verbindungssicherheit | `STARTTLS` (Standard, meist Port 587), `TLS` (Port 465) oder „ohne Verschlüsselung – nur internes Relay“. Die letzte Option muss ausdrücklich bestätigt werden und erlaubt keine Anmeldung mit Benutzername und Passwort. |
| CA-Zertifikat (PEM) | optional; nötig, wenn das Serverzertifikat von einer internen CA stammt. Die Zertifikatsprüfung ist nicht abschaltbar. |
| Benutzername, Passwort | Das Passwort wird verschlüsselt gespeichert und nie angezeigt. Leer lassen = unverändert; „Passwort löschen“ entfernt es. |
| Absenderadresse, Absendername, Antwortadresse | Absenderadresse ist Pflicht, sobald der Versand aktiv ist |
| Zustellversuche, Zeitlimit | Standard 6 Versuche; Abstände 1 min, 5 min, 15 min, 1 h, 4 h |

**Testversand:** Schickt eine Testnachricht an eine frei wählbare Adresse und meldet Erfolg oder den Fehler des Servers. Der Test wird protokolliert.

**Verhalten im Betrieb:** E-Mails werden zusammen mit dem fachlichen Vorgang gespeichert und anschließend vom Hintergrunddienst versendet. Fällt der Mailserver aus, wird der Versand wiederholt. Nach dem letzten Versuch gilt die Nachricht als fehlgeschlagen und zählt in der Erinnerung der Personalabteilung als fehlgeschlagene Zustellung. Ab 0.2.0 verschickt VAMIREO.hr auch **Schreiben an Beschäftigte** (Einladungen, Angebote, Terminmitteilungen mit PDF-Anhang). Diese gehen nur nach ausdrücklicher Freigabe durch die Personalabteilung hinaus; der Mailserver muss E-Mails mit PDF-Anhang annehmen (je nach Briefpapier einige hundert KB bis wenige MB).

**Versandprotokoll** (unter derselben Seite): Liste der letzten Nachrichten mit Zeitpunkt, Empfänger, Betreff, Status (ausstehend, wird gesendet, an Mailserver übergeben, fehlgeschlagen, abgebrochen), Anzahl der Versuche und der technischen Fehlermeldung des Servers. Filter nach Status.

- Bei **Schreiben an Beschäftigte** zeigt das Protokoll statt Empfänger und Betreff nur „Beschäftigte Person (Schreiben)“ bzw. „Schreiben der Personalabteilung“ – die Administration sieht keine Vorsorgedaten (Pflichtenheft §6).
- **Erneut senden** gibt es hier nur für interne Nachrichten. Fehlgeschlagene Schreiben klärt die Personalabteilung in der Arbeitsliste „Versandklärung“, weil dort die Adresse geprüft oder auf Papier ausgewichen werden muss.


## 10. E-Mail-Vorlagen

**sys → Vorlagen → E-Mail-Vorlagen** (Recht `config.templates.manage`; Standardrolle Personalabteilung)

- In 0.1.0 gibt es eine Vorlage: **Wiedervorlage (intern)**, die wöchentliche E-Mail an die Personalabteilung.
- Platzhalter in doppelten geschweiften Klammern: `{{vorname}}`, `{{nachname}}`, `{{unternehmen}}`, `{{stichtag}}`, `{{anzahl_ueberfaellig}}`, `{{anzahl_faellig}}`, `{{anzahl_klaerfaelle}}`, `{{link}}`. Unbekannte Platzhalter werden beim Speichern abgewiesen; Pflichtplatzhalter dürfen nicht entfernt werden. Namen von Beschäftigten oder Vorsorgeanlässe gibt es als Platzhalter bewusst nicht.
- „Vorschau mit Beispieldaten“ zeigt den eingegebenen Text mit fiktiven Werten. Jede Änderung erhöht die Version.
- Textvorlagen und PDF-Briefpapier für Schreiben an Beschäftigte pflegt die Personalabteilung im fachlichen Bereich unter **Termine und Schreiben** (Benutzerhandbuch, Abschnitt 10). Sie sind von diesen E-Mail-Vorlagen getrennt.

## 11. Software-Info und Handbuch

**sys → Info** (für alle angemeldeten Personen)

- **Software-Info:** installierte Version, Projektstatus und die Änderungen je Version. Quelle sind `VERSION`, `docs/ENTWICKLUNGSPLAN.md` und `CHANGELOG.md` im Repository; die Inhalte werden beim Bau des Images übernommen und passen damit immer zur installierten Version.
- **Handbuch:** Benutzerhandbuch und dieses Administrationshandbuch mit Inhaltsverzeichnis, ebenfalls beim Bau aus `docs/` übernommen. Verweise auf weitere Projektdateien erscheinen dort als Text. Mit **Suche** über die sichtbaren Handbücher und **Druckansicht** (Schaltfläche „Drucken“, auch „Als PDF speichern“). Die Suche läuft vollständig im Browser; es werden keine Suchbegriffe an den Server gesendet oder protokolliert.
- **Administrationshandbuch nur mit Sys-Rechten (TA-H09):** Reiter, Suchtreffer und Hilfe-Verweise des Administrationshandbuchs sehen nur Konten mit mindestens einem Recht des Verwaltungsbereichs: `system.users.manage`, `system.roles.manage`, `system.org.manage`, `system.ldap.manage`, `system.smtp.manage`, `config.templates.manage`, `system.settings.manage`, `audit.read` oder `system.info.read`. Andere Konten landen beim Aufruf von `/app/admin/handbuch/administration` im Benutzerhandbuch. Das ist eine Sichtbarkeitsregel der Oberfläche: Das Handbuch enthält keine Geheimnisse und ist Teil der ausgelieferten Anwendung und des Repositorys.
- **Hilfe im Kontext (TA-H07):** Das „?“ in der Kopfzeile führt von jeder Seite zum passenden Handbuchabschnitt. Die Zuordnung steht in `frontend/src/pages/info/help.ts`; ein Test prüft bei jedem Bau, dass jede Seite einen Verweis hat und jeder Verweis auf eine vorhandene Überschrift zeigt. Wer eine Überschrift im Handbuch umbenennt, passt dort den Verweis an.
- Die technische Seite **Systeminformationen** (Recht `system.info.read`) bleibt davon getrennt.


## 12. Update-Mitteilungen per E-Mail

VAMIREO.hr informiert alle Mitarbeitenden per E-Mail, sobald eine neue Version läuft.

- **Empfänger:** alle aktiven Benutzerkonten mit E-Mail-Adresse, lokal und aus dem AD, unabhängig von Rollen. Deaktivierte Konten und Konten ohne E-Mail-Adresse erhalten nichts.
- **Inhalt:** Betreff „VAMIREO.hr ‹Version›: Neuerungen“, persönliche Anrede und die Änderungen der Version aus dem Changelog – derselbe Text wie unter sys → Info → Software-Info, als reiner Text. Wurden beim Update Versionen übersprungen, enthält die Mitteilung alle Versionen seit der zuletzt gemeldeten. Ist die Basisadresse gesetzt (6), steht ein Link auf die Software-Info darunter. Die Mitteilung enthält keine Personen- oder Vorsorgedaten.
- **Zeitpunkt:** Der Hintergrunddienst prüft beim Start und danach alle 5 Minuten. Jede Version wird **genau einmal** gemeldet, jede Person erhält sie höchstens einmal – auch nach Neustarts. Nach einem Rückgriff auf eine ältere Version wird nichts versendet.
- **Voraussetzung:** Der E-Mail-Versand (9) ist eingerichtet und aktiv. Solange er aus ist, wird gewartet; sobald er eingeschaltet wird, geht die Mitteilung für die laufende Version hinaus.
- **Abschalten:** sys → Einstellungen → „Update-Mitteilungen“. Wird die Option später wieder eingeschaltet, geht die Mitteilung für die laufende Version hinaus, falls diese noch nicht gemeldet wurde.
- **Nachweis:** Die Nachrichten laufen wie alle E-Mails über die Versandwarteschlange mit Wiederholungen (9). Der Versand der Mitteilung wird im Audit-Protokoll als `release.notified` mit Version und Anzahl der Empfänger festgehalten.

## 13. Virenprüfung (ClamAV)

Alle Uploads werden vor dem Speichern vom Dienst `clamav` geprüft (TA-X02): PDF-Briefpapier, Vorsorgebescheinigungen (PDF, JPEG, PNG), das Logo der Anwendung und Profilbilder. Die Virenprüfung läuft vor der Typprüfung, damit verdächtige Dateien gar nicht erst ausgewertet werden.

- **Verhalten:** Wird ein Befund gefunden, wird der Upload abgewiesen („In der Datei wurde Schadsoftware gefunden“) und als `letterhead.rejected`, `certificate.rejected`, `config.logo.rejected` bzw. `user.avatar.rejected` mit dem Namen der Signatur im Audit-Protokoll festgehalten. Die Datei wird verworfen, nicht gespeichert und auch nicht in eine Quarantäne-Ablage gelegt; ein vorhandenes Logo oder Profilbild bleibt unverändert. Ist der Scanner nicht erreichbar, wird der Upload mit „Die Virenprüfung ist gerade nicht erreichbar“ abgelehnt; die Datei wird **nicht** ungeprüft angenommen.
- **Signaturen:** `freshclam` im Container aktualisiert die Signaturen über das Netz `clamav_update`, das als einziges dieses Dienstes ins Internet darf. Ohne Internetzugang `HR_CLAMAV_NO_FRESHCLAMD=true` setzen und Signaturen anders bereitstellen (`OFFENE_ENTSCHEIDUNGEN.md`).
- **Start:** Der erste Start lädt die Signaturen und braucht einige Minuten. Bis dahin lehnt VAMIREO.hr Uploads ab; alle anderen Funktionen laufen weiter.
- **Benachrichtigung bei Versandfehlern:** Wer Schreiben versendet, bekommt einen endgültig fehlgeschlagenen Versand als Benachrichtigung (Glocke) und auf Wunsch zusätzlich per E-Mail (Benutzereinstellungen).

## 14. Aufbewahrung, Löschung und Löschjournal

Die fachliche Bedienung (Fristen, Löschprüfung, Prüfeinsicht) beschreibt das Benutzerhandbuch, Abschnitt 13 und 14. Für den Betrieb wichtig:

- **Fristen wirken erst nach Freigabe.** Nach der Installation bzw. dem Update auf 0.5.0 sind alle Fristen Entwürfe; es wird nichts gelöscht. Die Freigabe erfolgt durch eine Person mit `retention.release` (Datenschutz), die die Frist nicht selbst zuletzt geändert hat.
- **Tägliche Anwendung:** Der Dienst `scheduler` startet um 03:37 Uhr die Aufgabe `hr.retention_daily` im `worker`. Sie entfernt Inhalte alter Schreiben, löscht alte Schreiben mit Versandnachweis, Bescheinigungsdateien und Importprotokolle – nur nach freigegebenen Fristen – und schreibt je Kategorie einen Eintrag ins Löschprotokoll. Von Hand:

  ```bash
  docker compose exec backend hr-cli run-retention
  ```

  Der Befehl gibt die Anzahl je Kategorie und die Zahl der Personen aus, deren Löschprüfung fällig ist. Die Vorsorgekartei selbst löscht nur die Personalabteilung nach der Löschprüfung.
- **Löschprotokoll:** Die Datenbankrolle der Anwendung darf Einträge nur anlegen und lesen, nicht ändern oder löschen.
- **Löschjournal:** Jede gelöschte Kartei wird zusätzlich mit interner Kennung und Zeitpunkt (ohne Namen) in `deletion-journal.jsonl` im Volume `deletion_journal` (`/data/journal`) eingetragen. Das Volume liegt außerhalb der Datenbank und überdauert deren Wiederherstellung. Ab 0.6.0 enthält jede Sicherung (`scripts/backup.sh`) eine verschlüsselte Kopie; `scripts/restore.sh` **ergänzt** das vorhandene Journal damit nur und entfernt nie Einträge. So bleiben auch Löschungen erhalten, die nach der Sicherung geschehen sind – solange das Volume selbst nicht verloren ist.
- **Nach einer Rücksicherung** führt `scripts/restore.sh` den folgenden Befehl selbst aus. Nur nach einer Rücksicherung von Hand (ohne Skript) immer:

  ```bash
  docker compose exec backend hr-cli reapply-deletions
  ```

  Der Befehl löscht alle Personen erneut, die laut Journal bereits gelöscht waren, und protokolliert das als „Wiederholung nach Rücksicherung“. Ohne Journal-Einträge ändert er nichts.
- **Exporte** werden nicht auf dem Server gespeichert; für heruntergeladene Dateien gelten die Regeln des Verantwortlichen für Arbeitsplatzrechner.

## 15. Datensicherung, Wiederherstellung, Update und Deinstallation

Die Befehle und Abläufe stehen in `INSTALLATION.md` §7 bis §9. Für den Betrieb wichtig:

| Aufgabe | Befehl | Hinweis |
|---|---|---|
| Sicherung | `scripts/backup.sh --keep 14` | im laufenden Betrieb, verschlüsselt mit `secrets/backup_key`, jede Sicherung wird geprüft |
| Sicherung prüfen | `scripts/restore.sh DATEI.hrbak --verify-only` | verändert nichts |
| Wiederherstellung | `scripts/restore.sh DATEI.hrbak` | ersetzt die Datenbank, meldet alle Benutzer ab, wiederholt Löschungen, prüft die Audit-Kette |
| Wiederherstellungstest | `scripts/check-restore.sh --yes` | **nur Testumgebung**, löscht Daten |
| Update | `scripts/update.sh --git-pull` | sichert vorher automatisch |
| Deinstallation | `scripts/uninstall.sh` bzw. `--purge` | `--purge` löscht alle Daten |

- **Schlüssel:** `secrets/backup_key` und `secrets/master_key` getrennt vom Server und von den Sicherungen aufbewahren. Wer den Sicherungsschlüssel besitzt, kann jede Sicherung lesen; Zugriff entsprechend beschränken (`OFFENE_ENTSCHEIDUNGEN.md` OE-27).
- **Sicherungsdateien** enthalten Gesundheitsdaten (verschlüsselt). Ablage nur auf Speicher, der den Vorgaben des Verantwortlichen genügt; Aufbewahrung nach OE-27.
- **Dauer** wird bei jeder Wiederherstellung ausgegeben (gesamt und Datenbank). Gemessene Werte aus Test und CI stehen in `TESTREPORT.md`; mit der echten Datenmenge auf der Zielhardware ist die Messung bei der Abnahme zu wiederholen.
- **Nach einer Wiederherstellung** sind Änderungen seit dem Sicherungszeitpunkt verloren. Bereits versandte E-Mails und Schreiben werden nicht erneut versandt; die Personalabteilung prüft die Vorgänge seit dem Sicherungszeitpunkt.
- **Update von 0.5.0:** `scripts/update.sh` ergänzt den neuen Schlüssel `backup_key` und erstellt die erste Sicherung mit dem neuen Werkzeug-Image, bevor die Dienste neu starten.
