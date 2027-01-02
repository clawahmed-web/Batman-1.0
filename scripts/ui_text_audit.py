"""Every screen's words come from the sentence table, and every sentence has Arabic in it.

The failure this catches is not a wrong translation - it is a screen that reads as a different
program: English sentences hard-coded in a widget, inside an app whose interface is Arabic. A new
screen written that way looks finished, passes its own tests, and is only noticed when somebody
opens it.

So two things are checked for every screen file:

* **hard-coded words** - a constant English string handed straight to a label, button, field or
  window title instead of going through ``core.i18n.t``;
* **keys with no Arabic** - a key the file asks for that ``locales/ar.json`` does not answer, so
  the Arabic interface falls back to English.

Which files must be clean is a list, not a guess: ``checks/ui_text_registry.json``. A screen in
``translated`` must have zero of both. A screen in ``pending`` is reported and does not fail the
run - it is the debt already there. A screen in neither list fails the run, because a new screen
nobody registered is exactly how this comes back.

    python3 scripts/ui_text_audit.py              # every screen, exit 1 if the gate fails
    python3 scripts/ui_text_audit.py --file app/gui/people_screen.py
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GUI = ROOT / "app" / "gui"
LOCALES = ROOT / "app" / "locales"
REGISTRY = ROOT / "checks" / "ui_text_registry.json"

#: Widget constructors whose first word is shown to a person.
WIDGETS = {"QLabel", "QPushButton", "QCheckBox", "QRadioButton", "QGroupBox", "QAction",
           "QToolButton", "QMessageBox"}
#: Methods whose argument is shown to a person.
SETTERS = {"setWindowTitle", "setPlaceholderText", "setToolTip", "setText", "setTitle",
           "setStatusTip", "setWhatsThis", "setAccessibleName", "setAccessibleDescription"}
_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LETTERS = re.compile(r"[A-Za-z]{2,}")


def _looks_english(text: str) -> bool:
    """A word a person would read as English: letters, and no Arabic at all."""
    return bool(_LETTERS.search(text)) and not _ARABIC.search(text)


def _literal(node) -> str | None:
    """The text of a constant string node, or None when it is computed."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value for part in node.values
                       if isinstance(part, ast.Constant) and isinstance(part.value, str))
    return None


def audit_source(source: str) -> list:
    """Hard-coded English words in one file: a list of {line, text}."""
    findings = []
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
        if name not in WIDGETS and name not in SETTERS:
            continue
        candidates = []
        if node.args:
            candidates.append(node.args[0])
        for keyword in node.keywords:
            if keyword.arg in ("text", "title"):
                candidates.append(keyword.value)
        for candidate in candidates:
            text = _literal(candidate)
            if text is not None and _looks_english(text):
                findings.append({"line": getattr(candidate, "lineno", node.lineno), "text": text})
    return findings


def keys_used(source: str) -> set:
    """The sentence keys a file asks for through ``t("...")``."""
    used = set()
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "t" and node.args):
            key = _literal(node.args[0])
            if key:
                used.add(key)
    return used


def english_keys() -> set:
    """Every key the sentence table knows, so a key named away from its `t(...)` call is seen too."""
    try:
        data = json.loads((LOCALES / "en.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {key for key, value in data.items()
            if isinstance(value, str) and not key.startswith("_")}


def keys_referenced(source: str) -> set:
    """Keys the file names anywhere - a table of refusals passes one to `t` by variable.

    Only names the sentence table already knows count. Guessing a key by its shape would take
    ``api_keys.json`` for a key, so a key that is new here is only seen when it is handed to `t`
    directly - which the screen does for every sentence it shows.
    """
    known = english_keys()
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value in known:
                found.add(node.value)
    return found


def arabic_keys() -> dict:
    try:
        data = json.loads((LOCALES / "ar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {key: value for key, value in data.items()
            if isinstance(value, str) and not key.startswith("_")}


def missing_english(source: str) -> list:
    """Keys the file asks for that the sentence table does not know at all.

    ``t`` returns the key itself when nobody has a sentence for it, so a missing key is not a
    fallback to English - it is the string "continuity.title" shown in the window.
    """
    known = english_keys()
    return sorted(key for key in keys_used(source) | keys_referenced(source) if key not in known)


def missing_arabic(source: str) -> list:
    """Keys the file asks for that Arabic has no sentence for."""
    have = arabic_keys()
    wanted = keys_used(source) | keys_referenced(source)
    return sorted(key for key in wanted if not _ARABIC.search(have.get(key, "")))


def registry() -> dict:
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"translated": [], "pending": []}
    return {"translated": list(data.get("translated") or []),
            "pending": list(data.get("pending") or [])}


def screen_files() -> list:
    return sorted(path for path in GUI.glob("*_screen.py"))


def audit(path: Path) -> dict:
    source = path.read_text(encoding="utf-8")
    return {"file": path.name,
            "words": audit_source(source),
            "keys_without_arabic": missing_arabic(source),
            "keys_without_english": missing_english(source)}


def run(files=None) -> tuple:
    """Audit the screens, and say which of them fail the gate. Returns (rows, failures)."""
    listed = registry()
    translated = set(listed["translated"])
    pending = set(listed["pending"])
    rows = []
    failures = []
    for path in (files or screen_files()):
        row = audit(Path(path))
        row["registered"] = row["file"] in translated or row["file"] in pending
        row["gated"] = row["file"] in translated
        rows.append(row)
        if not row["registered"]:
            failures.append(f"{row['file']}: not in checks/ui_text_registry.json - register it "
                            f"as translated (and make it so) or as pending")
        elif row["gated"]:
            if row["words"]:
                first = row["words"][0]
                failures.append(f"{row['file']}: {len(row['words'])} hard-coded English "
                                f"sentence(s), first at line {first['line']}: {first['text']!r}")
            if row["keys_without_arabic"]:
                failures.append(f"{row['file']}: {len(row['keys_without_arabic'])} key(s) with no "
                                f"Arabic: {', '.join(row['keys_without_arabic'][:5])}")
            if row["keys_without_english"]:
                failures.append(f"{row['file']}: {len(row['keys_without_english'])} key(s) the table "
                                f"does not know at all (they show as themselves): "
                                f"{', '.join(row['keys_without_english'][:5])}")
    return rows, failures


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Audit the screens' words and their Arabic.")
    parser.add_argument("--file", action="append", help="one file instead of every screen")
    args = parser.parse_args(argv)
    files = [Path(item) for item in args.file] if args.file else None
    rows, failures = run(files)
    for row in rows:
        state = "translated" if row["gated"] else ("pending" if row["registered"] else "UNREGISTERED")
        print(f"{row['file']}: {state}, {len(row['words'])} hard-coded, "
              f"{len(row['keys_without_arabic'])} without Arabic, "
              f"{len(row['keys_without_english'])} unknown keys")
    if failures:
        print("\nFAILED:")
        for line in failures:
            print(" -", line)
        return 1
    print("\nOK: every gated screen reads from the sentence table and has Arabic.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
