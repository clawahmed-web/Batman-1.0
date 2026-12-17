"""Edit existing assistant profiles without changing their stable identities."""
from dataclasses import replace
from threading import RLock
from core.assistant_profiles import initialize_profiles, save_profiles, validate_profile
from core.paths import assert_isolated_install, config_dir

_LOCK = RLock()
_UNSET = object()


def edit_profile(profile_id, *, display_name=_UNSET, persona=_UNSET):
    assert_isolated_install()
    with _LOCK:
        profiles = initialize_profiles()
        if not isinstance(profile_id, str) or profile_id not in profiles:
            raise ValueError('Unknown assistant identity')
        old = profiles[profile_id]
        changes = {}
        if display_name is not _UNSET:
            changes['display_name'] = display_name
        if persona is not _UNSET:
            changes['persona'] = persona
        updated = validate_profile(replace(old, **changes))
        if updated != old:
            profiles[profile_id] = updated
            save_profiles(config_dir() / 'batman_profiles.json', profiles)
        return updated
