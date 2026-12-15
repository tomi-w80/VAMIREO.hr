"""Kommandozeile für Betrieb und Ersteinrichtung.

hr-cli create-admin --username admin --first-name … --last-name …   (Passwort über Eingabe/STDIN)
hr-cli verify-audit
hr-cli seed-demo         (nur development/test; ausschließlich fiktive Daten)
hr-cli run-retention     (Löschroutine nach freigegebenen Fristen sofort ausführen)
hr-cli reapply-deletions (nach Wiederherstellung: Löschungen aus dem Löschjournal erneut anwenden)
hr-cli purge-audit-log   (Audit-Einträge älter als die Aufbewahrungsfrist entfernen; Eigentümerrolle)
hr-cli backup-encrypt | backup-decrypt | journal-export | journal-import
                         (Werkzeuge für scripts/backup.sh und scripts/restore.sh; Datenstrom über STDIN/STDOUT)
"""

import argparse
import getpass
import json
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select

from app.authn import passwords
from app.core.config import get_settings
from app.core.time import utcnow
from app.db.session import get_sessionmaker
from app.models import Role, User, UserRoleAssignment
from app.services import audit
from app.services.admin_guard import admin_capable_local_users


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    first = getpass.getpass("Passwort: ")
    if first != getpass.getpass("Passwort wiederholen: "):
        raise SystemExit("Die Passwörter stimmen nicht überein.")
    return first


def create_admin(args: argparse.Namespace) -> int:
    with get_sessionmaker()() as db:
        if admin_capable_local_users(db) and not args.force:
            print(
                "Es existiert bereits ein aktives Administratorkonto. Weitere Konten bitte über die Oberfläche anlegen."
            )
            return 1
        if db.execute(select(User.id).where(User.username == args.username)).first():
            print("Dieser Benutzername ist bereits vergeben.")
            return 1
        password = _read_password(args.password_stdin)
        problems = passwords.policy_violations(password, args.username)
        if problems:
            print("Passwort entspricht nicht der Richtlinie: " + " ".join(problems))
            return 1
        role = db.execute(select(Role).where(Role.key == "administrator")).scalar_one()
        user = User(
            account_type="local",
            username=args.username,
            first_name=args.first_name,
            last_name=args.last_name,
            email=args.email,
            is_active=True,
            password_hash=passwords.hash_password(password),
            must_change_password=False,
            password_changed_at=utcnow(),
        )
        db.add(user)
        db.flush()
        db.add(UserRoleAssignment(user_id=user.id, role_id=role.id, scope_type="global", reason="Ersteinrichtung"))
        audit.record(
            db,
            "user.created",
            audit.SYSTEM,
            object_type="user",
            object_id=user.id,
            details={"account_type": "local", "via": "cli", "role": "administrator"},
            system=True,
        )
        db.commit()
    print(
        f"Administratorkonto '{args.username}' angelegt. "
        "Bei der ersten Anmeldung wird die Zwei-Faktor-Anmeldung eingerichtet."
    )
    print("Hinweis: Administratoren erhalten keine fachlichen Rechte. Fachrollen bitte gesondert vergeben.")
    return 0


def verify_audit(_: argparse.Namespace) -> int:
    with get_sessionmaker()() as db:
        ok, checked, broken = audit.verify_chain(db)
    if ok:
        print(f"Audit-Protokoll unverändert ({checked} Einträge geprüft).")
        return 0
    print(f"Audit-Protokoll: Kette ab Eintrag {broken} unterbrochen ({checked} Einträge geprüft).")
    return 2


def seed_demo(_: argparse.Namespace) -> int:
    if get_settings().environment == "production":
        print("Demodaten sind in der Produktionsumgebung nicht zulässig.")
        return 1
    from app.services.demo import seed

    with get_sessionmaker()() as db:
        summary = seed(db)
    for line in summary:
        print(line)
    return 0


def recompute(_: argparse.Namespace) -> int:
    """Vorsorgefälle aller Beschäftigten mit den Profilzuordnungen abgleichen und Fristen neu berechnen."""
    from app.services import cases

    with get_sessionmaker()() as db:
        result = cases.sync_all(db, audit.SYSTEM)
        db.commit()
    print(
        "Neuberechnung: {employees} Beschäftigte, {created} Fälle neu, {updated} geändert, "
        "{ended} beendet, {subsequent} nachgehend.".format(**result)
    )
    return 0


def purge_audit_log(args: argparse.Namespace) -> int:
    """Entfernt Audit-Einträge älter als die Aufbewahrungsfrist (SI-02). Die Laufzeitrolle darf das nicht;
    das Kommando nutzt die Eigentümerrolle der Datenbank (wie die Migration)."""
    from datetime import timedelta

    from sqlalchemy import create_engine, delete, func, text
    from sqlalchemy.orm import Session

    from app.models import AuditEntry
    from app.services.settings import get_system_settings

    s = get_settings()
    engine = create_engine(s.migration_database_url, pool_pre_ping=True)
    with Session(engine) as db:
        months = get_system_settings(db).audit_retention_months
        cutoff = utcnow() - timedelta(days=round(months * 30.44))
        count = db.execute(
            select(func.count()).select_from(AuditEntry).where(AuditEntry.occurred_at < cutoff)
        ).scalar_one()
        if args.dry_run:
            print(f"{count} Audit-Einträge älter als {months} Monate (keine Änderung).")
            return 0
        # Der Schutz-Trigger lässt Löschungen nur im Wartungsmodus dieser Transaktion zu (Migration 0001).
        db.execute(text("SET LOCAL hr.audit_maintenance = 'on'"))
        db.execute(delete(AuditEntry).where(AuditEntry.occurred_at < cutoff))
        db.execute(text("SET LOCAL hr.audit_maintenance = 'off'"))
        audit.record(db, "audit.purged", audit.SYSTEM, details={"removed": count, "months": months}, system=True)
        db.commit()
    engine.dispose()
    print(f"{count} Audit-Einträge älter als {months} Monate entfernt.")
    return 0


def run_retention(_: argparse.Namespace) -> int:
    """Löschroutine nach den freigegebenen Fristen sofort ausführen (sonst täglich 03:37 Uhr)."""
    from app.services import retention

    with get_sessionmaker()() as db:
        result = retention.run_daily(db)
        due = retention.due_reviews(db)
    print(
        "Löschroutine: {schreiben} Schreiben-Inhalte, {versandnachweise} Schreiben mit Versandnachweis, "
        "{bescheinigungen} Bescheinigungsdateien, {importprotokolle} Importprotokolle entfernt.".format(**result)
    )
    print(f"Löschprüfung der Vorsorgekartei fällig für {due} ausgeschiedene Person(en) (Ausführung in der Anwendung).")
    return 0


def reapply_deletions(_: argparse.Namespace) -> int:
    """Nach einer Wiederherstellung aus der Datensicherung: Löschungen aus dem Löschjournal erneut anwenden."""
    from app.services import retention

    with get_sessionmaker()() as db:
        count = retention.reapply_journal(db)
    print(f"{count} Löschung(en) aus dem Löschjournal erneut angewendet.")
    return 0


DEFAULT_BACKUP_KEY = "/run/secrets/hr_backup_key"
JOURNAL_FILE = "deletion-journal.jsonl"


def _journal_dir(args: argparse.Namespace) -> Path:
    return Path(args.journal_dir or os.environ.get("HR_DELETION_JOURNAL_DIR") or "/data/journal")


def _parse_journal(text: str) -> list[dict]:
    entries = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        try:
            item = json.loads(raw)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("employee_id"):
            entries.append(item)
    return entries


def _crypto_errors(func: Callable[[argparse.Namespace], int]) -> Callable[[argparse.Namespace], int]:
    def wrapper(args: argparse.Namespace) -> int:
        from app.services.backup_crypto import BackupCryptoError

        try:
            return func(args)
        except BackupCryptoError as exc:
            print(f"FEHLER: {exc}", file=sys.stderr)
            return 2

    return wrapper


@_crypto_errors
def backup_encrypt(args: argparse.Namespace) -> int:
    """STDIN verschlüsselt nach STDOUT schreiben (Sicherungsschlüssel aus dem Docker-Secret)."""
    from app.services import backup_crypto

    key = backup_crypto.load_key(Path(args.key_file))
    backup_crypto.encrypt_stream(sys.stdin.buffer, sys.stdout.buffer, key)
    return 0


@_crypto_errors
def backup_decrypt(args: argparse.Namespace) -> int:
    """STDIN entschlüsseln und prüfen; Klartext nach STDOUT (mit --verify-only nur prüfen)."""
    from app.services import backup_crypto

    key = backup_crypto.load_key(Path(args.key_file))
    size = backup_crypto.decrypt_stream(sys.stdin.buffer, None if args.verify_only else sys.stdout.buffer, key)
    if args.verify_only:
        print(f"Prüfung bestanden ({size} Byte Inhalt).", file=sys.stderr)
    return 0


@_crypto_errors
def journal_export(args: argparse.Namespace) -> int:
    """Löschjournal verschlüsselt nach STDOUT (Teil der Datensicherung)."""
    import io

    from app.services import backup_crypto

    key = backup_crypto.load_key(Path(args.key_file))
    path = _journal_dir(args) / JOURNAL_FILE
    data = path.read_bytes() if path.exists() else b""
    backup_crypto.encrypt_stream(io.BytesIO(data), sys.stdout.buffer, key)
    print(f"Löschjournal gesichert ({len(_parse_journal(data.decode('utf-8')))} Einträge).", file=sys.stderr)
    return 0


@_crypto_errors
def journal_import(args: argparse.Namespace) -> int:
    """Verschlüsseltes Löschjournal von STDIN mit dem vorhandenen vereinigen. Es wird nichts entfernt."""
    import io

    from app.services import backup_crypto

    key = backup_crypto.load_key(Path(args.key_file))
    buf = io.BytesIO()
    backup_crypto.decrypt_stream(sys.stdin.buffer, buf, key)
    incoming = _parse_journal(buf.getvalue().decode("utf-8"))
    directory = _journal_dir(args)
    path = directory / JOURNAL_FILE
    current = _parse_journal(path.read_text(encoding="utf-8")) if path.exists() else []
    merged = backup_crypto.merge_journal(current, incoming)
    added = len(merged) - len(current)
    if added:
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".journal-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                for entry in merged:
                    fh.write(json.dumps(entry, separators=(",", ":")) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.chmod(tmp, 0o600)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
    print(
        f"Löschjournal: {len(current)} vorhanden, {len(incoming)} in der Sicherung, {added} ergänzt.",
        file=sys.stderr,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="hr-cli", description="VAMIREO.hr – Betriebskommandos")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create-admin", help="Erstes lokales Administratorkonto anlegen")
    p.add_argument("--username", required=True)
    p.add_argument("--first-name", required=True)
    p.add_argument("--last-name", required=True)
    p.add_argument("--email")
    p.add_argument("--password-stdin", action="store_true", help="Passwort aus der ersten Zeile von STDIN lesen")
    p.add_argument("--force", action="store_true", help="Auch anlegen, wenn bereits ein Administrator existiert")
    p.set_defaults(func=create_admin)
    sub.add_parser("verify-audit", help="Hash-Kette des Audit-Protokolls prüfen").set_defaults(func=verify_audit)
    sub.add_parser("seed-demo", help="Fiktive Demodaten anlegen (nicht in Produktion)").set_defaults(func=seed_demo)
    sub.add_parser("recompute", help="Vorsorgefälle abgleichen und Fristen neu berechnen").set_defaults(func=recompute)
    p = sub.add_parser("purge-audit-log", help="Audit-Einträge nach Ablauf der Aufbewahrungsfrist entfernen")
    p.add_argument("--dry-run", action="store_true", help="Nur zählen, nichts löschen")
    p.set_defaults(func=purge_audit_log)
    sub.add_parser("run-retention", help="Löschroutine nach freigegebenen Fristen sofort ausführen").set_defaults(
        func=run_retention
    )
    sub.add_parser(
        "reapply-deletions", help="Nach Wiederherstellung: Löschungen aus dem Löschjournal erneut anwenden"
    ).set_defaults(func=reapply_deletions)
    for name, func, text in (
        ("backup-encrypt", backup_encrypt, "STDIN verschlüsselt nach STDOUT (Datensicherung)"),
        ("backup-decrypt", backup_decrypt, "Sicherungsdatei von STDIN prüfen und entschlüsseln"),
        ("journal-export", journal_export, "Löschjournal verschlüsselt nach STDOUT"),
        ("journal-import", journal_import, "Löschjournal aus der Sicherung ergänzen (nichts wird entfernt)"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("--key-file", default=DEFAULT_BACKUP_KEY, help="Sicherungsschlüssel (Standard: Docker-Secret)")
        if name.startswith("journal"):
            p.add_argument("--journal-dir", help="Verzeichnis des Löschjournals (Standard: /data/journal)")
        if name == "backup-decrypt":
            p.add_argument("--verify-only", action="store_true", help="Nur prüfen, nichts ausgeben")
        p.set_defaults(func=func)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
