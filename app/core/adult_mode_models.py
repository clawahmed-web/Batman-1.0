"""The mode's model registry: what a model is, before anything is adopted.

A model is described by name, publisher, revision, file, quantization, size,
SHA-256, architecture, tokenizer, chat template, languages, context size and
licence. Nothing here downloads a model or picks one: an entry is adopted only
when the file is already on this machine and matches its checksum.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Sequence

from core import adult_mode_storage as storage

REGISTRY_FILE = "registry.json"
_SHA256 = re.compile(r"[0-9a-f]{64}")
_SLUG = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
STATES = ("candidate", "approved", "blocked")


class ModelRegistryError(RuntimeError):
    """The registry refused the model."""


@dataclass(frozen=True)
class ModelEntry:
    """One model, described the way the model screen has to show it."""

    id: str
    publisher: str
    revision: str
    file_name: str
    quantization: str
    size_bytes: int
    sha256: str
    architecture: str
    tokenizer: str
    chat_template: str
    languages: Sequence[str]
    context_tokens: int
    license: str
    state: str = "candidate"

    def __post_init__(self):
        if not isinstance(self.id, str) or not _SLUG.fullmatch(self.id):
            raise ModelRegistryError("A model needs a short lower-case id")
        for name in ("publisher", "revision", "file_name", "quantization",
                     "architecture", "tokenizer", "chat_template", "license"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ModelRegistryError(f"A model needs its {name.replace('_', ' ')}")
        if not isinstance(self.sha256, str) or not _SHA256.fullmatch(self.sha256.lower()):
            raise ModelRegistryError("A model needs its SHA-256")
        object.__setattr__(self, "sha256", self.sha256.lower())
        if not isinstance(self.size_bytes, int) or self.size_bytes <= 0:
            raise ModelRegistryError("A model needs its size")
        if not isinstance(self.context_tokens, int) or self.context_tokens <= 0:
            raise ModelRegistryError("A model needs its context size")
        languages = tuple(self.languages or ())
        if not languages or any(not isinstance(item, str) or not item.strip() for item in languages):
            raise ModelRegistryError("A model needs the languages it speaks")
        object.__setattr__(self, "languages", languages)
        if self.state not in STATES:
            raise ModelRegistryError("Unknown model state")


def registry_path() -> Path:
    return storage.root() / "models" / REGISTRY_FILE


def _read() -> list[dict]:
    path = registry_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ModelRegistryError("The model registry is unreadable") from exc
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        raise ModelRegistryError("The model registry is unreadable")
    return data["models"]


def _write(rows: list[dict]) -> None:
    path = registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump({"version": 1, "models": rows}, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def entries() -> list[ModelEntry]:
    """Every model the registry knows, as the model screen shows them."""
    storage.require_unlocked("read the model registry")
    known = ModelEntry.__dataclass_fields__
    return [ModelEntry(**{key: value for key, value in row.items() if key in known}) for row in _read()]


def add(entry: ModelEntry) -> ModelEntry:
    """Record a model as a candidate. Nothing is downloaded or started."""
    storage.require_unlocked("change the model registry")
    if not isinstance(entry, ModelEntry):
        raise ModelRegistryError("The registry only accepts a ModelEntry")
    rows = _read()
    if any(row.get("id") == entry.id for row in rows):
        raise ModelRegistryError("That model is already in the registry")
    rows.append(asdict(entry))
    _write(rows)
    return entry


def adopt(entry: ModelEntry, path) -> ModelEntry:
    """Approve a model only when its file is here and matches its checksum."""
    storage.require_unlocked("adopt a model")
    from core.adult_mode_engine import file_sha256

    file_path = Path(path).expanduser()
    if not file_path.is_file() or file_path.is_symlink():
        raise ModelRegistryError("The model file is not on this machine")
    if file_sha256(file_path) != entry.sha256:
        raise ModelRegistryError("The model file does not match its checksum")
    if file_path.stat().st_size != entry.size_bytes:
        raise ModelRegistryError("The model file size does not match its entry")
    approved = ModelEntry(**{**asdict(entry), "state": "approved"})
    rows = [row for row in _read() if row.get("id") != entry.id]
    rows.append(asdict(approved))
    _write(rows)
    return approved


def block(model_id: str, reason: str) -> ModelEntry:
    """Mark a model unusable, keeping the reason on record."""
    storage.require_unlocked("change the model registry")
    rows = _read()
    for row in rows:
        if row.get("id") == model_id:
            row["state"] = "blocked"
            row["blocked_because"] = str(reason or "unspecified")
            _write(rows)
            return ModelEntry(**{k: v for k, v in row.items() if k in ModelEntry.__dataclass_fields__})
    raise ModelRegistryError("That model is not in the registry")
