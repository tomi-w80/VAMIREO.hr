# shellcheck shell=bash
# Gemeinsame Hilfen der Betriebsskripte (install, update, backup, restore, uninstall).
# Wird mit "source" eingebunden; erwartet "set -euo pipefail" im aufrufenden Skript.
#
# Compose-Argumente: -f DATEI (mehrfach) und --env-file DATEI werden an "docker compose" durchgereicht.
# Ohne -f gilt compose.yaml im Projektverzeichnis.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT" || exit 1

COMPOSE_ARGS=()
REST_ARGS=()

fail() { echo "FEHLER: $*" >&2; exit 1; }
info() { echo "==> $*"; }
warn() { echo "Hinweis: $*" >&2; }

# Trennt Compose-Argumente von den eigenen Optionen des Skripts (Ergebnis in REST_ARGS).
parse_compose_args() {
  while [ $# -gt 0 ]; do
    case "$1" in
      -f|--file|--env-file)
        [ $# -ge 2 ] || fail "$1 erwartet einen Dateinamen"
        COMPOSE_ARGS+=("$1" "$2"); shift 2 ;;
      *) REST_ARGS+=("$1"); shift ;;
    esac
  done
  local has_file=0 a
  for a in "${COMPOSE_ARGS[@]+"${COMPOSE_ARGS[@]}"}"; do
    case "$a" in -f|--file) has_file=1 ;; esac
  done
  [ "$has_file" -eq 1 ] || COMPOSE_ARGS=(-f compose.yaml "${COMPOSE_ARGS[@]+"${COMPOSE_ARGS[@]}"}")
}

dc() { docker compose "${COMPOSE_ARGS[@]}" "$@"; }

require_docker() {
  command -v docker >/dev/null 2>&1 || fail "Docker ist nicht installiert (Docker Engine 24 oder neuer erforderlich)."
  docker info >/dev/null 2>&1 || fail "Docker läuft nicht oder dieser Benutzer darf Docker nicht verwenden."
  docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 fehlt (Befehl \"docker compose\")."
}

project_name() {
  dc config --format json 2>/dev/null | sed -n 's/^ *"name": *"\([^"]*\)".*/\1/p' | head -n 1
}

service_running() {  # dienst
  dc ps --status running --services 2>/dev/null | grep -qx "$1"
}

# Werkzeugcontainer (Profil "tools"): ohne Netz, nur Sicherungsschlüssel und Löschjournal
tool() { dc run --rm --no-deps -T backup-tool "$@"; }

# Dauer in Sekunden als "M min S s"
human_duration() { local s=$1; if [ "$s" -ge 60 ]; then echo "$((s / 60)) min $((s % 60)) s"; else echo "$s s"; fi; }

# Versionsvergleich: 0 wenn $1 <= $2
version_le() { [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | head -n 1)" = "$1" ]; }

# Bestätigung durch Eingabe des Projektnamens (entfällt mit --yes)
confirm_project() {  # projektname text
  local answer
  echo "$2"
  [ -t 0 ] || fail "Keine Eingabe möglich. Zum Bestätigen ohne Rückfrage --yes angeben."
  read -r -p "Zum Fortfahren den Projektnamen \"$1\" eingeben: " answer
  [ "$answer" = "$1" ] || fail "Abgebrochen."
}

# Hilfe: Kommentarkopf des aufrufenden Skripts
usage() { sed -n '2,/^set /{/^#/s/^# \{0,1\}//p}' "$0"; }
