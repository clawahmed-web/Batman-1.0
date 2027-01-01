"""Whether each assistant speaks with a man's voice or a woman's.

This is not a preference like speed or colour: Alfred Pennyworth is a man, and a woman's voice
coming out of him is simply wrong - it was the first thing Ahmed heard. So the built-in assistants
carry the gender their own character has, and a custom assistant says nothing until someone chooses
(an empty value means "the catalogue decides", which the screen shows rather than hides).

Nothing here chooses a voice. It says which kind of voice a character needs, and the voice chooser
honours it - or reports that the language has no voice of that kind.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from threading import RLock

from core.assistant_profiles import initialize_profiles
from core.paths import assert_isolated_install, config_dir

_LOCK = RLock()
_STORE_NAME = "batman_profile_voice_genders.json"
MALE = "male"
FEMALE = "female"
CHOICES = ("", MALE, FEMALE)

# The gender each built-in character has, in the character's own terms.
BUILT_IN = {
    "alfred": MALE,
    "jarvis": MALE,
    "edith": FEMALE,
    "friday": FEMALE,
    "ultron": MALE,
    "vision": MALE,
    "karen": FEMALE,
}


def _store_path() -> Path:
    return config_dir() / _STORE_NAME


def _validated_profiles():
    assert_isolated_install()
    return initialize_profiles()


def _checked(value) -> str:
    text = str(value or "").strip().casefold()
    return text if text in CHOICES else None


def _read(*, for_write: bool = False) -> dict[str, str]:
    path = _store_path()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        profiles = _validated_profiles()
        if not isinstance(raw, dict):
            raise ValueError("Expected assistant voice gender map")
        clean = {}
        for profile_id, value in raw.items():
            if profile_id not in profiles:
                raise ValueError("Invalid assistant voice gender profile")
            checked = _checked(value)
            if checked is None:
                raise ValueError("Invalid assistant voice gender")
            clean[profile_id] = checked
        return clean
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        if for_write:
            raise ValueError(
                "Assistant voice genders are invalid; existing file was preserved"
            ) from exc
        return {}


def _write(genders: dict[str, str]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".profile-gender-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(genders, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def get_profile_voice_gender(profile_id: str) -> str:
    """The kind of voice this assistant speaks with, or "" when nobody has said."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        stored = _read()
        if profile_id in stored:
            return stored[profile_id]
        return BUILT_IN.get(profile_id, "")


def save_profile_voice_gender(profile_id: str, gender: str) -> str:
    """Store the kind of voice one assistant speaks with; other assistants keep theirs."""
    checked = _checked(gender)
    if checked is None:
        raise ValueError(f"{gender!r} is not a kind of voice this app knows")
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        genders = _read(for_write=True)
        genders[profile_id] = checked
        _write(genders)
        return checked


def clear_profile_voice_gender(profile_id: str) -> None:
    """Go back to the built-in character's own gender, or to nothing for a custom assistant."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        genders = _read(for_write=True)
        if profile_id not in genders:
            return
        del genders[profile_id]
        _write(genders)
