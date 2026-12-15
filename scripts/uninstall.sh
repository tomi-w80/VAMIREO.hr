#!/usr/bin/env bash
# Deinstallation von VAMIREO.hr (TA-B05).
#
# Aufruf (im Projektverzeichnis):
#   scripts/uninstall.sh [--purge] [--yes] [-f compose.yaml ...] [--env-file .env]
#
#   ohne Option  Container und Netze entfernen; Daten (Volumes), Images, Secrets und Sicherungen bleiben.
#                Ein erneutes "docker compose up -d" setzt den Betrieb mit allen Daten fort.
#   --purge      zusätzlich alle Volumes (Datenbank, Löschjournal, Virensignaturen) löschen.
#                Unwiderruflich. Fragt den Projektnamen ab.
#   --yes        ohne Rückfrage (nur zusammen mit --purge sinnvoll)
#
# Secrets-Verzeichnis und Sicherungen werden nie gelöscht; das bleibt eine bewusste Handlung
# (Hinweis am Ende). Vor --purge wird eine letzte Sicherung empfohlen: scripts/backup.sh
set -euo pipefail
source "$(dirname "$0")/lib/common.sh"
parse_compose_args "$@"
set -- "${REST_ARGS[@]+"${REST_ARGS[@]}"}"

PURGE=0
YES=0
while [ $# -gt 0 ]; do
  case "$1" in
    --purge) PURGE=1; shift ;;
    --yes) YES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) fail "Unbekannte Option: $1" ;;
  esac
done

require_docker
PROJECT="$(project_name)"
[ -n "$PROJECT" ] || fail "Compose-Konfiguration nicht lesbar."

if [ "$PURGE" -eq 1 ]; then
  if [ "$YES" -ne 1 ]; then
    confirm_project "$PROJECT" "ACHTUNG: Alle Daten von \"$PROJECT\" (Datenbank, Löschjournal) werden unwiderruflich gelöscht.
Gibt es eine aktuelle Sicherung und liegt secrets/backup_key getrennt vor?"
  fi
  info "Container, Netze und Volumes entfernen"
  dc --profile tools down --volumes --remove-orphans
else
  info "Container und Netze entfernen (Daten bleiben erhalten)"
  dc --profile tools down --remove-orphans
fi

echo
echo "VAMIREO.hr ($PROJECT) ist entfernt."
if [ "$PURGE" -eq 1 ]; then
  echo "  Datenbank und Löschjournal sind gelöscht."
else
  echo "  Volumes ${PROJECT}_db_data und ${PROJECT}_deletion_journal sind erhalten."
fi
echo "  Nicht gelöscht: das Secrets-Verzeichnis, die Sicherungen (backups/) und die Images."
echo "  Images entfernen: docker image rm vamireo-hr-backend:$(tr -d '[:space:]' < VERSION) vamireo-hr-proxy:$(tr -d '[:space:]' < VERSION)"
echo "  Diese bitte nach den Löschfristen des Verantwortlichen von Hand entfernen."
