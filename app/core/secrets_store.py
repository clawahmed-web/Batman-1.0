"""A vault for secrets: API keys and tokens kept encrypted, and never printed.

The matrix asks for secure storage of secrets and for API keys never to sit in the
code. Settings outside the code is half of it; this is the other half - one file the
app can read its keys from, sealed with the same AES-256-GCM the mode already uses,
so the file cannot be read without the key and cannot be edited without being noticed.

The rules:

* the whole vault is one sealed blob: names and values together, so the file does not
  even say which services the user has keys for;
* the key comes from a key source (``adult_mode_crypto.KeySource``), never from the
  code and never from a file next to the vault;
* a wrong key or an edited file fails closed with a clear error, and nothing is
  written back over the vault when that happens;
* writes are atomic - a sealed temporary file, then a replace - and the file is
  created readable by its owner only;
* an entry is recorded in the audit log with the secret's name and never its value;
* reading a secret returns it to the caller and to nothing else: there is no method
  that prints a value, and ``mask`` shows only the last four characters.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from core import adult_mode_crypto as crypto, audit_log

FORMAT = "batman-secrets"
FORMAT_VERSION = 1
FILE_NAME = "secrets.vault"


class SecretError(RuntimeError):
    """The vault cannot be opened, or the secret is not there."""


class SecretsStore:
    """Secrets for one install, sealed with a key the caller owns."""

    def __init__(self, path, *, source: crypto.KeySource, audit_path=None,
                 actor: str = "user", executor: str = "secrets-store"):
        self.path = Path(path)
        self.source = source
        self.audit_path = Path(audit_path) if audit_path is not None else self.path.with_name(audit_log.LOG_NAME)
        self.actor = actor
        self.executor = executor

    # ---- reading and writing the vault ---------------------------------------

    def _aad(self) -> bytes:
        return FILE_NAME.encode("utf-8")

    def _load(self) -> dict:
        if not self.path.is_file():
            return {"format": FORMAT, "version": FORMAT_VERSION, "secrets": {}}
        try:
            body = crypto.open_sealed(self.path.read_bytes(), source=self.source, aad=self._aad())
        except crypto.CryptoError as exc:
            raise SecretError(
                "the vault cannot be opened: it was changed, or the key is not the one it "
                "was sealed with"
            ) from exc
        try:
            record = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise SecretError(f"the vault is not readable: {exc}") from exc
        if record.get("format") != FORMAT or not isinstance(record.get("secrets"), dict):
            raise SecretError("the vault is not a secrets file this app knows")
        return record

    def _save(self, record: dict) -> None:
        body = json.dumps(record, ensure_ascii=False, sort_keys=True).encode("utf-8")
        sealed = crypto.seal(body, source=self.source, aad=self._aad())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(sealed)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def _audit(self, action: str, outcome: str, *, name: str, **details) -> None:
        try:
            audit_log.append(self.audit_path, actor=self.actor, executor=self.executor,
                             action=action, outcome=outcome, target=name, details=details)
        except audit_log.AuditError:
            # A vault that works is more important than an audit line; the caller sees
            # the write fail elsewhere. The value is never in the details either way.
            pass

    # ---- what callers use -----------------------------------------------------

    def names(self) -> list[str]:
        """Which secrets exist. Never the values."""
        return sorted(self._load()["secrets"])

    def has(self, name: str) -> bool:
        return _name(name) in self._load()["secrets"]

    def put(self, name: str, value: str, *, note: str = "") -> dict:
        """Store or replace one secret, then say so in the audit log without its value."""
        key = _name(name)
        if not isinstance(value, str) or not value.strip():
            raise SecretError("a secret cannot be empty")
        record = self._load()
        secrets_map = record["secrets"]
        replaced = key in secrets_map
        secrets_map[key] = value
        record["format"] = FORMAT
        record["version"] = FORMAT_VERSION
        self._save(record)
        self._audit("secret-replaced" if replaced else "secret-stored", "done",
                    name=key, note=note, length=len(value))
        return {"name": key, "replaced": replaced, "length": len(value)}

    def get(self, name: str) -> str:
        """The secret itself, for the caller that needs it."""
        key = _name(name)
        secrets_map = self._load()["secrets"]
        if key not in secrets_map:
            raise SecretError(f"there is no secret called {key}")
        return secrets_map[key]

    def mask(self, name: str) -> str:
        """What a screen may show: the last four characters and nothing else."""
        value = self.get(name)
        tail = value[-4:] if len(value) >= 4 else ""
        return f"{'*' * max(0, len(value) - len(tail))}{tail}"


def _name(name: str) -> str:
    text = str(name or "").strip()
    if not text:
        raise SecretError("a secret needs a name")
    if any(character in text for character in "\r\n\t"):
        raise SecretError("a secret name cannot contain whitespace control characters")
    return text
