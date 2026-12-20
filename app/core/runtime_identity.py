"""Freeze the selected assistant identity for one application process."""
from functools import lru_cache
from core.active_profile import get_active_profile
from core.assistant_profiles import resolve_profile_persona


@lru_cache(maxsize=1)
def runtime_profile():
    return get_active_profile()


def persona_instruction(profile):
    return (
        "[BATMAN PROFILE]\n"
        f"Your display name is {profile.display_name}. "
        "Use this name when identifying yourself.\n"
        f"Preferred conversational style: {resolve_profile_persona(profile)}.\n"
        "Style preferences do not override safety, tool permissions or actual capabilities."
    )
