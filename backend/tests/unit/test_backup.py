"""Verschlüsselte Datensicherung (TA-B06) und Löschjournal-Werkzeuge der Kommandozeile."""

import base64
import io
import json
import os
import subprocess
import sys

import pytest

from app import cli
from app.services import backup_crypto as bc

KEY = bytes(range(32))


def _enc(data: bytes, key: bytes = KEY) -> bytes:
    out = io.BytesIO()
    bc.encrypt_stream(io.BytesIO(data), out, key)
    return out.getvalue()


def _dec(blob: bytes, key: bytes = KEY) -> bytes:
    out = io.BytesIO()
    bc.decrypt_stream(io.BytesIO(blob), out, key)
    return out.getvalue()


@pytest.mark.parametrize("size", [0, 1, bc.CHUNK - 1, bc.CHUNK, bc.CHUNK + 1, 2 * bc.CHUNK, 2 * bc.CHUNK + 17])
def test_roundtrip_sizes(size: int) -> None:
    data = os.urandom(size)
    blob = _enc(data)
    assert blob.startswith(bc.MAGIC)
    if size >= 64:  # kürzere Zufallsdaten können zufällig im Chiffrat vorkommen
        assert data[:64] not in blob
    assert _dec(blob) == data
    assert bc.decrypt_stream(io.BytesIO(blob), None, KEY) == size


def test_each_file_has_its_own_salt() -> None:
    a, b = _enc(b"gleich"), _enc(b"gleich")
    assert a != b
    assert _dec(a) == _dec(b) == b"gleich"


def test_wrong_key_is_rejected() -> None:
    blob = _enc(b"Vorsorgekartei (fiktiv)")
    with pytest.raises(bc.BackupCryptoError, match="anderen Sicherungsschlüssel"):
        _dec(blob, bytes(32))


def test_tampering_is_detected() -> None:
    blob = bytearray(_enc(os.urandom(5000)))
    blob[len(blob) // 2] ^= 0x01
    with pytest.raises(bc.BackupCryptoError):
        _dec(bytes(blob))


def test_truncation_is_detected_even_at_block_boundary() -> None:
    data = os.urandom(2 * bc.CHUNK + 10)
    blob = _enc(data)
    first_block_end = len(bc.MAGIC) + bc.SALT_LEN + 4 + bc.CHUNK + bc.TAG_LEN
    for cut in (first_block_end, len(blob) - 1, len(blob) - 20, 10):
        with pytest.raises(bc.BackupCryptoError):
            _dec(blob[:cut])


def test_appended_data_and_reordered_blocks_are_detected() -> None:
    blob = _enc(os.urandom(3 * bc.CHUNK))
    with pytest.raises(bc.BackupCryptoError, match="nach dem Ende"):
        _dec(blob + b"x")
    head = len(bc.MAGIC) + bc.SALT_LEN
    size = 4 + bc.CHUNK + bc.TAG_LEN
    b1, b2 = blob[head : head + size], blob[head + size : head + 2 * size]
    with pytest.raises(bc.BackupCryptoError):
        _dec(blob[:head] + b2 + b1 + blob[head + 2 * size :])


def test_not_a_backup_file() -> None:
    with pytest.raises(bc.BackupCryptoError, match="Kennung"):
        _dec(b"PGDMP\x01\x0e\x00" + bytes(40))


def test_load_key_formats(tmp_path) -> None:  # type: ignore[no-untyped-def]
    p = tmp_path / "k"
    p.write_text(base64.b64encode(KEY).decode() + "\n")
    assert bc.load_key(p) == KEY
    p.write_text(KEY.hex())
    assert bc.load_key(p) == KEY
    p.write_text("zu kurz")
    with pytest.raises(bc.BackupCryptoError, match="Format"):
        bc.load_key(p)
    with pytest.raises(bc.BackupCryptoError, match="nicht lesbar"):
        bc.load_key(tmp_path / "fehlt")


def test_merge_journal_never_removes_entries() -> None:
    current = [{"employee_id": "a", "deleted_at": "2026-01-01"}, {"employee_id": "b", "deleted_at": "2026-02-01"}]
    incoming = [{"employee_id": "b", "deleted_at": "x"}, {"employee_id": "c", "deleted_at": "2025-12-01"}, {}]
    merged = bc.merge_journal(current, incoming)
    assert [e["employee_id"] for e in merged] == ["a", "b", "c"]
    assert merged[1]["deleted_at"] == "2026-02-01"
    assert bc.merge_journal(current, []) == current


def _run_cli(args: list[str], stdin: bytes, env: dict[str, str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603 - fester Aufruf des eigenen Moduls im Test
        [sys.executable, "-c", "from app.cli import main; raise SystemExit(main())", *args],
        input=stdin,
        capture_output=True,
        env={**os.environ, **env},
        check=False,
    )


def test_cli_encrypt_decrypt_and_journal(tmp_path) -> None:  # type: ignore[no-untyped-def]
    key = tmp_path / "backup_key"
    key.write_text(base64.b64encode(os.urandom(32)).decode())
    src = tmp_path / "quelle"
    dst = tmp_path / "ziel"
    src.mkdir()
    lines = [{"employee_id": f"00000000-0000-0000-0000-00000000000{i}", "deleted_at": "2026-12-01"} for i in (1, 2)]
    (src / cli.JOURNAL_FILE).write_text("".join(json.dumps(x) + "\n" for x in lines))
    k = ["--key-file", str(key)]

    payload = os.urandom(300_000)
    enc = _run_cli(["backup-encrypt", *k], payload, {})
    assert enc.returncode == 0, enc.stderr
    assert _run_cli(["backup-decrypt", *k], enc.stdout, {}).stdout == payload
    ok = _run_cli(["backup-decrypt", "--verify-only", *k], enc.stdout, {})
    assert ok.returncode == 0 and ok.stdout == b"" and "Prüfung bestanden" in ok.stderr.decode()
    broken = _run_cli(["backup-decrypt", "--verify-only", *k], enc.stdout[:-5], {})
    assert broken.returncode == 2 and "unvollständig" in broken.stderr.decode()

    exported = _run_cli(["journal-export", *k, "--journal-dir", str(src)], b"", {})
    assert exported.returncode == 0, exported.stderr
    assert b"employee_id" not in exported.stdout
    # Ziel hat bereits einen eigenen, neueren Eintrag: der bleibt erhalten, die Sicherung ergänzt nur
    dst.mkdir()
    newer = {"employee_id": "00000000-0000-0000-0000-000000000009", "deleted_at": "2026-12-10"}
    (dst / cli.JOURNAL_FILE).write_text(json.dumps(newer) + "\n")
    imported = _run_cli(["journal-import", *k, "--journal-dir", str(dst)], exported.stdout, {})
    assert imported.returncode == 0, imported.stderr
    assert "1 vorhanden, 2 in der Sicherung, 2 ergänzt" in imported.stderr.decode()
    result = [json.loads(x) for x in (dst / cli.JOURNAL_FILE).read_text().splitlines()]
    assert [e["employee_id"][-1] for e in result] == ["9", "1", "2"]
    assert oct((dst / cli.JOURNAL_FILE).stat().st_mode & 0o777) == "0o600"
    again = _run_cli(["journal-import", *k, "--journal-dir", str(dst)], exported.stdout, {})
    assert "0 ergänzt" in again.stderr.decode()
    # leeres Journal (noch nie gelöscht) lässt sich sichern
    empty = _run_cli(["journal-export", *k, "--journal-dir", str(tmp_path / "leer")], b"", {})
    assert empty.returncode == 0 and "0 Einträge" in empty.stderr.decode()
