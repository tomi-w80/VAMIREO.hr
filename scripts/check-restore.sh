#!/usr/bin/env bash
# Wiederherstellungstest (TA-B06): Sicherung erstellen, zwei Schadensfälle wiederherstellen, Daten vergleichen,
# Dauer messen. Nur für Test- und Abnahmeumgebungen – der Test LÖSCHT eine Person und die Datenbank.
#
# Aufruf (Stack läuft, mit Testdaten):
#   scripts/check-restore.sh --yes [-f compose.yaml ...] [--env-file .env]
#
# Fall A – Datenbank beschädigt, Löschjournal erhalten:
#   Sicherung → danach wird eine Person gelöscht → Wiederherstellung auf den Sicherungsstand →
#   die Löschung muss aus dem Journal wiederholt werden (Person bleibt gelöscht).
# Fall B – Totalverlust (alle Volumes gelöscht, frische Installation):
#   Wiederherstellung derselben Sicherung → Datenbestand muss dem Sicherungsstand entsprechen.
# Verglichen wird ein Fingerabdruck aller Tabellen (Zeilenzahl und Inhalts-Prüfsumme). Ausgenommen sind
# Sitzungen, Anmeldeversuche, Audit- und Löschprotokoll, die durch Wiederherstellung und Anmeldung wachsen.
# Zusätzlich: manipulierte Sicherung muss abgewiesen werden.
set -euo pipefail
source "$(dirname "$0")/lib/common.sh"
parse_compose_args "$@"
set -- "${REST_ARGS[@]+"${REST_ARGS[@]}"}"
[ "${1:-}" = "--yes" ] || fail "Dieser Test löscht Daten. Nur in Testumgebungen und mit --yes aufrufen."

require_docker
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
EXCLUDE="'sessions','login_attempts','audit_log','deletion_log'"

fingerprint() {
  dc exec -T db psql -U hr_owner -d hr -tA -v ON_ERROR_STOP=1 <<SQL
SELECT string_agg(c.relname || '=' || (
         xpath('/row/f/text()', query_to_xml(format(
           'SELECT count(*) || '':'' || md5(coalesce(string_agg(t::text, ''|'' ORDER BY t::text), '''')) AS f FROM %I t',
           c.relname), false, true, '')))[1]::text, E'\n' ORDER BY c.relname)
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r' AND c.relname NOT IN ($EXCLUDE);
SQL
}
employees() { dc exec -T db psql -U hr_owner -d hr -tAc 'SELECT count(*) FROM employees' | tr -d '[:space:]'; }
journal_lines() { tool sh -c 'cat /data/journal/deletion-journal.jsonl 2>/dev/null | wc -l' | tr -d '[:space:]'; }
compare() {  # erwartet ist
  if ! diff -u "$1" "$2" > "$WORK/diff.txt"; then
    cat "$WORK/diff.txt" >&2
    fail "Datenbestand nach der Wiederherstellung weicht ab ($3)."
  fi
  ok "Datenbestand identisch ($3, $(wc -l < "$1") Tabellen verglichen)"
}
ok() { echo "ok  – $*"; }

info "Ausgangsstand"
# Konfigurationszeilen, die sonst beim ersten Zugriff (z. B. durch eine geplante Aufgabe) entstehen, vorab anlegen
dc exec -T backend python - <<'PY'
from app.db.session import get_sessionmaker
from app.services import ldap_config, smtp
with get_sessionmaker()() as db:
    ldap_config.get_config(db)
    smtp.get_config(db)
    db.commit()
PY
fingerprint > "$WORK/f_backup.txt"
E0="$(employees)"
J0="$(journal_lines)"
[ "$E0" -ge 2 ] || fail "Zu wenige Personen im Testbestand ($E0)."
echo "Personen: $E0, Löschjournal: $J0 Einträge"

info "Sicherung"
scripts/backup.sh --dir "$WORK/sicherungen" "${COMPOSE_ARGS[@]}"
BACKUP="$(find "$WORK/sicherungen" -name '*.hrbak' | head -n 1)"
[ -n "$BACKUP" ] || fail "Keine Sicherungsdatei erzeugt."
if tar -xOf "$BACKUP" db.dump.enc | head -c 4096 | grep -aq "employees"; then
  fail "Sicherung enthält Klartext."
fi
ok "Sicherung verschlüsselt ($(du -h "$BACKUP" | cut -f1))"

info "Manipulierte Sicherung muss abgewiesen werden"
mkdir -p "$WORK/kaputt"
tar -xf "$BACKUP" -C "$WORK/kaputt"
python3 - "$WORK/kaputt/db.dump.enc" <<'PY'
import sys
p = sys.argv[1]
b = bytearray(open(p, "rb").read())
b[len(b) // 2] ^= 0x01
open(p, "wb").write(b)
PY
# Prüfsumme im Manifest passend machen, damit die Entschlüsselung selbst die Manipulation erkennen muss
NEWSUM="$(sha256sum "$WORK/kaputt/db.dump.enc" | cut -d' ' -f1)"
python3 - "$WORK/kaputt/manifest.json" "$NEWSUM" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))
m["files"]["db.dump.enc"]["sha256"] = sys.argv[2]
json.dump(m, open(sys.argv[1], "w"), indent=2)
PY
tar -C "$WORK/kaputt" -cf "$WORK/kaputt.hrbak" manifest.json db.dump.enc journal.enc
if scripts/restore.sh "$WORK/kaputt.hrbak" --verify-only "${COMPOSE_ARGS[@]}" > "$WORK/kaputt.log" 2>&1; then
  fail "Manipulierte Sicherung wurde nicht erkannt."
fi
grep -q "beschädigt" "$WORK/kaputt.log" || { cat "$WORK/kaputt.log" >&2; fail "Unerwartete Meldung bei manipulierter Sicherung."; }
ok "Manipulation erkannt, nichts verändert"

info "Fall A: nach der Sicherung wird eine Person gelöscht"
dc exec -T backend python - <<'PY'
from sqlalchemy import select
from app.db.session import get_sessionmaker
from app.models import Employee
from app.services import audit, retention
with get_sessionmaker()() as db:
    emp = db.execute(select(Employee).order_by(Employee.personnel_number).limit(1)).scalar_one()
    retention.delete_employee(db, emp, kind="kartei", rule="Wiederherstellungstest", actor=audit.SYSTEM, system=True)
    db.commit()
PY
fingerprint > "$WORK/f_deleted.txt"
[ "$(employees)" -eq $((E0 - 1)) ] || fail "Testlöschung fehlgeschlagen."
[ "$(journal_lines)" -eq $((J0 + 1)) ] || fail "Testlöschung steht nicht im Löschjournal."
ok "Person gelöscht, Löschjournal $((J0 + 1)) Einträge"

info "Fall A: Wiederherstellung bei erhaltenem Löschjournal"
scripts/restore.sh "$BACKUP" --yes "${COMPOSE_ARGS[@]}" | tee "$WORK/restore_a.log"
[ "$(employees)" -eq $((E0 - 1)) ] || fail "Löschung wurde nach der Wiederherstellung nicht wiederholt."
compare "$WORK/f_deleted.txt" <(fingerprint) "Fall A, Löschung aus dem Journal wiederholt"

info "Fall B: Totalverlust – alle Volumes löschen, frisch starten"
dc down --volumes
dc up -d --no-build --wait --wait-timeout 900
[ "$(employees)" -eq 0 ] || fail "Frische Installation ist nicht leer."
scripts/restore.sh "$BACKUP" --yes "${COMPOSE_ARGS[@]}" | tee "$WORK/restore_b.log"
[ "$(employees)" -eq "$E0" ] || fail "Personenzahl nach Totalverlust-Wiederherstellung falsch."
[ "$(journal_lines)" -eq "$J0" ] || fail "Löschjournal aus der Sicherung nicht übernommen."
compare "$WORK/f_backup.txt" <(fingerprint) "Fall B, Stand der Sicherung"

curl -fsS "${HR_CHECK_URL:-http://127.0.0.1:${HR_HTTP_PORT:-8480}}/api/health/ready" > /dev/null \
  || fail "Anwendung nach der Wiederherstellung nicht bereit."
ok "Anwendung bereit"

echo
echo "Wiederherstellungstest bestanden."
grep -h "Dauer gesamt" "$WORK/restore_a.log" | sed 's/^ */  Fall A: /'
grep -h "Dauer gesamt" "$WORK/restore_b.log" | sed 's/^ */  Fall B: /'
