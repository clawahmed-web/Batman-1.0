"""Per-assistant Gemini Live voice preferences with legacy JARVIS fallback."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from threading import RLock

from core.assistant_profiles import initialize_profiles
from core.paths import assert_isolated_install, config_dir

AVAILABLE_VOICES = ("Charon", "Puck", "Kore", "Fenrir", "Aoede")
DEFAULT_VOICE = "Charon"
DEFAULT_PROFILE_VOICES = {
    "alfred": "Charon",
    "jarvis": "Charon",
    "edith": "Aoede",
    "friday": "Kore",
    "ultron": "Fenrir",
    "vision": "Puck",
    "karen": "Aoede",
}

_LOCK = RLock()
_STORE_NAME = "batman_profile_voices.json"


def _store_path() -> Path:
    return config_dir() / _STORE_NAME


def _validated_profiles():
    assert_isolated_install()
    return initialize_profiles()


def _read_preferences(*, for_write: bool = False) -> dict[str, str]:
    path = _store_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        profiles = _validated_profiles()
        if not isinstance(data, dict):
            raise ValueError("Expected profile voice map")
        if any(
            not isinstance(profile_id, str)
            or profile_id not in profiles
            or not isinstance(voice, str)
            or voice not in AVAILABLE_VOICES
            for profile_id, voice in data.items()
        ):
            raise ValueError("Invalid profile voice preference")
        return data
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        if for_write:
            raise ValueError("Profile voice preferences are invalid; existing file was preserved") from exc
        return {}


def get_profile_voice(profile_id: str, *, legacy_voice: str | None = None) -> str:
    """Read one registered assistant's voice without changing other profiles."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        preferences = _read_preferences()
        if profile_id in preferences:
            return preferences[profile_id]
        if profile_id == "jarvis" and legacy_voice in AVAILABLE_VOICES:
            return legacy_voice
        return DEFAULT_PROFILE_VOICES.get(profile_id, DEFAULT_VOICE)


def save_profile_voice(profile_id: str, voice_name: str) -> str:
    """Atomically persist one assistant's voice; never overwrite corrupt data."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        if not isinstance(voice_name, str) or voice_name.strip() not in AVAILABLE_VOICES:
            raise ValueError("Unknown Gemini Live voice")
        preferences = _read_preferences(for_write=True)
        preferences[profile_id] = voice_name.strip()

        path = _store_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".profile-voices-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(preferences, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return preferences[profile_id]
