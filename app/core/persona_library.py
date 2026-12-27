"""User-owned persona library, independent from assistant profiles and avatars.

Built-in presets remain immutable catalog entries. Users may copy/edit them into
this library, then reuse the saved persona with any assistant profile.
"""
from __future__ import annotations

import json
import os
import re
import stat
import tempfile
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import RLock

from core.paths import assert_isolated_install, config_dir

MAX_PERSONAS = 64
MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 240
MAX_INSTRUCTIONS_LENGTH = 4000
_ID_PATTERN = re.compile(r"[a-z][a-z0-9_-]{0,47}")
_LOCK = RLock()
_STORE_NAME = "batman_persona_library.json"


@dataclass(frozen=True)
class SavedPersona:
    id: str
    name: str
    instructions: str
    description: str = ""
    source_preset_id: str = ""


def _clean_text(value: str, field: str, limit: int, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    value = unicodedata.normalize("NFC", value).strip()
    if len(value) > limit or (not value and not allow_empty):
        raise ValueError(f"{field} is empty or exceeds {limit} characters")
    if any(unicodedata.category(char).startswith("C") for char in value):
        raise ValueError(f"{field} contains unsupported control characters")
    return value


def _store_path() -> Path:
    return config_dir() / _STORE_NAME


def _validate_persona(persona: SavedPersona) -> SavedPersona:
    if not isinstance(persona, SavedPersona) or not isinstance(persona.id, str) or not _ID_PATTERN.fullmatch(persona.id):
        raise ValueError("Invalid saved persona ID")
    name = _clean_text(persona.name, "Persona name", MAX_NAME_LENGTH)
    instructions = _clean_text(persona.instructions, "Persona instructions", MAX_INSTRUCTIONS_LENGTH)
    description = _clean_text(persona.description, "Persona description", MAX_DESCRIPTION_LENGTH, allow_empty=True)
    source = _clean_text(persona.source_preset_id, "Source preset ID", 64, allow_empty=True)
    if source and not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", source):
        raise ValueError("Invalid source preset ID")
    return SavedPersona(persona.id, name, instructions, description, source)


def _read_store(*, for_write: bool = False) -> dict[str, SavedPersona]:
    path = _store_path()
    if not path.exists():
        return {}
    try:
        if path.stat().st_size > 512 * 1024:
            raise ValueError("Persona library file is too large")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or len(raw) > MAX_PERSONAS:
            raise ValueError("Invalid persona library structure")
        result: dict[str, SavedPersona] = {}
        names: set[str] = set()
        for row in raw:
            if not isinstance(row, dict) or set(row) != {"id", "name", "instructions", "description", "source_preset_id"}:
                raise ValueError("Invalid saved persona record")
            persona = _validate_persona(SavedPersona(**row))
            if persona.id in result or persona.name.casefold() in names:
                raise ValueError("Duplicate saved persona identity")
            result[persona.id] = persona
            names.add(persona.name.casefold())
        return result
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
        if for_write:
            raise ValueError("Persona library is invalid; existing data was preserved") from exc
        raise ValueError("Persona library is invalid and could not be loaded") from exc


def _write_store(personas: dict[str, SavedPersona]) -> None:
    if len(personas) > MAX_PERSONAS:
        raise ValueError(f"At most {MAX_PERSONAS} saved personas are supported")
    rows = [asdict(_validate_persona(persona)) for persona in personas.values()]
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".personas-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def list_saved_personas() -> tuple[SavedPersona, ...]:
    """Return saved personas in stable insertion order."""
    assert_isolated_install()
    with _LOCK:
        return tuple(_read_store().values())


def get_saved_persona(persona_id: str) -> SavedPersona:
    """Return one saved persona by stable ID."""
    assert_isolated_install()
    with _LOCK:
        if not isinstance(persona_id, str):
            raise ValueError("Invalid saved persona ID")
        try:
            return _read_store()[persona_id]
        except KeyError as exc:
            raise KeyError(persona_id) from exc


def save_persona(name: str, instructions: str, *, description: str = "",
                 persona_id: str | None = None, source_preset_id: str = "") -> SavedPersona:
    """Create or update a saved persona; never modifies an assistant or avatar."""
    assert_isolated_install()
    clean_name = _clean_text(name, "Persona name", MAX_NAME_LENGTH)
    clean_instructions = _clean_text(instructions, "Persona instructions", MAX_INSTRUCTIONS_LENGTH)
    clean_description = _clean_text(description, "Persona description", MAX_DESCRIPTION_LENGTH, allow_empty=True)
    clean_source = _clean_text(source_preset_id, "Source preset ID", 64, allow_empty=True)
    if clean_source and not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", clean_source):
        raise ValueError("Invalid source preset ID")
    with _LOCK:
        personas = _read_store(for_write=True)
        if persona_id is None:
            slug = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", clean_name).encode("ascii", "ignore").decode().lower()).strip("-") or "persona"
            base = slug[:48].rstrip("-") or "persona"
            candidate = base
            suffix = 2
            while candidate in personas:
                tail = f"-{suffix}"
                candidate = base[:48-len(tail)].rstrip("-") + tail
                suffix += 1
            if len(personas) >= MAX_PERSONAS:
                raise ValueError(f"At most {MAX_PERSONAS} saved personas are supported")
            persona_id = candidate
        elif not isinstance(persona_id, str) or not _ID_PATTERN.fullmatch(persona_id) or persona_id not in personas:
            raise ValueError("Unknown saved persona ID")
        candidate = _validate_persona(SavedPersona(
            persona_id, clean_name, clean_instructions, clean_description, clean_source
        ))
        if any(p.id != persona_id and p.name.casefold() == clean_name.casefold() for p in personas.values()):
            raise ValueError("Persona name is already in use")
        personas[persona_id] = candidate
        _write_store(personas)
        return candidate


def import_persona_record(persona: SavedPersona) -> SavedPersona:
    """Restore one exported Persona without replacing any existing library entry.

    The stable ID and source-preset provenance are preserved. An ID or name
    collision is rejected before the store is written; callers must resolve the
    conflict explicitly rather than silently renaming or overwriting user data.
    """
    assert_isolated_install()
    with _LOCK:
        store_path = _store_path()
        absolute = Path(os.path.abspath(store_path))
        current = Path(absolute.anchor)
        for part in absolute.parts[1:]:
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise ValueError("Persona library path could not be inspected safely") from exc
            if stat.S_ISLNK(info.st_mode):
                raise ValueError("Persona library cannot be restored through a symbolic link")
        candidate = _validate_persona(persona)
        personas = _read_store(for_write=True)
        if candidate.id in personas:
            raise ValueError("A saved Persona with this ID already exists; no data was changed")
        if any(item.name.casefold() == candidate.name.casefold() for item in personas.values()):
            raise ValueError("A saved Persona with this name already exists; no data was changed")
        if len(personas) >= MAX_PERSONAS:
            raise ValueError(f"At most {MAX_PERSONAS} saved personas are supported")
        personas[candidate.id] = candidate
        _write_store(personas)
        return candidate


def delete_saved_persona(persona_id: str) -> bool:
    """Delete one user-saved persona; built-in presets and assistant profiles are untouched."""
    assert_isolated_install()
    with _LOCK:
        if not isinstance(persona_id, str) or not _ID_PATTERN.fullmatch(persona_id):
            raise ValueError("Invalid saved persona ID")
        personas = _read_store(for_write=True)
        if persona_id not in personas:
            return False
        del personas[persona_id]
        _write_store(personas)
        return True
