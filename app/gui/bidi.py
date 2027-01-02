"""Keeping a Latin value together inside a right-to-left line.

A path, a field name, a mesh name or a MAC address dropped into an Arabic sentence drags the words
around it: the separator after it jumps to the end of the line and the sentence reads backwards.
Wrapping the value in LEFT-TO-RIGHT ISOLATE ... POP DIRECTIONAL ISOLATE keeps it one unit, so the
Arabic around it reads in its own order.

In a left-to-right language the value comes back untouched: the marks would be invisible characters
sitting in the middle of a sentence nobody asked for.
"""
from __future__ import annotations

from core import i18n

#: LEFT-TO-RIGHT ISOLATE and POP DIRECTIONAL ISOLATE.
LRI, PDI = "\u2066", "\u2069"


def isolate(value) -> str:
    """This value kept as one unit inside a right-to-left line."""
    text = str(value)
    if i18n.current() != "ar":
        return text
    return f"{LRI}{text}{PDI}"


def align_text_box(box, rtl: bool | None = None) -> None:
    """Put the first word of a line at the right edge in Arabic, and at the left edge in English.

    A plain-text box keeps its own direction instead of following the window, so it is told
    separately. It matters most for a line that starts with a number: aligned the wrong way, the
    number sits at the far left and the sentence is read from its last word.
    """
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QTextOption

    if rtl is None:
        rtl = i18n.current() == "ar"
    box.document().setDefaultTextOption(
        QTextOption(Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft))


def isolate_all(values) -> dict:
    """Every value in this mapping, isolated. The keys are not touched."""
    return {key: isolate(value) for key, value in dict(values or {}).items()}
