#!/usr/bin/env bash
# Erstinstallation von VAMIREO.hr mit Docker Compose (TA-B05).
#
# Aufruf (im Projektverzeichnis):
#   scripts/install.sh [--test] [--demo] [--bind ADRESSE] [--port PORT] [--admin BENUTZERNAME]
#                      [-f compose.yaml ...] [--env-file .env]
#
#   --test     Testinstallation ohne TLS: HR_ENVIRONMENT=test, Sitzungs-Cookie auch über HTTP,
#              Port im Netz erreichbar (0.0.0.0). Nie für den Produktivbetrieb.
#   --demo     fiktive Demodaten anlegen (nur zusammen mit --test)
#   --bind, --port   Adresse und Port der Veröffentlichung (Standard 127.0.0.1:8481, mit --test 0.0.0.0:8481)
#   --no-build Images nicht bauen (bereits vorhanden, z. B. aus einer eigenen Registry)
#   --admin    Benutzername des ersten Administrators (Standard: admin); Vor- und Nachname und
#              Passwort werden abgefragt
#
# Schritte: Voraussetzungen prüfen → Secrets erzeugen → .env anlegen → Images bauen → starten →
# ersten Administrator anlegen. Mehrfacher Aufruf ist unschädlich: Vorhandene Secrets und eine
# vorhandene .env werden nie überschrieben, ein vorhandener Administrator bleibt unverändert.
set -euo pipefail
source "$(dirname "$0")/lib/common.sh"
parse_compose_args "$@"
set -- "${REST_ARGS[@]+"${REST_ARGS[@]}"}"

TEST=0
DEMO=0
BIND=""
PORT=""
ADMIN="admin"
BUILD=1
while [ $# -gt 0 ]; do
  case "$1" in
    --test) TEST=1; shift ;;
    --demo) DEMO=1; shift ;;
    --bind) BIND="$2"; shift 2 ;;
    --port) PORT="$2"; shift 2 ;;
    --admin) ADMIN="$2"; shift 2 ;;
    --no-build) BUILD=0; shift ;;
    -h|--help) usage; exit 0 ;;
    *) fail "Unbekannte Option: $1" ;;
  esac
done
[ "$DEMO" -eq 0 ] || [ "$TEST" -eq 1 ] || fail "--demo ist nur zusammen mit --test zulässig."

info "Voraussetzungen prüfen"
require_docker
docker --version
docker compose version

ENV_FILE=".env"
for ((i = 0; i < ${#COMPOSE_ARGS[@]}; i++)); do
  [ "${COMPOSE_ARGS[$i]}" = "--env-file" ] && ENV_FILE="${COMPOSE_ARGS[$((i + 1))]}"
done

info "Konfiguration ($ENV_FILE)"
VERSION="$(tr -d '[:space:]' < VERSION)"
if [ -f "$ENV_FILE" ]; then
  echo "vorhanden: $ENV_FILE (unverändert)"
  [ -z "$BIND$PORT" ] && [ "$TEST" -eq 0 ] || warn "$ENV_FILE existiert bereits; --test/--bind/--port bitte dort von Hand setzen."
else
  [ "$TEST" -eq 1 ] && : "${BIND:=0.0.0.0}"
  sed -e "s/^HR_VERSION=.*/HR_VERSION=$VERSION/" \
      -e "s/^HR_HTTP_BIND=.*/HR_HTTP_BIND=${BIND:-127.0.0.1}/" \
      -e "s/^HR_HTTP_PORT=.*/HR_HTTP_PORT=${PORT:-8481}/" .env.example > "$ENV_FILE"
  if [ "$TEST" -eq 1 ]; then
    sed -i -e 's/^HR_ENVIRONMENT=.*/HR_ENVIRONMENT=test/' \
           -e 's/^HR_SESSION_COOKIE_SECURE=.*/HR_SESSION_COOKIE_SECURE=false/' "$ENV_FILE"
  fi
  echo "erzeugt:   $ENV_FILE"
fi
# Version der Images an den Stand des Repositorys angleichen
if grep -q '^HR_VERSION=' "$ENV_FILE"; then sed -i "s/^HR_VERSION=.*/HR_VERSION=$VERSION/" "$ENV_FILE"; fi
grep -q '^HR_ENVIRONMENT=test' "$ENV_FILE" && TEST=1

info "Secrets"
SECRETS_DIR="$(sed -n 's/^HR_SECRETS_DIR=//p' "$ENV_FILE" | tail -n 1)"
SECRETS_DIR="${SECRETS_DIR:-./secrets}"
case "$SECRETS_DIR" in /*) ;; *) SECRETS_DIR="$ROOT/${SECRETS_DIR#./}" ;; esac
scripts/generate-secrets.sh "$SECRETS_DIR"

# Port frei? (belegt z. B. durch eine andere VAMIREO-Anwendung; der eigene laufende Proxy zählt nicht)
PORT_CHECK="$(sed -n 's/^HR_HTTP_PORT=//p' "$ENV_FILE" | tail -n 1)"
PORT_CHECK="${PORT_CHECK:-8481}"
if ! service_running proxy && (exec 3<>"/dev/tcp/127.0.0.1/$PORT_CHECK") 2>/dev/null; then
  fail "Port $PORT_CHECK ist bereits belegt (z. B. durch eine andere VAMIREO-Anwendung). Bitte HR_HTTP_PORT in $ENV_FILE ändern oder bei der Erstinstallation --port angeben."
fi

info "Images bauen (Version $VERSION; dauert beim ersten Mal einige Minuten)"
if [ "$BUILD" -eq 1 ]; then dc build; else echo "übersprungen (--no-build)"; fi
info "Dienste starten (der Virenscanner braucht beim ersten Start bis zu 5 Minuten)"
dc up -d --no-build --wait --wait-timeout 900

info "Ersten Administrator anlegen"
if [ -t 0 ]; then
  read -r -p "Vorname des Administrators: " FIRST
  read -r -p "Nachname des Administrators: " LAST
  [ -n "$FIRST" ] && [ -n "$LAST" ] || fail "Vor- und Nachname sind erforderlich."
  dc exec backend hr-cli create-admin --username "$ADMIN" --first-name "$FIRST" --last-name "$LAST" \
    || warn "Kein neuer Administrator angelegt (siehe Meldung oben)."
else
  warn "Keine Eingabe möglich – Administrator bitte später anlegen:"
  echo "  docker compose exec backend hr-cli create-admin --username $ADMIN --first-name … --last-name …"
fi

if [ "$DEMO" -eq 1 ]; then
  info "Fiktive Demodaten anlegen"
  dc exec -T backend hr-cli seed-demo
fi

BIND_NOW="$(sed -n 's/^HR_HTTP_BIND=//p' "$ENV_FILE" | tail -n 1)"
PORT_NOW="$(sed -n 's/^HR_HTTP_PORT=//p' "$ENV_FILE" | tail -n 1)"
HOST="${BIND_NOW:-127.0.0.1}"
[ "$HOST" = "0.0.0.0" ] && HOST="$(hostname -f 2>/dev/null || hostname)"
echo
echo "VAMIREO.hr $VERSION läuft: http://$HOST:${PORT_NOW:-8481}/app/"
if [ "$TEST" -eq 1 ]; then
  echo "  TESTINSTALLATION ohne TLS – nicht für echte Beschäftigtendaten verwenden."
else
  echo "  Für den Betrieb einen Reverse-Proxy mit TLS davorschalten (docs/INSTALLATION.md §3.5)."
fi
echo "  Bitte secrets/master_key und secrets/backup_key getrennt vom Server aufbewahren."
echo "  Datensicherung: scripts/backup.sh  ·  Status: docker compose ps"
