#!/usr/bin/env bash
# Verschlüsselte Datensicherung von VAMIREO.hr (TA-B05, TA-B06).
#
# Aufruf (aus einem beliebigen Verzeichnis; der Stack muss laufen):
#   scripts/backup.sh [--dir VERZEICHNIS] [--keep ANZAHL] [-f compose.yaml ...] [--env-file .env]
#
# Inhalt der Sicherungsdatei <projekt>-<zeitpunkt>.hrbak (tar-Archiv):
#   manifest.json  Version, Datenbankstand, Zeitpunkt, Prüfsummen – keine personenbezogenen Daten
#   db.dump.enc    Datenbank (pg_dump, Custom-Format), AES-256-GCM-verschlüsselt
#   journal.enc    Löschjournal, AES-256-GCM-verschlüsselt
# Schlüssel: Docker-Secret backup_key (secrets/backup_key). Klartext wird nie auf die Platte geschrieben.
# Jede Sicherung wird nach dem Schreiben vollständig entschlüsselt und geprüft.
set -euo pipefail
source "$(dirname "$0")/lib/common.sh"
parse_compose_args "$@"
set -- "${REST_ARGS[@]+"${REST_ARGS[@]}"}"

DIR="${HR_BACKUP_DIR:-$ROOT/backups}"
KEEP="${HR_BACKUP_KEEP:-0}"
while [ $# -gt 0 ]; do
  case "$1" in
    --dir) DIR="$2"; shift 2 ;;
    --keep) KEEP="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) fail "Unbekannte Option: $1" ;;
  esac
done
case "$DIR" in /*) ;; *) DIR="$OLDPWD/$DIR" ;; esac
case "$KEEP" in ''|*[!0-9]*) fail "--keep erwartet eine Zahl (0 = alle behalten)" ;; esac

require_docker
PROJECT="$(project_name)"
[ -n "$PROJECT" ] || fail "Compose-Konfiguration nicht lesbar."
service_running db || fail "Die Datenbank (Dienst db) läuft nicht. Bitte zuerst \"docker compose up -d\"."

START=$(date +%s)
umask 077
mkdir -p "$DIR"
chmod 700 "$DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$DIR/$PROJECT-$STAMP.hrbak"
WORK="$(mktemp -d "$DIR/.sicherung-XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

info "Version und Datenbankstand ermitteln"
# Version des laufenden Stands; bei angehaltenem Backend die des installierten Images
if service_running backend; then
  APP_VERSION="$(dc exec -T backend cat /app/VERSION | tr -d '[:space:]')"
else
  APP_VERSION="$(tool cat /app/VERSION | tr -d '[:space:]')"
fi
REVISION="$(dc exec -T db psql -U hr_owner -d hr -tAc 'SELECT version_num FROM alembic_version' | tr -d '[:space:]')"
[ -n "$REVISION" ] || fail "Datenbankstand (alembic_version) nicht lesbar."

info "Datenbank sichern und verschlüsseln"
dc exec -T db pg_dump -U hr_owner -d hr --format=custom --no-password \
  | tool hr-cli backup-encrypt > "$WORK/db.dump.enc"
info "Löschjournal sichern und verschlüsseln"
tool hr-cli journal-export > "$WORK/journal.enc"

info "Sicherung prüfen (vollständig entschlüsseln)"
tool hr-cli backup-decrypt --verify-only < "$WORK/db.dump.enc"
tool hr-cli backup-decrypt --verify-only < "$WORK/journal.enc"

sha() { sha256sum "$1" | cut -d' ' -f1; }
size() { wc -c < "$1" | tr -d ' '; }
cat > "$WORK/manifest.json" <<EOF
{
  "format": "vamireo-hr-backup/1",
  "project": "$PROJECT",
  "app_version": "$APP_VERSION",
  "db_revision": "$REVISION",
  "created_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "encryption": "AES-256-GCM, Schlüssel aus Docker-Secret backup_key (HKDF-SHA256 je Datei)",
  "files": {
    "db.dump.enc": { "sha256": "$(sha "$WORK/db.dump.enc")", "bytes": $(size "$WORK/db.dump.enc") },
    "journal.enc": { "sha256": "$(sha "$WORK/journal.enc")", "bytes": $(size "$WORK/journal.enc") }
  }
}
EOF
tar -C "$WORK" -cf "$TARGET.part" manifest.json db.dump.enc journal.enc
chmod 600 "$TARGET.part"
mv "$TARGET.part" "$TARGET"

if [ "$KEEP" -gt 0 ]; then
  mapfile -t OLD < <(find "$DIR" -maxdepth 1 -name "$PROJECT-*.hrbak" -type f | sort -r | tail -n +"$((KEEP + 1))")
  for f in "${OLD[@]+"${OLD[@]}"}"; do rm -f -- "$f"; info "Alte Sicherung entfernt: $(basename "$f")"; done
fi

END=$(date +%s)
echo
echo "Sicherung erstellt: $TARGET"
echo "  Version $APP_VERSION, Datenbankstand $REVISION, Größe $(du -h "$TARGET" | cut -f1), Dauer $(human_duration $((END - START)))"
echo "  Ohne secrets/backup_key ist die Sicherung nicht lesbar. Schlüssel getrennt aufbewahren."
