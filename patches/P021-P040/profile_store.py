"""Atomic, validated storage for BATMAN assistant profiles."""
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from profiles import Profile, defaults
from validation import validate_profile


def load_profiles(path):
    path = Path(path)
    if not path.exists():
        return defaults()
    rows = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list):
        raise ValueError('Expected profile list')
    result = {}
    for row in rows:
        profile = validate_profile(Profile(**row))
        if profile.id in result:
            raise ValueError('Duplicate identity')
        result[profile.id] = profile
    if not defaults().keys() <= result.keys():
        raise ValueError('Missing built-in identity')
    return result


def save_profiles(path, profiles):
    path = Path(path)
    rows = [validate_profile(p) for p in profiles.values()]
    if any(k != p.id for k, p in profiles.items()) or not defaults().keys() <= profiles.keys():
        raise ValueError('Invalid registry')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.profiles-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump([asdict(p) for p in rows], stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
