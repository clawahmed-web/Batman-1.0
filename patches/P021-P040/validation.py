"""Validate profile metadata without changing stable identities."""
import re
import unicodedata
from profiles import Profile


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
    return Profile(profile.id, clean_text(profile.display_name, 64), clean_text(profile.persona, 2000))
