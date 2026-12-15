# Installation – VAMIREO.hr

| Merkmal | Wert |
|---|---|
| Version | 0.4.0 (Phase 4) |
| Stand | 14.12.2026 |
| Status | Grundinstallation für Test- und Abnahmeumgebungen. **Nicht für den Produktivbetrieb freigegeben.** Backup-, Restore-, Update- und Deinstallationsskripte folgen in Phase 6. |

## 1. Voraussetzungen

| Komponente | Anforderung |
|---|---|
| Betriebssystem | Linux-Server (x86_64) mit Docker Engine ≥ 24 und Docker Compose v2 |
| Ressourcen | 2 vCPU, 4 GB RAM, 10 GB freier Speicher |
| Netzwerk | Ein externer Reverse-Proxy übernimmt TLS und leitet auf den veröffentlichten Port weiter. Ausgehend: LDAPS/STARTTLS zum Domänencontroller, SMTP zum Mailserver. |
| Build | Zugriff auf Docker Hub, PyPI, npm und die Paketquellen der Basis-Images (Debian, Alpine) – oder vorab gebaute Images aus einer internen Registry |

Die Anwendung benötigt **keine** anderen VAMIREO-Anwendungen, keine gemeinsame Datenbank und keine externen Cloud-Dienste.

## 2. Aufbau

```
Browser ──HTTPS──▶ externer Reverse-Proxy ──HTTP──▶ proxy (nginx, 127.0.0.1:8480)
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

- `internal` hat keinen Internetzugang und keine veröffentlichten Ports.
- Alle Namen beginnen mit dem Compose-Projektnamen (Standard `vamireo-hr`). Andere VAMIREO-Anwendungen auf demselben Host kollidieren nicht, solange Projektname und Port verschieden sind.
- Container laufen mit schreibgeschütztem Dateisystem und `no-new-privileges`.
- `clamav_update` erlaubt nur dem Virenscanner das Laden von Signaturen (freshclam). Ohne Internetzugang: `HR_CLAMAV_NO_FRESHCLAMD=true` und Signaturen anderweitig bereitstellen.
- Volumes: `db_data` (Datenbank, gehört in jede Datensicherung; enthält ab 0.2.0 auch Briefpapier und freigegebene PDF-Schreiben), `redis_data` (unkritisch), `clamav_db` (Signaturen, unkritisch), `deletion_journal` (ab 0.5.0: Löschjournal; bewusst getrennt von der Datenbanksicherung aufbewahren, siehe `ADMINISTRATION.md` §14). Ein Dokumenten-Volume gibt es nicht; Dateien liegen in der Datenbank (`ARCHITEKTUR.md` §3).

## 3. Installation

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
| `HR_HTTP_BIND` / `HR_HTTP_PORT` | Adresse und Port für den externen Reverse-Proxy | `127.0.0.1` / `8480` |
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

Erzeugt `master_key`, `db_owner_password`, `db_app_password`, `redis_password` und die leere Datei `kerberos.keytab` (für die Windows-Anmeldung, `ADMINISTRATION.md` §5.1). Vorhandene Dateien werden nie überschrieben.

> **Master-Key sichern.** Mit ihm sind LDAP-Bind-Passwort, SMTP-Passwort und Zwei-Faktor-Geheimnisse verschlüsselt. Getrennt von den Datensicherungen aufbewahren.

### 3.3 Images bauen und starten

```bash
docker compose build
```

```bash
docker compose up -d
```

Hinter einem TLS-prüfenden Proxy kann beim Bauen eine zusätzliche CA übergeben werden (gelangt nicht ins Image):

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f backend/Dockerfile -t vamireo-hr-backend:0.1.0 .
```

```bash
DOCKER_BUILDKIT=1 docker build --secret id=extra_ca,src=/pfad/zur/proxy-ca.pem -f frontend/Dockerfile -t vamireo-hr-proxy:0.1.0 .
```

Kontrolle:

```bash
docker compose ps
```

```bash
curl -s http://127.0.0.1:8480/api/health/ready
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

    location / {
        proxy_pass http://127.0.0.1:8480;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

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
| Nach Rücksicherung der Datenbank: Löschungen wiederholen | `docker compose exec backend hr-cli reapply-deletions` |

Technische Protokolle enthalten keine Beschäftigten- oder Vorsorgedaten und keine Passwörter.

## 6. Nur für Test- und Entwicklungsumgebungen

| Zweck | Befehl |
|---|---|
| Fiktive Beispieldaten anlegen (in `production` gesperrt) | `docker compose exec backend hr-cli seed-demo` |
| Entwicklungsdienste (PostgreSQL, Redis, Test-AD auf `127.0.0.1`) | `docker compose -f compose.dev.yaml up -d` |
| Stack mit Test-AD und Mailpit (Simulation) | `docker compose -f compose.yaml -f compose.test.yaml up -d` |

Die Beispieldaten sind fiktiv (Adressen unter `example.invalid`, Personalnummern 90101–90106) und legen Beispielkonten `demo.personal`, `demo.leitung`, `demo.arzt`, `demo.arbeitsschutz`, `demo.ohnerechte` an. Ergebnisse gegen Test-AD und Mailpit gelten als **Simulation**.

## 7. Noch nicht enthalten

Backup/Restore-, Update- und Deinstallationsskripte (Phase 6). Bis dahin: Datenbank mit `pg_dump` sichern, den Master-Key getrennt aufbewahren und nach jeder Rücksicherung `hr-cli reapply-deletions` ausführen.
