"""How fast each assistant speaks, kept per assistant and applied only where a voice allows it.

A speed is a percentage away from normal: 0 is normal, -25 is a quarter slower, +50 half again as
fast. The range is deliberately narrow - a voice slowed to a crawl or sped past comprehension is
not a preference, it is a fault - and anything outside it is refused without writing a file.

The store knows nothing about screens or voices. It keeps a number per assistant, which is what
lets the window be redesigned without touching how speech is chosen.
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
_STORE_NAME = "batman_profile_speech_speeds.json"
MIN_PERCENT = -50
MAX_PERCENT = 100


def _store_path() -> Path:
    return config_dir() / _STORE_NAME


def _validated_profiles():
    assert_isolated_install()
    return initialize_profiles()


def _percent(value) -> int | None:
    """A speed as a whole percentage, or None when it is not one this app will speak at."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < MIN_PERCENT or value > MAX_PERCENT:
        return None
    return value


def _read(*, for_write: bool = False) -> dict[str, int]:
    path = _store_path()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        profiles = _validated_profiles()
        if not isinstance(raw, dict):
            raise ValueError("Expected assistant speed map")
        clean = {}
        for profile_id, value in raw.items():
            if profile_id not in profiles:
                raise ValueError("Invalid assistant speed profile")
            speed = _percent(value)
            if speed is None:
                raise ValueError("Invalid assistant speed")
            clean[profile_id] = speed
        return clean
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        if for_write:
            raise ValueError(
                "Assistant speed preferences are invalid; existing file was preserved"
            ) from exc
        return {}


def _write(speeds: dict[str, int]) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".profile-speed-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(speeds, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def get_profile_speed(profile_id: str) -> int:
    """This assistant's speed in percent, or 0 for normal - never another assistant's."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant speed profile")
        return _read().get(profile_id, 0)


def save_profile_speed(profile_id: str, percent: int) -> int:
    """Store one assistant's speed, leaving every other assistant untouched."""
    speed = _percent(percent)
    if speed is None:
        raise ValueError(
            f"{percent!r} is not a speed this app will speak at "
            f"({MIN_PERCENT}% to +{MAX_PERCENT}%)")
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant speed profile")
        speeds = _read(for_write=True)
        speeds[profile_id] = speed
        _write(speeds)
        return speed


def clear_profile_speed(profile_id: str) -> None:
    """Back to normal speed for this assistant."""
    with _LOCK:
        profiles = _validated_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError("Unknown assistant speed profile")
        speeds = _read(for_write=True)
        if profile_id not in speeds:
            return
        del speeds[profile_id]
        _write(speeds)


def as_edge_rate(percent: int) -> str:
    """A stored speed as the rate string an Edge voice is given ("+25%", "-10%", "+0%")."""
    speed = _percent(percent)
    if speed is None:
        raise ValueError(f"{percent!r} is not a speed this app will speak at")
    return f"{speed:+d}%"
