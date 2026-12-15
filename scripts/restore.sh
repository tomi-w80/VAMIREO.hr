#!/usr/bin/env bash
# Wiederherstellung von VAMIREO.hr aus einer verschlüsselten Sicherung (TA-B05, TA-B06).
#
# Aufruf:
#   scripts/restore.sh DATEI.hrbak [--verify-only] [--yes] [--skip-journal] [-f compose.yaml ...] [--env-file .env]
#
#   --verify-only   Sicherung nur prüfen (Prüfsummen, vollständige Entschlüsselung); nichts wird verändert
#   --yes           ohne Rückfrage (für automatisierte Wiederherstellungstests)
#   --skip-journal  Löschjournal der Sicherung nicht übernehmen (das vorhandene Journal gilt immer)
#
# Ablauf: prüfen → Anwendung anhalten → Datenbank ersetzen → alle Sitzungen beenden → Löschjournal
# ergänzen → Migration auf den Stand der installierten Version → Löschungen aus dem Journal erneut
# anwenden → Audit-Kette prüfen → Anwendung starten. Die Dauer wird gemessen und ausgegeben.
set -euo pipefail
source "$(dirname "$0")/lib/common.sh"
parse_compose_args "$@"
set -- "${REST_ARGS[@]+"${REST_ARGS[@]}"}"

FILE=""
VERIFY_ONLY=0
YES=0
SKIP_JOURNAL=0
while [ $# -gt 0 ]; do
  case "$1" in
    --verify-only) VERIFY_ONLY=1; shift ;;
    --yes) YES=1; shift ;;
    --skip-journal) SKIP_JOURNAL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) fail "Unbekannte Option: $1" ;;
    *) [ -z "$FILE" ] || fail "Nur eine Sicherungsdatei angeben."; FILE="$1"; shift ;;
  esac
done
[ -n "$FILE" ] || fail "Sicherungsdatei fehlt. Aufruf: scripts/restore.sh DATEI.hrbak"
case "$FILE" in /*) ;; *) FILE="$OLDPWD/$FILE" ;; esac
[ -f "$FILE" ] || fail "Datei nicht gefunden: $FILE"

require_docker
PROJECT="$(project_name)"
[ -n "$PROJECT" ] || fail "Compose-Konfiguration nicht lesbar."

START=$(date +%s)
umask 077
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

info "Sicherung prüfen"
tar -xf "$FILE" -C "$WORK" manifest.json db.dump.enc journal.enc 2>/dev/null \
  || fail "Keine gültige VAMIREO.hr-Sicherung (Archiv unvollständig)."
field() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" "$WORK/manifest.json" | head -n 1; }
grep -q '"format": "vamireo-hr-backup/1"' "$WORK/manifest.json" || fail "Unbekanntes Sicherungsformat."
B_VERSION="$(field app_version)"
B_REVISION="$(field db_revision)"
B_CREATED="$(field created_at)"
B_PROJECT="$(field project)"
for f in db.dump.enc journal.enc; do
  want="$(grep -A1 "\"$f\"" "$WORK/manifest.json" | sed -n 's/.*"sha256": *"\([0-9a-f]*\)".*/\1/p' | head -n 1)"
  have="$(sha256sum "$WORK/$f" | cut -d' ' -f1)"
  [ -n "$want" ] && [ "$want" = "$have" ] || fail "Prüfsumme von $f stimmt nicht. Die Sicherung ist beschädigt."
done
tool hr-cli backup-decrypt --verify-only < "$WORK/db.dump.enc"
tool hr-cli backup-decrypt --verify-only < "$WORK/journal.enc"
echo "Sicherung vom $B_CREATED (UTC), Projekt $B_PROJECT, Version $B_VERSION, Datenbankstand $B_REVISION: in Ordnung."

if [ "$VERIFY_ONLY" -eq 1 ]; then
  echo "Nur geprüft, nichts verändert ($(human_duration $(( $(date +%s) - START )))."
  exit 0
fi

APP_VERSION="$(tool cat /app/VERSION | tr -d '[:space:]')"
version_le "$B_VERSION" "$APP_VERSION" \
  || fail "Die Sicherung stammt von Version $B_VERSION, installiert ist $APP_VERSION. Zuerst auf mindestens $B_VERSION aktualisieren."
[ "$B_PROJECT" = "$PROJECT" ] || warn "Die Sicherung stammt aus Projekt \"$B_PROJECT\" und wird in \"$PROJECT\" eingespielt."

if [ "$YES" -ne 1 ]; then
  confirm_project "$PROJECT" "ACHTUNG: Die Datenbank von \"$PROJECT\" wird vollständig durch den Stand vom $B_CREATED (UTC) ersetzt.
Alle späteren Änderungen gehen verloren. Alle Benutzer werden abgemeldet."
fi

info "Anwendung anhalten"
dc up -d --wait db
dc stop proxy backend worker scheduler >/dev/null
T_DB=$(date +%s)

info "Datenbank ersetzen"
dc exec -T db psql -U hr_owner -d postgres -v ON_ERROR_STOP=1 -q <<'SQL'
DROP DATABASE IF EXISTS hr WITH (FORCE);
CREATE DATABASE hr OWNER hr_owner TEMPLATE template0 ENCODING 'UTF8';
SQL
dc exec -T db psql -U hr_owner -d hr -v ON_ERROR_STOP=1 -q <<'SQL'
REVOKE ALL ON DATABASE hr FROM PUBLIC;
GRANT CONNECT ON DATABASE hr TO hr_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
tool hr-cli backup-decrypt < "$WORK/db.dump.enc" \
  | dc exec -T db pg_restore -U hr_owner -d hr --exit-on-error --no-password
# Sitzungen aus dem Sicherungsstand dürfen nicht wieder gültig werden
dc exec -T db psql -U hr_owner -d hr -v ON_ERROR_STOP=1 -q -c 'DELETE FROM sessions'
T_DB_END=$(date +%s)

if [ "$SKIP_JOURNAL" -eq 1 ]; then
  info "Löschjournal der Sicherung nicht übernommen (--skip-journal)"
else
  info "Löschjournal ergänzen (vorhandene Einträge bleiben erhalten)"
  tool hr-cli journal-import < "$WORK/journal.enc"
fi

info "Migration und Start des Backends"
dc up -d --wait backend
info "Löschungen aus dem Löschjournal erneut anwenden"
dc exec -T backend hr-cli reapply-deletions
info "Audit-Kette prüfen"
AUDIT_OK=1
dc exec -T backend hr-cli verify-audit || AUDIT_OK=0
info "Anwendung starten"
dc up -d --wait

END=$(date +%s)
echo
echo "Wiederherstellung abgeschlossen: Stand vom $B_CREATED (UTC), Version $B_VERSION."
echo "  Dauer gesamt $(human_duration $((END - START))), davon Datenbank $(human_duration $((T_DB_END - T_DB)))."
echo "  Alle Benutzer wurden abgemeldet."
if [ "$AUDIT_OK" -ne 1 ]; then
  echo "WARNUNG: Die Prüfung der Audit-Kette ist fehlgeschlagen. Bitte die Ausgabe oben prüfen." >&2
  exit 3
fi
