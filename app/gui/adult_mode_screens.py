"""The mode's screens, in one place, so the window offers them from one entry.

Each entry returns the dialog class for that screen. Importing a dialog is left to
the caller so the window does not load the whole mode when it starts.
"""
from __future__ import annotations

from core.i18n import t


def adult_mode_screens() -> list[tuple[str, object]]:
    """The mode's screens as (label, opener), where opener(parent) returns a dialog."""
    from gui.adult_mode_body import AdultModeBody
    from gui.adult_mode_character_creator import AdultModeCharacterCreator
    from gui.adult_mode_model_screen import AdultModeModelScreen
    from gui.adult_mode_space import AdultModeSpace
    from gui.adult_mode_story_reader import AdultModeStoryReader
    from gui.adult_mode_studio import AdultModeStudio
    from gui.adult_mode_world_builder import AdultModeWorldBuilder

    return [
        (t("adult_mode.space_title"),
         lambda parent: AdultModeSpace(parent=parent, trail_path=_trail_path())),
        (t("adult_mode.studio_title"), lambda parent: AdultModeStudio(parent=parent)),
        (t("adult_mode.world_title"), lambda parent: AdultModeWorldBuilder(parent=parent)),
        (t("adult_mode.character_title"), lambda parent: AdultModeCharacterCreator(parent=parent)),
        (t("adult_mode.reader_title"), lambda parent: AdultModeStoryReader(parent=parent)),
        (t("adult_mode.models_title"), lambda parent: AdultModeModelScreen(parent=parent)),
        (t("adult_mode.body_title"), lambda parent: AdultModeBody(parent=parent)),
    ]

def _trail_path():
    """The audit trail the private mode writes, or None when the mode cannot be asked."""
    try:
        from core import adult_mode
        return adult_mode.trail_path()
    except Exception:                                   # noqa: BLE001 — a screen without it still opens
        return None
