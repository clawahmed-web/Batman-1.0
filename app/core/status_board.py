"""One board that says what the app, the assistants, the devices and the machine are doing.

The matrix asks for a single Control Center and the app shows assistants only. The
danger in an aggregator is worse than in one panel: a section that fails quietly makes
the whole board look healthy.

The rules:

* the board is built from named sources the caller passes in, so it can be tested
  without a machine, a phone or a model;
* a section that has no source, or whose source raises, is reported as ``unknown``
  with the reason - never as empty, and never as a zero that reads like a real value;
* nothing is invented: a section shows exactly what its source returned, and a source
  that returns something that is not a mapping is itself reported as unknown;
* the summary counts what actually reported, so a screen can say "5 of 6" instead of
  pretending everything is fine.
"""
from __future__ import annotations

SECTIONS = ("assistants", "devices", "models", "resources", "offline", "queue")

OK = "ok"
UNKNOWN = "unknown"


def board(sources: dict) -> dict:
    """Every section, with what it reported or why it could not."""
    sections = {}
    for name in SECTIONS:
        source = (sources or {}).get(name)
        if source is None:
            sections[name] = {"status": UNKNOWN, "reason": "no source for this section",
                              "data": None}
            continue
        try:
            data = source()
        except Exception as exc:  # a broken section must not blank the board
            sections[name] = {"status": UNKNOWN,
                              "reason": f"{type(exc).__name__}: {exc}", "data": None}
            continue
        if not isinstance(data, dict):
            sections[name] = {"status": UNKNOWN,
                              "reason": f"the source returned {type(data).__name__}, not a mapping",
                              "data": None}
            continue
        sections[name] = {"status": OK, "reason": None, "data": data}
    reported = [name for name in SECTIONS if sections[name]["status"] == OK]
    unknown = [name for name in SECTIONS if sections[name]["status"] != OK]
    return {"sections": sections, "reported": reported, "unknown": unknown,
            "total": len(SECTIONS)}


def summary(body: dict) -> str:
    """One line for a status bar, in numbers."""
    if not body.get("unknown"):
        return f"All {body['total']} sections reported."
    return (f"{len(body['reported'])} of {body['total']} sections reported; "
            f"unknown: {', '.join(body['unknown'])}.")


def get(body: dict, name: str, key: str, default=None):
    """One value from a section, or the default when the section could not report.

    Callers use this instead of digging into the structure, so a missing section cannot
    turn into a KeyError in a screen.
    """
    section = (body.get("sections") or {}).get(name) or {}
    if section.get("status") != OK:
        return default
    data = section.get("data") or {}
    return data.get(key, default)
