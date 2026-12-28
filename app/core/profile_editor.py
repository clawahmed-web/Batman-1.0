"""Edit existing assistant profiles without changing their stable identities."""
from dataclasses import replace
from threading import RLock
from core.assistant_profiles import (
    MAX_PROFILES, Profile, initialize_profiles, save_profiles, validate_profile,
)
from core.paths import assert_isolated_install, config_dir

_LOCK = RLock()
_UNSET = object()



def create_profile(profile_id, display_name, persona, persona_ref=""):
    """Create one stable custom assistant profile without deleting any history."""
    assert_isolated_install()
    with _LOCK:
        profiles = initialize_profiles()
        if len(profiles) >= MAX_PROFILES:
            raise ValueError(f"At most {MAX_PROFILES} assistant profiles are supported")
        if not isinstance(profile_id, str) or profile_id in profiles:
            raise ValueError("Assistant profile ID is invalid or already in use")
        candidate = validate_profile(Profile(profile_id, display_name, persona, persona_ref))
        if any(
            existing.display_name.casefold() == candidate.display_name.casefold()
            for existing in profiles.values()
        ):
            raise ValueError("Assistant display name is already in use")
        profiles[candidate.id] = candidate
        save_profiles(config_dir() / "batman_profiles.json", profiles)
        return candidate


def edit_profile(profile_id, *, display_name=_UNSET, persona=_UNSET, persona_ref=_UNSET):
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
        if persona_ref is not _UNSET:
            changes['persona_ref'] = persona_ref
        updated = validate_profile(replace(old, **changes))
        if any(
            existing.id != updated.id
            and existing.display_name.casefold() == updated.display_name.casefold()
            for existing in profiles.values()
        ):
            raise ValueError("Assistant display name is already in use")
        if updated != old:
            profiles[profile_id] = updated
            save_profiles(config_dir() / 'batman_profiles.json', profiles)
        return updated
