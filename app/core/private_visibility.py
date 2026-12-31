"""Keeping the private sessions out of everything that is not the private screen.

``adult_mode_storage.filter_visible`` already drops a *path* that belongs to the mode. This is
the other half of the same rule: a title, a preview line, a notification, a search hit or a row
on the status board. Those are not paths, so nothing was stopping them - and a title in a
notification is as much a leak as a transcript in the search box.

The rule here is blunt on purpose: anything that says it belongs to the private side is not
shown, and its text is not passed on. A surface that needs to say something says only how many
were hidden, never which.

``leaks`` is the other direction: hand it a payload that is about to be shown and it names every
place a private title or body is still in it, so a screen can be checked instead of trusted.
"""
from __future__ import annotations

import os
from pathlib import Path

from core import adult_mode_storage as storage

#: Values that mark a record as belonging to the private side.
PRIVATE_MARKERS = ("private", "explicit", "adult", "adult_fantasy", "private_session")

#: The fields a record can carry that decide which side it is on.
MARKER_KEYS = ("scope", "mode", "kind", "profile", "profile_id", "owner", "path", "folder")

#: What a hidden thing is called when a surface has to mention it at all.
HIDDEN_LABEL = "جلسة خاصة"
HIDDEN_NOTE = "نتايج خاصة مخفية"


def _looks_private(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    low = value.strip().lower()
    if low in PRIVATE_MARKERS:
        return True
    if os.sep in low or "/" in low:
        try:
            return storage.is_explicit_path(Path(value))
        except Exception:  # a path we cannot judge is not shown
            return True
    return False


def is_private(record) -> bool:
    """True when a record belongs to the private side, judged by what it says about itself."""
    if not isinstance(record, dict):
        return True
    if record.get("private") is True:
        return True
    for key in MARKER_KEYS:
        if key in record and _looks_private(record.get(key)):
            return True
    return False


def for_normal(records) -> tuple:
    """Split a list into what Normal Mode may show, and how many were hidden."""
    visible, hidden = [], 0
    for record in records or ():
        if is_private(record):
            hidden += 1
            continue
        visible.append(dict(record) if isinstance(record, dict) else record)
    return visible, hidden


def snippet(text, *, private: bool = False) -> str:
    """A preview line for a list: nothing at all when it comes from the private side."""
    if private:
        return ""
    return "" if text is None else str(text)


def notification(*, title, body, private: bool = False) -> dict:
    """A notification that never carries a private title or a private line of text."""
    if private:
        return {"title": HIDDEN_LABEL, "body": "", "private": True, "redacted": True}
    return {"title": "" if title is None else str(title),
            "body": "" if body is None else str(body),
            "private": False, "redacted": False}


def search(hits, *, private_keys=("scope", "path", "source")) -> dict:
    """General search: the hits that may be shown, and a count of the ones that may not."""
    visible = []
    hidden = 0
    for hit in hits or ():
        if not isinstance(hit, dict):
            hidden += 1
            continue
        judged = dict(hit)
        if any(_looks_private(hit.get(key)) for key in private_keys) or is_private(hit):
            hidden += 1
            continue
        judged["snippet"] = snippet(hit.get("snippet"), private=False)
        visible.append(judged)
    return {"hits": visible, "hidden": hidden, "note": HIDDEN_NOTE if hidden else ""}


def leaks(payload, *, forbidden) -> list:
    """Name every place a forbidden title or line of text still appears in a payload."""
    needles = [str(value) for value in (forbidden or ()) if str(value).strip()]
    found = []

    def walk(node, where):
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, f"{where}.{key}" if where else str(key))
            return
        if isinstance(node, (list, tuple)):
            for index, value in enumerate(node):
                walk(value, f"{where}[{index}]")
            return
        if isinstance(node, str):
            for needle in needles:
                if needle in node:
                    found.append({"where": where or "(root)", "text": needle})

    walk(payload, "")
    return found
