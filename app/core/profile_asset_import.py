"""Strict, non-destructive restore of one exported BATMAN Persona."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .persona_library import SavedPersona


MAX_PERSONA_EXPORT_BYTES = 16 * 1024
_PERSONA_ID = re.compile(r"[a-z][a-z0-9_-]{0,47}")
_PRESET_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}")
_EXPECTED_FIELDS = {"id", "name", "instructions", "description", "source_preset_id"}


class PersonaImportError(RuntimeError):
    """A Persona export is invalid, unsafe or conflicts with saved user data."""


@dataclass(frozen=True)
class PersonaImportResult:
    persona: SavedPersona
    source: str
    source_bytes: int
    source_sha256: str


def _reject_symlink_components(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise PersonaImportError("Could not inspect the selected Persona export path") from exc
        if stat.S_ISLNK(info.st_mode):
            raise PersonaImportError("Persona imports cannot follow symbolic links")


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _read_source(source) -> tuple[Path, bytes]:
    raw = Path(source).expanduser()
    if not raw.is_absolute() or ".." in raw.parts:
        raise ValueError("Choose an absolute Persona export file path")
    path = Path(os.path.abspath(raw))
    if path.suffix.casefold() != ".json":
        raise ValueError("Persona export must be a JSON file")
    _reject_symlink_components(path)
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise PersonaImportError("The selected Persona export could not be opened safely") from exc
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise PersonaImportError("Persona export must be a regular file")
        if info.st_size <= 0 or info.st_size > MAX_PERSONA_EXPORT_BYTES:
            raise PersonaImportError("Persona export is empty or exceeds the size limit")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            payload = stream.read(MAX_PERSONA_EXPORT_BYTES + 1)
        if len(payload) != info.st_size or len(payload) > MAX_PERSONA_EXPORT_BYTES:
            raise PersonaImportError("Persona export changed or exceeded its size limit while reading")
        return path, payload
    finally:
        os.close(descriptor)


def import_saved_persona_export(
    source,
    *,
    name_override: str | None = None,
    persona_id_override: str | None = None,
    persona_importer: Callable[[SavedPersona], SavedPersona] | None = None,
) -> PersonaImportResult:
    """Import one strict versioned Persona export; never replace an existing entry."""
    path, payload = _read_source(source)
    try:
        document = json.loads(payload.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PersonaImportError("Persona export is not valid UTF-8 JSON") from exc
    except ValueError as exc:
        raise PersonaImportError(str(exc)) from exc
    if not isinstance(document, dict) or set(document) != {"format", "persona"}:
        raise PersonaImportError("Persona export envelope is invalid")
    if document.get("format") != "batman.saved-persona.v1":
        raise PersonaImportError("Unsupported Persona export format")
    record = document.get("persona")
    if not isinstance(record, dict) or set(record) != _EXPECTED_FIELDS:
        raise PersonaImportError("Persona export fields do not match the supported schema")
    if any(not isinstance(record.get(key), str) for key in _EXPECTED_FIELDS):
        raise PersonaImportError("Persona export fields must all be text")
    if not _PERSONA_ID.fullmatch(record["id"]):
        raise PersonaImportError("Persona export contains an invalid stable identity")
    if record["source_preset_id"] and not _PRESET_ID.fullmatch(record["source_preset_id"]):
        raise PersonaImportError("Persona export contains invalid source preset provenance")

    name = record["name"] if name_override is None else name_override
    persona_id = record["id"] if persona_id_override is None else persona_id_override
    if not isinstance(persona_id, str) or not _PERSONA_ID.fullmatch(persona_id):
        raise ValueError("Imported Persona identity is invalid")

    def clean(value: str, limit: int, *, allow_empty: bool = False) -> str:
        if not isinstance(value, str):
            raise ValueError("Imported Persona fields must be text")
        value = unicodedata.normalize("NFC", value).strip()
        if len(value) > limit or (not value and not allow_empty):
            raise ValueError("Imported Persona field is empty or exceeds its size limit")
        if any(unicodedata.category(char).startswith("C") for char in value):
            raise ValueError("Imported Persona contains unsupported control characters")
        return value

    name = clean(name, 64)
    instructions = clean(record["instructions"], 4000)
    description = clean(record["description"], 240, allow_empty=True)
    source_preset_id = clean(record["source_preset_id"], 64, allow_empty=True)
    if source_preset_id and not _PRESET_ID.fullmatch(source_preset_id):
        raise ValueError("Imported Persona source preset identity is invalid")
    candidate = SavedPersona(
        id=persona_id,
        name=name,
        instructions=instructions,
        description=description,
        source_preset_id=source_preset_id,
    )
    if persona_importer is None:
        from .persona_library import import_persona_record
        persona_importer = import_persona_record
    try:
        saved = persona_importer(candidate)
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        raise PersonaImportError(str(exc)) from exc
    if not isinstance(saved, SavedPersona) or saved != candidate:
        raise PersonaImportError("Persona library returned an unexpected restored record")
    return PersonaImportResult(
        persona=saved,
        source=str(path),
        source_bytes=len(payload),
        source_sha256=hashlib.sha256(payload).hexdigest(),
    )


__all__ = [
    "MAX_PERSONA_EXPORT_BYTES",
    "PersonaImportError",
    "PersonaImportResult",
    "import_saved_persona_export",
]
