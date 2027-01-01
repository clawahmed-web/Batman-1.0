"""One assistant's settings, read and written, so they can be copied to another honestly.

``core.assistant_control`` knows how to copy settings between assistants and how to stop when two
assistants disagree about a key - but it works on a plain mapping and nothing in the app ever built
one. This is that mapping, over the settings the app really keeps per assistant.

Today that is the voice. It is one key, and it is a real one: ``core.profile_voice_store`` keeps a
voice per assistant and refuses an unknown one. Memory quota is the next key; it is not here yet,
and this module does not pretend otherwise - ``KEYS`` names exactly what a copy touches.
"""
from __future__ import annotations

from core import assistant_profiles, profile_voice_store

VOICE = "voice"
#: Every key a copy can move. A screen shows this list, so it never claims more than it does.
KEYS = (VOICE,)


def assistants() -> list:
    """The registered assistants, by id and name, in the order the app lists them."""
    profiles = assistant_profiles.initialize_profiles()
    return [(profile_id, profile.display_name) for profile_id, profile in profiles.items()]


def snapshot() -> dict:
    """Every assistant's settings, in the shape assistant_control works on."""
    rows = {}
    for profile_id, _name in assistants():
        rows[profile_id] = {VOICE: profile_voice_store.get_profile_voice(profile_id)}
    return rows


def conflicts(settings: dict, source_id: str, target_id: str) -> list:
    """Which keys the two assistants set differently - the ones a copy has to settle first."""
    from core import assistant_control

    return assistant_control.conflicts(settings, source_id, target_id)


def apply(settings: dict, assistant_id: str, *, writer=None) -> dict:
    """Write one assistant's settings back through the stores that own them."""
    if assistant_id not in settings:
        raise KeyError(assistant_id)
    save = writer or profile_voice_store.save_profile_voice
    written = []
    voice = (settings[assistant_id] or {}).get(VOICE)
    if voice:
        save(assistant_id, voice)
        written.append(VOICE)
    return {"assistant": assistant_id, "written": written}
