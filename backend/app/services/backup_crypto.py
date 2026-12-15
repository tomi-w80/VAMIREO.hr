"""Verschlüsselung der Datensicherung (TA-B06).

Datenstrom-Format „VHRBAK1“ (alle Zahlen big-endian):

    Kopf:   b"VHRBAK1\\n" (8 Byte) + Salz (16 Byte, zufällig je Datei)
    Blöcke: Länge (4 Byte) + AES-256-GCM-Chiffrat mit Prüfsumme (höchstens 1 MiB Klartext)

Der Dateischlüssel wird mit HKDF-SHA256 aus dem Sicherungsschlüssel und dem Salz abgeleitet, damit
jede Datei einen eigenen Schlüssel hat. Die Nonce ist der Blockzähler (11 Byte) plus ein Endkennzeichen
(1 Byte); der letzte Block trägt das Kennzeichen 1. Ein abgeschnittener, vertauschter oder veränderter
Datenstrom wird dadurch erkannt; die Entschlüsselung bricht mit `BackupCryptoError` ab.

Das Modul liest keine Anwendungseinstellungen und braucht weder Datenbank noch Master-Key.
"""

from __future__ import annotations

import base64
import binascii
import os
import struct
from pathlib import Path
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAGIC = b"VHRBAK1\n"
SALT_LEN = 16
CHUNK = 1024 * 1024
TAG_LEN = 16
INFO = b"vamireo-hr backup v1"
_LEN = struct.Struct(">I")


class BackupCryptoError(Exception):
    """Sicherungsdatei ungültig, beschädigt oder mit anderem Schlüssel erstellt."""


def load_key(path: Path) -> bytes:
    """Sicherungsschlüssel lesen: 32 Byte, Base64- oder Hex-kodiert (wie `generate-secrets.sh` erzeugt)."""
    try:
        raw = path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise BackupCryptoError(f"Sicherungsschlüssel nicht lesbar: {path}") from exc
    key: bytes | None = None
    try:
        key = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        key = None
    if key is None or len(key) != 32:
        try:
            key = bytes.fromhex(raw)
        except ValueError:
            key = None
    if key is None or len(key) != 32:
        raise BackupCryptoError("Sicherungsschlüssel hat nicht das erwartete Format (32 Byte, Base64 oder Hex).")
    return key


def _derive(key: bytes, salt: bytes) -> AESGCM:
    return AESGCM(HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=INFO).derive(key))


def _nonce(index: int, final: bool) -> bytes:
    if index >= 1 << 88:
        raise BackupCryptoError("Datenstrom zu groß.")
    return index.to_bytes(11, "big") + (b"\x01" if final else b"\x00")


def _read_exact(src: BinaryIO, size: int) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        part = src.read(size - len(buf))
        if not part:
            break
        buf.extend(part)
    return bytes(buf)


def encrypt_stream(src: BinaryIO, dst: BinaryIO, key: bytes) -> int:
    """Verschlüsselt `src` nach `dst`. Gibt die Klartextlänge zurück."""
    salt = os.urandom(SALT_LEN)
    header = MAGIC + salt
    aead = _derive(key, salt)
    dst.write(header)
    total = 0
    index = 0
    current = _read_exact(src, CHUNK)
    while True:
        following = _read_exact(src, CHUNK) if len(current) == CHUNK else b""
        final = not following
        ct = aead.encrypt(_nonce(index, final), current, header)
        dst.write(_LEN.pack(len(ct)))
        dst.write(ct)
        total += len(current)
        index += 1
        if final:
            break
        current = following
    dst.flush()
    return total


def decrypt_stream(src: BinaryIO, dst: BinaryIO | None, key: bytes) -> int:
    """Entschlüsselt und prüft `src`. Ohne `dst` wird nur geprüft. Gibt die Klartextlänge zurück."""
    header = _read_exact(src, len(MAGIC) + SALT_LEN)
    if len(header) != len(MAGIC) + SALT_LEN or not header.startswith(MAGIC):
        raise BackupCryptoError("Keine VAMIREO.hr-Sicherungsdatei (Kennung fehlt).")
    aead = _derive(key, header[len(MAGIC) :])
    total = 0
    index = 0
    while True:
        raw_len = _read_exact(src, _LEN.size)
        if len(raw_len) != _LEN.size:
            raise BackupCryptoError("Sicherungsdatei ist unvollständig (Ende fehlt).")
        (length,) = _LEN.unpack(raw_len)
        if length < TAG_LEN or length > CHUNK + TAG_LEN:
            raise BackupCryptoError("Sicherungsdatei ist beschädigt (ungültige Blocklänge).")
        ct = _read_exact(src, length)
        if len(ct) != length:
            raise BackupCryptoError("Sicherungsdatei ist unvollständig (Block abgeschnitten).")
        final = length < CHUNK + TAG_LEN
        plain = None
        for flag in (final, not final):
            try:
                plain = aead.decrypt(_nonce(index, flag), ct, header)
                final = flag
                break
            except InvalidTag:
                continue
        if plain is None:
            raise BackupCryptoError(
                "Sicherungsdatei ist beschädigt oder wurde mit einem anderen Sicherungsschlüssel erstellt."
            )
        if dst is not None:
            dst.write(plain)
        total += len(plain)
        index += 1
        if final:
            if src.read(1):
                raise BackupCryptoError("Sicherungsdatei enthält Daten nach dem Ende.")
            break
    if dst is not None:
        dst.flush()
    return total


def merge_journal(current: list[dict], incoming: list[dict]) -> list[dict]:
    """Vereinigt zwei Löschjournale; nichts wird entfernt. Reihenfolge: vorhandene Einträge zuerst."""
    seen = {str(e.get("employee_id")) for e in current}
    merged = list(current)
    for entry in incoming:
        emp = str(entry.get("employee_id"))
        if emp and emp != "None" and emp not in seen:
            merged.append(entry)
            seen.add(emp)
    return merged
