#!/usr/bin/env bash
# Update von VAMIREO.hr auf den Stand des Repositorys (TA-B05).
#
# Aufruf (im Projektverzeichnis):
#   scripts/update.sh [--git-pull] [--no-backup] [-f compose.yaml ...] [--env-file .env]
#
#   --git-pull    vorher "git pull --ff-only" im Projektverzeichnis ausführen
#   --no-build    Images nicht bauen (bereits vorhanden, z. B. aus einer eigenen Registry)
#   --no-backup   keine Sicherung vor dem Update (nicht empfohlen)
#
# Schritte: fehlende Secrets ergänzen → Images bauen → Sicherung des laufenden Stands
# (scripts/backup.sh) → Dienste neu starten. Die Datenbankmigration läuft dabei automatisch (Dienst migrate);
# schlägt sie fehl, starten Backend, Worker und Scheduler nicht und der alte Stand bleibt in der
# Datenbank erhalten. Zurück auf die alte Version: alten Stand auschecken, Images bauen und die
# Sicherung mit scripts/restore.sh einspielen.
set -euo pipefail
source "$(dirname "$0")/lib/common.sh"
parse_compose_args "$@"
set -- "${REST_ARGS[@]+"${REST_ARGS[@]}"}"

PULL=0
BACKUP=1
BUILD=1
while [ $# -gt 0 ]; do
  case "$1" in
    --git-pull) PULL=1; shift ;;
    --no-backup) BACKUP=0; shift ;;
    --no-build) BUILD=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) fail "Unbekannte Option: $1" ;;
  esac
done

require_docker
START=$(date +%s)
ENV_FILE=".env"
for ((i = 0; i < ${#COMPOSE_ARGS[@]}; i++)); do
  [ "${COMPOSE_ARGS[$i]}" = "--env-file" ] && ENV_FILE="${COMPOSE_ARGS[$((i + 1))]}"
done
[ -f "$ENV_FILE" ] || fail "$ENV_FILE fehlt. Für eine Erstinstallation scripts/install.sh verwenden."

OLD="$(sed -n 's/^HR_VERSION=//p' "$ENV_FILE" | tail -n 1)"
if [ "$PULL" -eq 1 ]; then
  info "Neuen Stand holen (git pull --ff-only)"
  git pull --ff-only
fi
NEW="$(tr -d '[:space:]' < VERSION)"
if [ -n "$OLD" ] && ! version_le "$OLD" "$NEW"; then
  fail "Der Stand im Repository ($NEW) ist älter als die installierte Version ($OLD). Ein Downgrade geht nur über scripts/restore.sh."
fi

info "Fehlende Secrets ergänzen (vorhandene bleiben unverändert)"
SECRETS_DIR="$(sed -n 's/^HR_SECRETS_DIR=//p' "$ENV_FILE" | tail -n 1)"
SECRETS_DIR="${SECRETS_DIR:-./secrets}"
case "$SECRETS_DIR" in /*) ;; *) SECRETS_DIR="$ROOT/${SECRETS_DIR#./}" ;; esac
scripts/generate-secrets.sh "$SECRETS_DIR" | grep -v '^$' | grep -v '^vorhanden' || true

sed -i "s/^HR_VERSION=.*/HR_VERSION=$NEW/" "$ENV_FILE"
info "Images bauen (Version $NEW; die laufenden Dienste bleiben dabei unverändert)"
if [ "$BUILD" -eq 1 ]; then dc build; else echo "übersprungen (--no-build)"; fi
# Sicherung erst nach dem Bauen: das Sicherungswerkzeug stammt aus dem neuen Image, die Daten aus dem
# noch laufenden alten Stand.
if [ "$BACKUP" -eq 1 ]; then
  service_running db \
    || fail "Die Datenbank läuft nicht; ohne laufenden Stack ist keine Sicherung möglich. Stack starten oder --no-backup angeben."
  info "Sicherung vor dem Update"
  scripts/backup.sh "${COMPOSE_ARGS[@]}"
else
  warn "Update ohne vorherige Sicherung (--no-backup)."
fi
info "Dienste neu starten (mit Datenbankmigration)"
dc up -d --no-build --wait --wait-timeout 900 --remove-orphans

END=$(date +%s)
echo
echo "Update abgeschlossen: ${OLD:-unbekannt} → $NEW in $(human_duration $((END - START)))."
echo "  Änderungen: CHANGELOG.md bzw. in der Anwendung unter sys → Info → Software-Info."
