"""Encryption at rest for the mode's files, with the key kept outside the code.

The key comes from a key source: on Windows the system's own protection (DPAPI)
wraps a random key, and the wrapped key sits in the mode's folder. No key is ever
written into the code or into a log. Files are sealed with AES-256-GCM, so a
tampered or swapped file is refused instead of read.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Protocol

from core import adult_mode_storage as storage

KEY_BYTES = 32
NONCE_BYTES = 12
KEY_FILE = "mode.key"


class CryptoError(RuntimeError):
    """The data cannot be sealed or opened."""


class KeySource(Protocol):
    """Where the 32-byte key comes from."""

    def get(self) -> bytes: ...

    def describe(self) -> str: ...


class InMemoryKeySource:
    """A key held in memory; used by tests and by a caller that owns its own key."""

    def __init__(self, key: bytes | None = None):
        self._key = bytes(key if key is not None else secrets.token_bytes(KEY_BYTES))

    def get(self) -> bytes:
        return self._key

    def describe(self) -> str:
        return "memory"


def _dpapi(protect: bool, data: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source = DataBlob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    target = DataBlob()
    crypt32 = ctypes.windll.crypt32
    call = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if protect:
        ok = call(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target))
    else:
        ok = call(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target))
    if not ok:
        raise CryptoError("The system key store refused the key")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(target.pbData)


class SystemKeySource:
    """A random key wrapped by the system's own key protection (Windows DPAPI)."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path is not None else storage.root() / "keys" / KEY_FILE

    def describe(self) -> str:
        return "system"

    def _available(self) -> bool:
        return os.name == "nt"

    def get(self) -> bytes:
        if not self._available():
            raise CryptoError("This machine has no system key store for the mode's key")
        if self.path.exists():
            return _dpapi(False, self.path.read_bytes())
        key = secrets.token_bytes(KEY_BYTES)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_dpapi(True, key))
            stream.flush()
            os.fsync(stream.fileno())
        return key


def _aes(key: bytes):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except Exception as exc:  # the dependency is required for encryption at rest
        raise CryptoError("The encryption library is not available") from exc
    return AESGCM(key)


def seal(data: bytes, *, source: KeySource, aad: bytes = b"") -> bytes:
    """Seal data so that a changed file or a different key cannot open it."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise CryptoError("There is nothing to seal")
    key = source.get()
    if not isinstance(key, (bytes, bytearray)) or len(key) != KEY_BYTES:
        raise CryptoError("The key source did not give a 32-byte key")
    nonce = secrets.token_bytes(NONCE_BYTES)
    return nonce + _aes(bytes(key)).encrypt(nonce, bytes(data), aad or None)


def open_sealed(blob: bytes, *, source: KeySource, aad: bytes = b"") -> bytes:
    """Open sealed data, refusing anything that was changed after sealing."""
    if not isinstance(blob, (bytes, bytearray)) or len(blob) <= NONCE_BYTES:
        raise CryptoError("That sealed file is too short to be one")
    key = source.get()
    if not isinstance(key, (bytes, bytearray)) or len(key) != KEY_BYTES:
        raise CryptoError("The key source did not give a 32-byte key")
    nonce, payload = bytes(blob[:NONCE_BYTES]), bytes(blob[NONCE_BYTES:])
    try:
        return _aes(bytes(key)).decrypt(nonce, payload, aad or None)
    except Exception as exc:
        raise CryptoError("That file was changed or belongs to another key") from exc


def seal_file(path, *, source: KeySource, aad: bytes = b"") -> Path:
    """Seal a file in place, keeping the original in ``old`` rather than deleting it."""
    target = Path(path)
    original = target.read_bytes()
    sealed = seal(original, source=source, aad=aad or target.name.encode("utf-8"))
    keep = target.with_name(target.name + ".old")
    if not keep.exists():
        keep.write_bytes(original)
        try:
            os.chmod(keep, 0o600)
        except OSError:
            pass
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(sealed)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        # An existing file keeps its old mode, so the sealed copy is tightened here.
        os.chmod(target, 0o600)
    except OSError:
        pass
    return target
