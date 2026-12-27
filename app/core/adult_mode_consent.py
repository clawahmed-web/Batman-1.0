"""The user's recorded consent for one model, with what they were shown.

A model runs only after the user has seen its name, size, source and licence and
agreed. This module keeps that record: what was shown, when, and for which file
(by checksum, so a changed file needs a fresh agreement). It downloads nothing.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from core import adult_mode_storage as storage

CONSENT_FILE = "consent.json"


class ConsentError(RuntimeError):
    """The model cannot run without the user's agreement."""


@dataclass(frozen=True)
class ModelConsent:
    """What the user agreed to, kept as it was shown."""

    model_id: str
    sha256: str
    name: str
    size_bytes: int
    license: str
    source: str
    profile_id: str
    accepted_at: float

    def __post_init__(self):
        for field in ("model_id", "sha256", "name", "license", "source", "profile_id"):
            value = getattr(self, field)
            if not isinstance(value, str) or not value.strip():
                raise ConsentError(f"Consent needs the model's {field.replace('_', ' ')}")
        if not isinstance(self.size_bytes, int) or self.size_bytes <= 0:
            raise ConsentError("Consent needs the model's size")
        if not isinstance(self.accepted_at, (int, float)) or self.accepted_at <= 0:
            raise ConsentError("Consent needs the time it was given")


def consent_path() -> Path:
    return storage.root() / "models" / CONSENT_FILE


def _read() -> list[dict]:
    path = consent_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConsentError("The consent record is unreadable") from exc
    if not isinstance(data, dict) or not isinstance(data.get("consents"), list):
        raise ConsentError("The consent record is unreadable")
    return data["consents"]


def _write(rows: list[dict]) -> None:
    path = consent_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump({"version": 1, "consents": rows}, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def record(entry, *, profile_id: str, accepted: bool = True, now: float | None = None) -> ModelConsent:
    """Store the user's agreement to the model they were shown."""
    storage.require_unlocked("record consent for a model")
    if not accepted:
        raise ConsentError("Consent is only recorded when the user agrees")
    consent = ModelConsent(
        model_id=entry.id,
        sha256=entry.sha256,
        name=f"{entry.publisher} {entry.file_name}",
        size_bytes=entry.size_bytes,
        license=entry.license,
        source=f"{entry.publisher} {entry.revision}",
        profile_id=profile_id,
        accepted_at=float(now if now is not None else time.time()),
    )
    rows = [row for row in _read() if not (row.get("model_id") == consent.model_id
                                          and row.get("sha256") == consent.sha256)]
    rows.append(asdict(consent))
    _write(rows)
    return consent


def accepted(entry) -> bool:
    """True only when this exact file, by checksum, was agreed to."""
    storage.require_unlocked("read consent for a model")
    return any(
        row.get("model_id") == entry.id and row.get("sha256") == entry.sha256
        for row in _read()
    )


def require(entry, *, profile_id: str) -> None:
    """The gate a model passes before it is started."""
    storage.require_unlocked("start a model")
    rows = _read()
    for row in rows:
        if row.get("model_id") == entry.id and row.get("sha256") == entry.sha256:
            if row.get("profile_id") != profile_id:
                raise ConsentError("That model was agreed to under another profile")
            return
    raise ConsentError("This model has not been agreed to yet")


def withdraw(model_id: str) -> int:
    """Drop the agreements for one model; the file itself is untouched."""
    storage.require_unlocked("withdraw consent for a model")
    rows = _read()
    kept = [row for row in rows if row.get("model_id") != model_id]
    removed = len(rows) - len(kept)
    if removed:
        _write(kept)
    return removed
