"""BATMAN runtime registry, integrating P021-P023 without MARK migration."""
import json
import os
import re
import tempfile
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from core.paths import assert_isolated_install, config_dir

MAX_PROFILES = 13


@dataclass(frozen=True)
class Profile:
    id: str
    display_name: str
    persona: str
    persona_ref: str = ""


DEFAULTS = (
    Profile('alfred', 'ALFRED', 'You are Alfred Pennyworth, Batman’s trusted butler and chief aide. Address the user as Batman when natural; never identify yourself as Batman. Be composed, discreet, exceptionally capable, tactful and quietly witty. Use refined British English phrasing and, when the selected speech voice supports it, a British English accent. Never claim an accent that the active voice cannot provide. In other languages, preserve the same courteous, measured character.'),
    Profile('jarvis', 'JARVIS', 'Formal manager'),
    Profile('edith', 'EDITH', 'Playful communicator'),
    Profile('friday', 'FRIDAY', 'Practical productivity assistant'),
    Profile('ultron', 'ULTRON', 'Skeptical reviewer'),
    Profile('vision', 'VISION', 'Logical analyst'),
    Profile('karen', 'KAREN', 'Friendly scheduler'),
)


def defaults():
    return {p.id: p for p in DEFAULTS}


def validate_unique_display_names(profiles):
    """Reject case-insensitive display-name collisions before registry writes."""
    seen = {}
    for profile in profiles:
        normalized = profile.display_name.casefold()
        previous_id = seen.get(normalized)
        if previous_id is not None and previous_id != profile.id:
            raise ValueError("Assistant display name is already in use")
        seen[normalized] = profile.id


def clean_text(value, limit):
    if not isinstance(value, str):
        raise ValueError('Expected text')
    value = unicodedata.normalize('NFC', value).strip()
    if not value or len(value) > limit or any(unicodedata.category(c).startswith('C') for c in value):
        raise ValueError('Invalid profile text')
    return value


def validate_profile(profile):
    if not isinstance(profile, Profile) or not isinstance(profile.id, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,31}', profile.id):
        raise ValueError('Invalid profile identity')
    persona_ref = profile.persona_ref
    if not isinstance(persona_ref, str) or (persona_ref and not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", persona_ref)):
        raise ValueError("Invalid Persona library reference")
    return Profile(
        profile.id,
        clean_text(profile.display_name, 64),
        clean_text(profile.persona, 2000),
        persona_ref,
    )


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
    # Add newly shipped built-ins without replacing any existing user edits.
    for profile_id, builtin in defaults().items():
        result.setdefault(profile_id, builtin)
    if len(result) > MAX_PROFILES:
        raise ValueError('Assistant profile limit exceeded')
    return result


def save_profiles(path, profiles):
    path = Path(path)
    rows = [validate_profile(p) for p in profiles.values()]
    if (any(k != p.id for k, p in profiles.items())
            or not defaults().keys() <= profiles.keys()
            or len(profiles) > MAX_PROFILES):
        raise ValueError('Invalid registry')
    # Enforce the invariant at the persistence boundary too. This protects
    # callers other than create_profile/edit_profile and prevents new corrupt
    # registries even if a future code path bypasses the editor validation.
    validate_unique_display_names(rows)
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


def initialize_profiles():
    """Create the initial registry only; never overwrite unreadable user data."""
    assert_isolated_install()
    path = config_dir() / 'batman_profiles.json'
    profiles = load_profiles(path)
    stored_ids = set()
    if path.exists():
        raw = json.loads(path.read_text(encoding='utf-8'))
        stored_ids = {row.get('id') for row in raw if isinstance(row, dict)}
    if not path.exists() or not defaults().keys() <= stored_ids:
        save_profiles(path, profiles)
    return profiles


def profiles_using_persona(persona_id):
    """Return profiles linked to a saved Persona, preserving registry order."""
    if not isinstance(persona_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", persona_id):
        raise ValueError("Invalid Persona library reference")
    return tuple(
        profile for profile in initialize_profiles().values()
        if profile.persona_ref == persona_id
    )


def unlink_profiles_using_persona(persona_id):
    """Detach every linked profile while preserving its copied Persona text."""
    if not isinstance(persona_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", persona_id):
        raise ValueError("Invalid Persona library reference")
    profiles = initialize_profiles()
    linked = tuple(profile for profile in profiles.values() if profile.persona_ref == persona_id)
    if not linked:
        return ()
    for profile in linked:
        profiles[profile.id] = Profile(
            profile.id, profile.display_name, profile.persona, ""
        )
    save_profiles(config_dir() / "batman_profiles.json", profiles)
    return linked


def resolve_profile_persona(profile):
    """Resolve a saved Persona reference, falling back safely to profile text."""
    profile = validate_profile(profile)
    if profile.persona_ref:
        try:
            from core.persona_library import get_saved_persona
            return get_saved_persona(profile.persona_ref).instructions
        except (KeyError, ValueError, OSError, RuntimeError):
            # A deleted, corrupt, or unavailable library entry must never make
            # an existing assistant unusable. Its copied instructions remain.
            pass
    return profile.persona
