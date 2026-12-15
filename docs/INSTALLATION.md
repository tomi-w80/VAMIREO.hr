# Installation – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.6.1 (Phase 6) |
| Stand | 15.12.2026 |
| Status | Installation für Test- und Abnahmeumgebungen mit Skripten für Installation, Update, verschlüsselte Sicherung, Wiederherstellung und Deinstallation (TA-B05, TA-B06). **Nicht für den Produktivbetrieb freigegeben**, solange die Abnahme in der Umgebung des Auftraggebers aussteht. |

## 1. Voraussetzungen

| Komponente | Anforderung |
|---|---|
| Betriebssystem | Linux-Server (x86_64) mit Docker Engine ≥ 24 und Docker Compose v2 |
| Ressourcen | 2 vCPU, 4 GB RAM, 10 GB freier Speicher |
| Netzwerk | Ein externer Reverse-Proxy übernimmt TLS und leitet auf den veröffentlichten Port weiter. Ausgehend: LDAPS/STARTTLS zum Domänencontroller, SMTP zum Mailserver. |
| Build | Zugriff auf Docker Hub, PyPI, npm und die Paketquellen der Basis-Images (Debian, Alpine) – oder vorab gebaute Images aus einer internen Registry |
| Werkzeuge auf dem Host | `git`, `bash`, `tar`, `sha256sum`, `curl`; für den Wiederherstellungstest zusätzlich `python3` |

Die Anwendung benötigt **keine** anderen VAMIREO-Anwendungen, keine gemeinsame Datenbank und keine externen Cloud-Dienste.

## 2. Aufbau

```
Browser ──HTTPS──▶ externer Reverse-Proxy ──HTTP──▶ proxy (nginx, 127.0.0.1:8481)
                                                       ├── /app/  Oberfläche (statisch)
                                                       └── /api/  ──▶ backend (FastAPI) ──▶ db, redis, LDAP
                                                     worker / scheduler (Celery) ──▶ db, redis, LDAP, SMTP
```

| Dienst | Aufgabe | Netzwerke |
|---|---|---|
| `proxy` | Auslieferung der Oberfläche, Weiterleitung `/api`, Sicherheits-Header, Rate-Limits | `edge` |
| `migrate` | führt beim Start die Datenbankmigrationen aus und beendet sich | `internal` |
| `backend` | REST-API | `edge`, `internal`, `egress` |
| `worker` | Hintergrundaufgaben (E-Mail-Versand, Fristneuberechnung 02:17 Uhr, Erinnerungen 06:43 Uhr, LDAP-Nachprüfung, Bereinigung) | `internal`, `egress` |
| `scheduler` | Zeitplan (Celery Beat) | `internal` |
| `db` | PostgreSQL 17 | `internal` |
| `redis` | Nachrichtenbroker mit Passwort | `internal` |
| `clamav` | Virenprüfung hochgeladener Dateien (PDF-Briefpapier) | `internal`, `clamav_update` |
| `backup-tool` | nur für die Skripte: verschlüsselt und prüft Sicherungen, liest und ergänzt das Löschjournal; startet nur mit `docker compose run` (Profil `tools`) | keins |

- `internal` hat keinen Internetzugang und keine veröffentlichten Ports.
- Alle Namen beginnen mit dem Compose-Projektnamen (Standard `vamireo-hr`). Andere VAMIREO-Anwendungen auf demselben Host kollidieren nicht, solange Projektname und Port verschieden sind. Standardports: VAMIREO.recruiting `8480`, VAMIREO.hr `8481` (ab 0.6.1). Ist der Port belegt, bricht `scripts/install.sh` vor dem Start ab; dann `HR_HTTP_PORT` in `.env` ändern bzw. bei der Erstinstallation `--port` angeben.
- Container laufen mit schreibgeschütztem Dateisystem und `no-new-privileges`.
- `clamav_update` erlaubt nur dem Virenscanner das Laden von Signaturen (freshclam). Ohne Internetzugang: `HR_CLAMAV_NO_FRESHCLAMD=true` und Signaturen anderweitig bereitstellen.
- Volumes: `db_data` (Datenbank, gehört in jede Datensicherung; enthält ab 0.2.0 auch Briefpapier und freigegebene PDF-Schreiben), `redis_data` (unkritisch), `clamav_db` (Signaturen, unkritisch), `deletion_journal` (ab 0.5.0: Löschjournal; die Sicherung enthält eine verschlüsselte Kopie, eine Wiederherstellung ergänzt das vorhandene Journal nur, siehe §7 und `ADMINISTRATION.md` §14). Ein Dokumenten-Volume gibt es nicht; Dateien liegen in der Datenbank (`ARCHITEKTUR.md` §3).

## 3. Installation

**Kurzweg:** `scripts/install.sh` führt die Schritte 3.1 bis 3.4 aus (Voraussetzungen prüfen, Secrets erzeugen, `.env` anlegen, Images bauen, starten, ersten Administrator anlegen). Mehrfacher Aufruf ist unschädlich; vorhandene Secrets, `.env` und Administratoren bleiben unverändert.

```bash
scripts/install.sh
```

| Option | Wirkung |
|---|---|
| `--test` | Testinstallation ohne TLS: `HR_ENVIRONMENT=test`, Sitzungs-Cookie auch über HTTP, Port im Netz erreichbar (`0.0.0.0`). Nie mit echten Daten. |
| `--demo` | fiktive Demodaten anlegen (nur mit `--test`) |
| `--bind`, `--port` | Adresse und Port der Veröffentlichung (Standard `127.0.0.1:8481`) |
| `--admin NAME` | Benutzername des ersten Administrators (Standard `admin`) |
| `--no-build` | Images nicht bauen (bereits vorhanden, z. B. aus einer internen Registry) |

`--test`, `--bind` und `--port` wirken nur, wenn `.env` noch nicht existiert. Die einzelnen Schritte von Hand:

### 3.1 Repository und Konfiguration

```bash
git clone <Repository-URL> vamireo-hr
```

```bash
cd vamireo-hr && cp .env.example .env
```

| Variable | Bedeutung | Standard |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | Projektname, Präfix für Container, Netzwerke, Volumes | `vamireo-hr` |
| `HR_HTTP_BIND` / `HR_HTTP_PORT` | Adresse und Port für den externen Reverse-Proxy | `127.0.0.1` / `8481` |
| `HR_TRUSTED_PROXIES` | IP/CIDR des externen Reverse-Proxys; nur von dort wird `X-Forwarded-For` übernommen | `127.0.0.1/32` |
| `HR_SECRETS_DIR` | Verzeichnis mit den Secrets (außerhalb des Repositorys empfohlen) | `./secrets` |
| `HR_SESSION_COOKIE_SECURE` | Sitzungs-Cookie nur über HTTPS; in Produktion zwingend `true` | `true` |
| `HR_API_DOCS_ENABLED` | OpenAPI-Beschreibung für Berechtigte | `false` |
| `HR_*_CPUS`, `HR_*_MEMORY` | Ressourcenlimits je Dienst | siehe `.env.example` |

`.env` enthält keine Passwörter.

### 3.2 Secrets erzeugen

```bash
scripts/generate-secrets.sh
```

Erzeugt `master_key`, `db_owner_password`, `db_app_password`, `redis_password`, `backup_key` (ab 0.6.0, Schlüssel der Datensicherung) und die leere Datei `kerberos.keytab` (für die Windows-Anmeldung, `ADMINISTRATION.md` §5.1). Vorhandene Dateien werden nie überschrieben.

> **Master-Key und Sicherungsschlüssel sichern.** Mit `master_key` sind LDAP-Bind-Passwort, SMTP-Passwort und Zwei-Faktor-Geheimnisse verschlüsselt, mit `backup_key` die Datensicherungen. Beide getrennt vom Server und getrennt von den Sicherungen aufbewahren (z. B. Passwort-Tresor). Ohne `backup_key` ist keine Sicherung wiederherstellbar, ohne `master_key` sind nach einer Wiederherstellung auf einem neuen Server die LDAP- und SMTP-Passwörter und die Zwei-Faktor-Anmeldungen neu einzurichten.

### 3.3 Images bauen und starten

```bash
docker compose build
```

```bash
docker compose up -d
```

Hinter einem TLS-prüfenden Proxy kann beim Bauen eine zusätzliche CA übergeben werden (gelangt nicht ins Image):

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f backend/Dockerfile -t vamireo-hr-backend:0.6.0 .
```

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f frontend/Dockerfile -t vamireo-hr-proxy:0.6.0 .
```

Kontrolle:

```bash
docker compose ps
```

```bash
curl -s http://127.0.0.1:8481/api/health/ready
```

Alle Dienste müssen `healthy` sein (`migrate` endet mit `exited (0)`).

### 3.4 Ersten Administrator anlegen

```bash
docker compose exec backend hr-cli create-admin --username admin --first-name Vorname --last-name Nachname
```

Das Passwort wird verdeckt abgefragt. Bei der ersten Anmeldung richtet der Administrator die Zwei-Faktor-Anmeldung ein. Die Administratorrolle enthält **keine** fachlichen Rechte; Personalabteilung, Betriebsärzte usw. erhalten eigene Rollen (`ADMINISTRATION.md`).

### 3.5 Externer Reverse-Proxy

```nginx
server {
    listen 443 ssl;
    server_name hr.example.invalid;
    ssl_certificate     /etc/ssl/certs/hr.pem;
    ssl_certificate_key /etc/ssl/private/hr.key;
    client_max_body_size 12m;  # CSV-Import 2 MB, Briefpapier 5 MB, Bescheinigungen 10 MB
    large_client_header_buffers 4 64k;  # Windows-Anmeldung: Kerberos-Tickets größer als 8 KB

    location / {
        proxy_pass http://127.0.0.1:8481;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

**Proxy auf einem anderen Rechner:** Läuft der externe Proxy nicht auf demselben Server wie Docker, in der `.env` `HR_HTTP_BIND` auf die Adresse des Docker-Servers und `HR_TRUSTED_PROXIES` auf die Adresse des Proxys setzen (z. B. `HR_HTTP_BIND=10.0.0.3`, `HR_TRUSTED_PROXIES=10.0.0.2/32`) und `proxy_pass` auf `http://10.0.0.3:8481` richten. Den Port per Firewall nur für den Proxy öffnen. Ohne `HR_TRUSTED_PROXIES` sehen Anmeldebremse und Audit-Protokoll für alle Personen nur die Adresse des Proxys; die Anmeldebremse (10 Versuche je Minute und Adresse) würde dann alle gemeinsam treffen. Nach der Änderung `docker compose up -d` ausführen.

**Windows-Anmeldung über den Proxy:** Der Proxy muss den Header `Authorization` unverändert weitergeben (Standard bei Nginx) und Header bis 64 KB annehmen (`large_client_header_buffers`, siehe oben). Sonst scheitern Personen mit vielen AD-Gruppen mit Fehler 400.

Die Oberfläche ist unter `https://<host>/app/` erreichbar; `https://<host>/` leitet dorthin. Die öffentliche Adresse unter sys → Einstellungen als „Öffentliche Adresse der Anwendung“ eintragen (Links in E-Mails und im QR-Code der Schreiben).

**Mobile Quittierung (ab 0.3.0):** Der QR-Scanner braucht die Kamera des Smartphones. Browser geben sie nur über `https://` frei. Der projekteigene Nginx erlaubt die Kamera ausschließlich für die eigene Adresse (`Permissions-Policy: camera=(self)`); der externe Proxy darf keinen eigenen `Permissions-Policy`-Header mit `camera=()` setzen. Damit Betriebsärzte die Anwendung mobil nutzen können, muss sie von deren Geräten aus erreichbar sein (WLAN oder VPN) – die Entscheidung dazu steht in `OFFENE_ENTSCHEIDUNGEN.md`.

## 4. Anbindung an das Active Directory

Unter sys → Anbindungen → Verzeichnisdienst (LDAP), ohne Neustart wirksam (`ADMINISTRATION.md` §5): Domänencontroller, Port, LDAPS oder STARTTLS, Base-DN, Bind-Konto, DN der **einen** Zugangsgruppe, CA-Zertifikat. Unverschlüsselte Verbindungen und das Abschalten der Zertifikatsprüfung sind nicht vorgesehen.

## 5. Betrieb

| Aufgabe | Befehl |
|---|---|
| Status | `docker compose ps` |
| Protokolle | `docker compose logs -f backend worker` |
| Fristen sofort neu berechnen | `docker compose exec backend hr-cli recompute` |
| Integrität des Audit-Protokolls prüfen | `docker compose exec backend hr-cli verify-audit` |
| Alte Audit-Einträge entfernen (Vorschau, dann ausführen) | `docker compose run --rm migrate hr-cli purge-audit-log --dry-run` bzw. ohne `--dry-run` |
| Freigegebene Aufbewahrungsfristen sofort anwenden | `docker compose exec backend hr-cli run-retention` |
| Datensicherung | `scripts/backup.sh` (§7) |
| Wiederherstellung | `scripts/restore.sh DATEI.hrbak` (§7) |
| Update | `scripts/update.sh` (§8) |
| Deinstallation | `scripts/uninstall.sh` (§9) |

Technische Protokolle enthalten keine Beschäftigten- oder Vorsorgedaten und keine Passwörter.

## 6. Nur für Test- und Entwicklungsumgebungen

| Zweck | Befehl |
|---|---|
| Fiktive Beispieldaten anlegen (in `production` gesperrt) | `docker compose exec backend hr-cli seed-demo` |
| Entwicklungsdienste (PostgreSQL, Redis, Test-AD auf `127.0.0.1`) | `docker compose -f compose.dev.yaml up -d` |
| Stack mit Test-AD und Mailpit (Simulation) | `docker compose -f compose.yaml -f compose.test.yaml up -d` |

Die Beispieldaten sind fiktiv (Adressen unter `example.invalid`, Personalnummern 90101–90106) und legen Beispielkonten `demo.personal`, `demo.leitung`, `demo.arzt`, `demo.arbeitsschutz`, `demo.ohnerechte` an. Ergebnisse gegen Test-AD und Mailpit gelten als **Simulation**.

## 7. Datensicherung und Wiederherstellung

### 7.1 Sicherung

```bash
scripts/backup.sh
```

- Läuft bei laufender Anwendung (konsistenter Datenbank-Schnappschuss mit `pg_dump`); keine Unterbrechung.
- Ergebnis: `backups/<projekt>-<zeitpunkt>.hrbak` (Verzeichnis 0700, Datei 0600). Andere Ablage mit `--dir`, z. B. ein eingehängtes Sicherungslaufwerk. `--keep 14` behält nur die 14 neuesten Sicherungen dieses Projekts.
- Inhalt: Datenbank (mit Briefpapier, Schreiben und Bescheinigungen) und Löschjournal, beide **AES-256-GCM-verschlüsselt** mit `secrets/backup_key` (eigener abgeleiteter Schlüssel je Datei); dazu `manifest.json` mit Version, Datenbankstand, Zeitpunkt und Prüfsummen, ohne personenbezogene Daten. Klartext entsteht dabei nie auf der Platte.
- Jede Sicherung wird nach dem Schreiben vollständig entschlüsselt und geprüft; nur geprüfte Sicherungen werden abgelegt.
- Nicht enthalten (und nicht nötig): Redis, Virensignaturen, Images. Die Secrets gehören **nicht** in dieselbe Ablage.

Regelmäßig per Cron, z. B. täglich 01:23 Uhr mit 14 Generationen:

```
23 1 * * * cd /opt/vamireo-hr && scripts/backup.sh --keep 14 >> /var/log/vamireo-hr-backup.log 2>&1
```

Aufbewahrungsdauer und Speicherort der Sicherungen legt der Verantwortliche fest (`OFFENE_ENTSCHEIDUNGEN.md` OE-27). Gelöschte Personen bleiben in älteren Sicherungen enthalten, bis diese ablaufen; nach einer Wiederherstellung werden sie über das Löschjournal erneut gelöscht.

### 7.2 Sicherung prüfen

```bash
scripts/restore.sh backups/DATEI.hrbak --verify-only
```

Prüft Prüfsummen und entschlüsselt vollständig, ohne etwas zu verändern. Empfohlen nach dem Kopieren auf ein anderes Medium.

### 7.3 Wiederherstellung

```bash
scripts/restore.sh backups/DATEI.hrbak
```

1. Sicherung prüfen (wie 7.2); Abbruch bei Beschädigung, falschem Schlüssel oder wenn die Sicherung von einer **neueren** Version stammt als installiert.
2. Rückfrage: Projektname eingeben (entfällt mit `--yes`).
3. Proxy, Backend, Worker und Scheduler anhalten; Datenbank vollständig ersetzen.
4. Alle Sitzungen beenden – alle Benutzer melden sich neu an.
5. Löschjournal **ergänzen**: Einträge aus der Sicherung kommen hinzu, vorhandene bleiben (`--skip-journal` übernimmt nichts aus der Sicherung).
6. Migration auf den Stand der installierten Version, Backend starten.
7. Alle Löschungen aus dem Journal erneut anwenden (`hr-cli reapply-deletions`); Personen, die nach der Sicherung gelöscht wurden, bleiben gelöscht.
8. Hash-Kette des Audit-Protokolls prüfen, Anwendung vollständig starten, Dauer ausgeben.

Auf einem **neuen Server**: Repository auschecken, das gesicherte Secrets-Verzeichnis (mindestens `master_key`, `backup_key`, `db_owner_password`, `db_app_password`, `redis_password`) nach `secrets/` kopieren, `scripts/install.sh` ausführen (ohne Administrator anzulegen: Abfrage mit Strg+C beenden oder ohne Terminal starten) und dann `scripts/restore.sh` aufrufen.

### 7.4 Wiederherstellungstest

```bash
scripts/check-restore.sh --yes
```

**Nur in Test- und Abnahmeumgebungen** – der Test löscht eine Person und die gesamte Datenbank. Er erstellt eine Sicherung, prüft, dass eine manipulierte Sicherung abgewiesen wird, und stellt zwei Schadensfälle wieder her: (A) Datenbank beschädigt bei erhaltenem Löschjournal, eine Person wurde nach der Sicherung gelöscht; (B) Totalverlust aller Volumes. Verglichen werden alle Tabellen (Zeilenzahl und Inhalts-Prüfsumme) außer Sitzungen, Anmeldeversuchen, Audit- und Löschprotokoll. Die Dauer jeder Wiederherstellung wird ausgegeben. Der Test läuft in der CI bei jedem Commit; Ergebnisse stehen in `TESTREPORT.md`.

## 8. Update

```bash
scripts/update.sh --git-pull
```

1. Optional `git pull --ff-only` (`--git-pull`); ohne die Option gilt der ausgecheckte Stand. Ein Downgrade wird abgewiesen.
2. Fehlende Secrets ergänzen (z. B. `backup_key` beim Update von 0.5.0); vorhandene bleiben unverändert.
3. `HR_VERSION` in `.env` setzen, Images bauen (`--no-build` bei Images aus einer Registry). Die laufenden Dienste bleiben dabei unverändert.
4. Sicherung des laufenden Stands mit `scripts/backup.sh` (`--no-backup` überspringt das – nicht empfohlen).
5. Dienste neu starten; der Dienst `migrate` führt die Datenbankmigration aus. Schlägt sie fehl, starten Backend, Worker und Scheduler nicht.

**Zurück auf die alte Version:** alten Stand auschecken (`git checkout <tag>`), `HR_VERSION` in `.env` zurücksetzen, `docker compose build`, dann die vor dem Update erstellte Sicherung mit `scripts/restore.sh` einspielen.

Die Änderungen jeder Version stehen in `CHANGELOG.md` und in der Anwendung unter sys → Info → Software-Info.

## 9. Deinstallation

```bash
scripts/uninstall.sh
```

Entfernt Container und Netze; Volumes, Images, Secrets und Sicherungen bleiben. `docker compose up -d` setzt den Betrieb mit allen Daten fort.

```bash
scripts/uninstall.sh --purge
```

Löscht zusätzlich alle Volumes (Datenbank, Löschjournal, Virensignaturen) – unwiderruflich, nach Eingabe des Projektnamens. Secrets-Verzeichnis, Sicherungen und Images löscht das Skript nie; das bleibt eine bewusste Handlung nach den Löschfristen des Verantwortlichen.

## 10. Noch nicht abgedeckt

Abnahme in der Umgebung des Auftraggebers (echtes Active Directory, Mailserver, Terminalserver, Smartphones der Betriebsärzte), Last- und Penetrationstest sowie die Wiederherstellung mit echter Datenmenge auf der Zielhardware. Die Skripte wurden in der CI und in einer Testumgebung geprüft (`TESTREPORT.md`).
