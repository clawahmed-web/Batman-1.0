"""Persist the selected BATMAN assistant by stable ID, not display name."""
import json
import os
import tempfile
from core.assistant_profiles import initialize_profiles
from core.paths import assert_isolated_install, config_dir

DEFAULT_ID = 'jarvis'


def get_active_profile():
    assert_isolated_install()
    profiles = initialize_profiles()
    path = config_dir() / 'batman_active_profile.json'
    if not path.exists():
        return profiles[DEFAULT_ID]
    selected = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(selected, str) or selected not in profiles:
        raise ValueError('Unknown active assistant identity')
    return profiles[selected]


def select_profile(profile_id):
    assert_isolated_install()
    profiles = initialize_profiles()
    if not isinstance(profile_id, str) or profile_id not in profiles:
        raise ValueError('Unknown assistant identity')
    path = config_dir() / 'batman_active_profile.json'
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.active-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(profile_id, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return profiles[profile_id]
