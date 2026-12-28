"""Freeze the selected assistant identity for one application process."""
from functools import lru_cache
from core.active_profile import get_active_profile
from core.assistant_profiles import resolve_profile_persona


@lru_cache(maxsize=1)
def runtime_profile():
    return get_active_profile()


def runtime_profile_id():
    """Return the stable, process-frozen assistant ID for trusted tool context.

    This value is runtime-owned. Callers must never substitute a model argument,
    display name, Persona text, or user-controlled tool parameter.
    """
    profile_id = getattr(runtime_profile(), "id", None)
    if not isinstance(profile_id, str) or not profile_id.strip():
        raise ValueError("Trusted runtime assistant identity is unavailable")
    return profile_id


def profile_restart_pending():
    """Whether persisted assistant identity/config differs from this process snapshot."""
    return get_active_profile() != runtime_profile()


def persona_instruction(profile):
    return (
        "[BATMAN PRODUCT IDENTITY]\n"
        "The application is BATMAN 1.0. The user is Batman; address them as Batman when natural. "
        "You are the selected assistant, not Batman. Never reverse these roles.\n"
        "[ASSISTANT PROFILE]\n"
        f"Your display name is {profile.display_name}. "
        "Use this name when identifying yourself.\n"
        f"Preferred conversational style: {resolve_profile_persona(profile)}.\n"
        "Style preferences do not override safety, tool permissions or actual capabilities."
    )
