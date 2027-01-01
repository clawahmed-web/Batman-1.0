"""The language each assistant speaks, kept per assistant and never shared between them.

An assistant with no language stored does not inherit the language of another assistant. It follows
the default, and the default is the interface's own language, which the screens say out loud so
nobody has to guess what an assistant will speak before it speaks.

Only codes the app already knows are accepted (`core.speech_languages`), so the store can never
hold a free-text language that nothing can speak. Nothing is written when the code is refused, and
an unreadable file is preserved rather than overwritten.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from threading import RLock

from core.assistant_profiles import initialize_profiles
from core.paths import assert_isolated_install, config_dir
from core.speech_languages import DEFAULT_CODES
from core.speech_languages import code as language_code

_LOCK = RLock()
_STORE_NAME = "batman_profile_languages.json"


def _store_path() -> Path:
    return config_dir() / _STORE_NAME


def _validated_profiles():
    assert_isolated_install()
    return initialize_profiles()


def _read(*, for_write: bool = False) -> dict[str, str]:
    path = _store_path()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        profiles = _validated_profiles()
        if not isinstance(raw, dict):
            raise ValueError("Expected profile language map")
        clean = {}
        for profile_id, value in raw.items():
            if profile_id not in profiles:
                raise ValueError("Invalid assistant language profile")
            spoken = language_code(value)
            if not spoken or spoken not in DEFAULT_CODES:
                raise ValueError("Invalid assistant language code")
            clean[profile_id] = spoken
        return clean
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        if for_write:
            raise ValueError(
                "Assistant language preferences are invalid; existing file was preserved"
            ) from exc
        return {}


def _write(preferences: dict[str, str]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".profile-language-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(preferences, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def get_profile_language(profile_id: str) -> str:
    """The language this assistant speaks, or "" for the default - never another's."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant language profile")
        return _read().get(profile_id, "")


def save_profile_language(profile_id: str, value: str) -> str:
    """Store one assistant's language, leaving every other assistant untouched."""
    spoken = language_code(value)
    if not spoken or spoken not in DEFAULT_CODES:
        raise ValueError(f"{value!r} is not a language this app can speak")
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant language profile")
        preferences = _read(for_write=True)
        preferences[profile_id] = spoken
        _write(preferences)
        return spoken


def clear_profile_language(profile_id: str) -> None:
    """Drop this assistant's language; the default takes over at the next utterance."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant language profile")
        preferences = _read(for_write=True)
        if profile_id not in preferences:
            return
        del preferences[profile_id]
        _write(preferences)


def profile_languages() -> dict[str, str]:
    """Every stored choice, by assistant id - for a screen that shows them all at once."""
    with _LOCK:
        return dict(_read())
