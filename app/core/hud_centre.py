"""Which centrepiece the HUD shows, and what a press on one of them means.

Ahmed, 31 Dec: he pressed FACE while the HUD was already showing the face and nothing happened, so
the press looked broken. It was not broken - the three choices are a selection, and selecting what is
already selected is a no-op. A no-op that looks like a dead button is still a fault, so the rule here
is: a press always lands somewhere. Choosing the one already showing moves to the next one, and the
order is the same order the dock's HUD button cycles.

Kept as its own small module rather than a few lines inside the window so the rule can be tested
without building a window: the window is expensive and this is the part that has to be right.
"""
from __future__ import annotations

STYLES = ("deck", "core", "face")

LABELS = {
    "deck": "ARC CORE",
    "core": "REACTOR",
    "face": "FACE",
}


def next_style(requested: str, current: str) -> str:
    """The style to show when `requested` is picked while `current` is showing.

    Picking a different one shows it. Picking the one already showing moves on to the next, so a
    press is never a no-op. An unknown request keeps what is showing rather than guessing.
    """
    asked = str(requested or "").strip().lower()
    now = str(current or "").strip().lower()
    if asked not in STYLES:
        return now if now in STYLES else STYLES[0]
    if asked != now:
        return asked
    index = STYLES.index(now) if now in STYLES else -1
    return STYLES[(index + 1) % len(STYLES)]


def label(style: str) -> str:
    """How a style is named on screen."""
    return LABELS.get(str(style or "").strip().lower(), LABELS["deck"])
