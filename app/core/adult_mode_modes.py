"""The four ways a story can be played, and the nine steps of a role arc.

A mode says who speaks and whether the story waits for the user. The arc says where
the story is: nine steps in order, and a step cannot be skipped, so a scene cannot
jump from the meeting to the climax and call it pacing.
"""
from __future__ import annotations

from dataclasses import dataclass

MODES = {
    "interactive": {"name_ar": "تفاعلي", "name_en": "Interactive",
                    "waits_for_user": True, "speaker": "character", "max_reply_chars": 1200},
    "novel": {"name_ar": "رواية", "name_en": "Novel",
              "waits_for_user": False, "speaker": "narrator", "max_reply_chars": 4000},
    "roleplay": {"name_ar": "تمثيل أدوار", "name_en": "Roleplay",
                 "waits_for_user": True, "speaker": "character", "max_reply_chars": 900},
    "director": {"name_ar": "إخراج", "name_en": "Director",
                 "waits_for_user": True, "speaker": "narrator", "max_reply_chars": 2000},
}

STEPS = (
    ("hook", "the scene opens on something already moving"),
    ("meet", "the characters meet and show who they are"),
    ("tension", "a want meets an obstacle"),
    ("choice", "the user chooses"),
    ("turn", "the choice changes the situation"),
    ("consequence", "the change costs something"),
    ("climax", "the want is answered or lost"),
    ("resolution", "the new situation settles"),
    ("epilogue", "where everyone is now"),
)


class ModeError(RuntimeError):
    """The mode or the step cannot be used as asked."""


@dataclass(frozen=True)
class Mode:
    """One way of playing, as the story engine reads it."""

    id: str

    def __post_init__(self):
        if self.id not in MODES:
            raise ModeError("Unknown story mode")

    @property
    def name(self) -> str:
        return MODES[self.id]["name_en"]

    @property
    def name_ar(self) -> str:
        return MODES[self.id]["name_ar"]

    @property
    def waits_for_user(self) -> bool:
        return bool(MODES[self.id]["waits_for_user"])

    @property
    def speaker(self) -> str:
        return MODES[self.id]["speaker"]

    @property
    def max_reply_chars(self) -> int:
        return int(MODES[self.id]["max_reply_chars"])

    def check_reply(self, text: str) -> str:
        """A reply is kept inside the mode's length, or refused."""
        if not isinstance(text, str) or not text.strip():
            raise ModeError("An empty reply is not a reply")
        if len(text) > self.max_reply_chars:
            raise ModeError(f"This mode keeps replies under {self.max_reply_chars} characters")
        return text


def steps() -> list[dict]:
    """The nine steps of the arc, in order."""
    return [{"id": step, "what": what, "position": index + 1}
            for index, (step, what) in enumerate(STEPS)]


def step_ids() -> list[str]:
    return [step for step, _what in STEPS]


def next_step(current: str | None) -> dict | None:
    """The step that follows, or None at the end of the arc."""
    ids = step_ids()
    if current is None:
        return steps()[0]
    if current not in ids:
        raise ModeError("Unknown story step")
    index = ids.index(current)
    if index + 1 >= len(ids):
        return None
    return steps()[index + 1]


def advance(current: str | None, wanted: str) -> dict:
    """Move one step forward only; skipping ahead is refused."""
    following = next_step(current)
    if following is None:
        raise ModeError("The arc is finished")
    if wanted != following["id"]:
        raise ModeError(f"The next step is {following['id']}, not {wanted}")
    return following


def modes() -> list[dict]:
    """The mode list a screen shows, with both names."""
    return [{"id": key, "name": value["name_en"], "name_ar": value["name_ar"],
             "waits_for_user": value["waits_for_user"], "speaker": value["speaker"]}
            for key, value in MODES.items()]
