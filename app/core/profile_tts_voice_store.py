"""Per-assistant Microsoft Edge TTS voice overrides.

Gemini Live voices have their own store. This module deliberately stores only
provider-specific pipeline preferences and never rewrites Gemini voice choices.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from threading import RLock

from core.assistant_profiles import initialize_profiles
from core.paths import assert_isolated_install, config_dir

_LOCK = RLock()
_STORE_NAME = "batman_profile_tts_voices.json"
_PROVIDER_ID = "edge_tts"
_VOICE_ID = re.compile(r"[A-Za-z0-9-]{3,80}\Z")


def _store_path() -> Path:
    return config_dir() / _STORE_NAME


def _validated_profiles():
    assert_isolated_install()
    return initialize_profiles()


def _read(*, for_write: bool = False) -> dict[str, dict[str, str]]:
    path = _store_path()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        profiles = _validated_profiles()
        if not isinstance(raw, dict):
            raise ValueError("Expected profile TTS voice map")
        clean = {}
        for profile_id, providers in raw.items():
            if profile_id not in profiles or not isinstance(providers, dict):
                raise ValueError("Invalid assistant TTS profile")
            clean[profile_id] = {}
            for provider_id, voice_id in providers.items():
                if (provider_id != _PROVIDER_ID or not isinstance(voice_id, str)
                        or not _VOICE_ID.fullmatch(voice_id)):
                    raise ValueError("Invalid provider voice preference")
                clean[profile_id][provider_id] = voice_id
        return clean
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        if for_write:
            raise ValueError("Profile TTS voice preferences are invalid; existing file was preserved") from exc
        return {}


def get_profile_tts_voice(profile_id: str, provider_id: str = _PROVIDER_ID) -> str:
    """Return an explicit per-assistant override, or empty for provider default."""
    if provider_id != _PROVIDER_ID:
        return ""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        return _read().get(profile_id, {}).get(provider_id, "")


def save_profile_tts_voice(profile_id: str, voice_id: str,
                           provider_id: str = _PROVIDER_ID) -> str:
    """Atomically save one profile/provider voice without touching other profiles."""
    if provider_id != _PROVIDER_ID:
        raise ValueError("Unsupported TTS provider")
    if not isinstance(voice_id, str) or not _VOICE_ID.fullmatch(voice_id.strip()):
        raise ValueError("Invalid Edge TTS voice ID")
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        preferences = _read(for_write=True)
        preferences.setdefault(profile_id, {})[provider_id] = voice_id.strip()
        path = _store_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".profile-tts-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(preferences, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return preferences[profile_id][provider_id]


def clear_profile_tts_voice(profile_id: str,
                            provider_id: str = _PROVIDER_ID) -> None:
    """Remove one override; provider default takes over on the next utterance."""
    if provider_id != _PROVIDER_ID:
        raise ValueError("Unsupported TTS provider")
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant voice profile")
        preferences = _read(for_write=True)
        providers = preferences.get(profile_id)
        if not providers or provider_id not in providers:
            return
        providers.pop(provider_id)
        if not providers:
            preferences.pop(profile_id, None)
        path = _store_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".profile-tts-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(preferences, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
