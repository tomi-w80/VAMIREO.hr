# Abnahmeprotokoll – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.6.0 (Phase 6) |
| Stand | 15.12.2026 |
| Zweck | Vorlage für die Prüfung in der Umgebung des Auftraggebers. Sie ergänzt die automatisierten Tests (`TESTREPORT.md`) um alles, was nur dort geprüft werden kann. |
| Status | **Nicht ausgefüllt.** Die Anwendung ist erst nach vollständiger Abnahme und Freigabe durch den Auftraggeber produktionsbereit (TA-V05, Pflichtenheft §11). |

**Daten:** Für die Abnahme nur fiktive Personen verwenden, z. B. die Demodaten (`scripts/install.sh --test --demo`) oder eigene Testpersonen mit Adressen unter `example.invalid`. Echte Beschäftigten- oder Gesundheitsdaten erst nach Freigabe in die Produktivinstallation.

**Ausfüllen:** Ergebnis „bestanden“, „nicht bestanden“ (mit Beschreibung) oder „entfällt“ (mit Begründung); Datum und Kürzel der prüfenden Person.

## 1. Installation und Betrieb (TA-B05, TA-B06)

| Nr. | Prüfung | Vorgehen | Erwartung | Ergebnis | Datum, Kürzel |
|---|---|---|---|---|---|
| B-01 | Installation | `scripts/install.sh` auf dem Zielserver (`INSTALLATION.md` §3) | alle Dienste `healthy`, Anmeldung als Administrator mit Zwei-Faktor-Einrichtung | | |
| B-02 | Reverse-Proxy und TLS | Aufruf über `https://<adresse>/app/` | gültiges Zertifikat, keine Warnungen, Weiterleitung von `/` auf `/app/` | | |
| B-03 | Parallelbetrieb | `scripts/check-parallel.sh` neben einer anderen VAMIREO-Anwendung | „ok“ für alle Schritte | | |
| B-04 | Sicherung | `scripts/backup.sh` auf das vorgesehene Sicherungsziel | Datei `.hrbak` erstellt und geprüft; Schlüssel getrennt verwahrt (OE-27) | | |
| B-05 | Wiederherstellung mit Dauer | in der **Testumgebung**: `scripts/check-restore.sh --yes` mit realistischer Datenmenge (fiktiv) | „Wiederherstellungstest bestanden“; Dauer notieren und mit der zulässigen Ausfallzeit vergleichen | Dauer A: ___ Dauer B: ___ | |
| B-06 | Wiederherstellung auf neuem Server | Secrets und Sicherung auf einen zweiten Server, `install.sh`, `restore.sh` (`INSTALLATION.md` §7.3) | Anmeldung möglich, Daten vorhanden, LDAP- und SMTP-Passwörter funktionieren | | |
| B-07 | Update | `scripts/update.sh` von der installierten auf die neue Version | Sicherung vorher, Migration erfolgreich, Software-Info zeigt die neue Version | | |
| B-08 | Deinstallation | in der Testumgebung `scripts/uninstall.sh`, danach `--purge` | erst Daten erhalten, dann vollständig entfernt; Secrets und Sicherungen bleiben | | |
| B-09 | Zeitplan | Cron-Eintrag für die tägliche Sicherung; Protokoll nach einem Tag prüfen | Sicherung vorhanden, alte Generationen entfernt | | |

## 2. Anbindungen

| Nr. | Prüfung | Vorgehen | Erwartung | Ergebnis | Datum, Kürzel |
|---|---|---|---|---|---|
| N-01 | Active Directory (LDAPS oder STARTTLS) | sys → Anbindungen → Verzeichnisdienst, Verbindungstest mit CA-Zertifikat | Verbindung mit Zertifikatsprüfung; ohne passendes CA-Zertifikat Ablehnung | | |
| N-02 | Zugangsgruppe | Anmeldung eines Kontos in und eines Kontos außerhalb der Zugangsgruppe | nur Mitglieder melden sich an; neue Benutzer ohne Rechte | | |
| N-03 | Entzug | Konto aus der Gruppe entfernen bzw. sperren | Sitzung endet spätestens nach dem Nachprüfintervall | | |
| N-04 | Windows-Anmeldung | auf dem Terminalserver mit Edge/Chrome nach `ADMINISTRATION.md` §5.1 | Anmeldung ohne Passworteingabe; ohne Keytab Schaltfläche unsichtbar | | |
| N-05 | Mailserver | sys → Anbindungen → E-Mail, Testnachricht; Schreiben mit PDF an eine Testadresse | Zustellung, TLS, Absender korrekt; Anhang lesbar | | |
| N-06 | Rückläufer | Schreiben an eine nicht existierende Adresse | Klärfall, erneuter Versand möglich (A09) | | |
| N-07 | Virensignaturen | Signaturstand im Virenscanner prüfen (freshclam oder Spiegel, OE-07) | aktueller Stand; EICAR-Testdatei wird abgewiesen | | |

## 3. Geräte und Druck

| Nr. | Prüfung | Vorgehen | Erwartung | Ergebnis | Datum, Kürzel |
|---|---|---|---|---|---|
| G-01 | App-Installation (TA-W04) | Installation als App auf Windows, Android, iOS/iPadOS | Symbol, Name, Start ohne Adresszeile; keine Personendaten offline | | |
| G-02 | Scan gedruckter Schreiben | Schreiben auf dem Briefpapier des Auftraggebers drucken, mit Dienst-Smartphones (Android, iOS) scannen | Code wird erkannt, Quittierung je Anlass (A18, A20, A21) | | |
| G-03 | Gesperrter Code | ersetztes Schreiben scannen | keine Quittierung, Hinweis (A29) | | |
| G-04 | Bescheinigungsfoto | Foto einer fiktiven Bescheinigung mit dem Smartphone hochladen | Bild lesbar, ohne Ortsangaben gespeichert | | |
| G-05 | Fensterumschlag | gedrucktes Schreiben falten und in den Hausumschlag stecken | Anschrift vollständig im Fenster | | |
| G-06 | Exporte | XLSX und CSV in der Büro-Software des Auftraggebers öffnen | Umlaute, Datumsangaben und Spalten korrekt | | |

## 4. Fachliche Abnahme (Pflichtenheft §11)

Alle Kriterien A01–A29 sind automatisiert getestet (`TESTREPORT.md` §3). Bei der Abnahme mit den **freigegebenen** Profilen, Maßnahmen, Fristen, Rollen und Vorlagen des Auftraggebers (`OFFENE_ENTSCHEIDUNGEN.md`) wiederholen; das Vorgehen je Kriterium steht in `TESTPLAN.md` §4.

| Kriterien | Prüfende Stelle | Ergebnis | Datum, Kürzel |
|---|---|---|---|
| A01–A06, A14, A15, A17, A23, A27 (Fristen, Fälle, Quittierung) | Personalabteilung, Betriebsarzt | | |
| A07–A09, A11, A13, A25 (Schreiben, Termine) | Personalabteilung | | |
| A10, A16, A22 (Rechte, auch über Exporte und direkte Aufrufe) | Datenschutz, IT | | |
| A12 (Ausscheiden, Auszug, Löschprozess) | Personalabteilung, Datenschutz | | |
| A18–A21, A29 (mobile Quittierung mit echten Geräten, siehe G-02/G-03) | Betriebsarzt | | |
| A24, A26, A28 (Jahresplanung, Export Arbeitsschutz) | Personalabteilung, Arbeitsschutz, Betriebsarzt | | |

## 5. Sicherheit und Last

| Nr. | Prüfung | Vorgehen | Erwartung | Ergebnis | Datum, Kürzel |
|---|---|---|---|---|---|
| S-01 | Schwachstellenscan (TA-X07) | OWASP ZAP gegen die Testinstallation | keine hohen oder kritischen Befunde | | |
| S-02 | Rechteprüfung je Endpunkt | Stichprobe mit Konten jeder Rolle, auch direkte API-Aufrufe | nur erlaubte Daten; Verweigerungen ohne Offenlegung | | |
| S-03 | Last | nach dem Mengengerüst des Auftraggebers (Personen, Fälle, gleichzeitige Benutzer, Serienversand) | Antwortzeiten im vereinbarten Rahmen | | |

## 6. Freigabe

| Rolle | Name | Datum | Unterschrift |
|---|---|---|---|
| Auftraggeber (Personalabteilung) | | | |
| Betriebsärztlicher Dienst | | | |
| Datenschutz | | | |
| IT-Betrieb | | | |
