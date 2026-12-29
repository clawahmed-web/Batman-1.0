"""Repair an installed copy of the mode from the command line.

``--check`` (the default) only prints what a repair would do; ``--apply`` carries out
the safe steps. Nothing is deleted: a broken file is set aside as ``.broken`` and a
good copy is taken from the ``.old`` an update kept. The mode has to be unlocked,
because repair reads the mode's own files.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# The scripts in this folder are run as ``python alpha/<script>.py`` from the
# repository root, and also imported by the tests. Python puts ``alpha/`` on the
# path in the first case and ``app/`` in the second, so ``from core import ...``
# only worked one way. Put ``app/`` on the path here, once, before the import.
_APP_DIR = Path(__file__).resolve().parent.parent / "app"
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from core import adult_mode_repair as repair


def describe(actions: list[dict]) -> list[str]:
    """One readable line per step, with the unsafe ones marked."""
    lines = []
    for action in actions:
        mark = "ok" if action.get("safe") else "needs you"
        lines.append(f"[{mark}] {action.get('what', action.get('id'))}")
    return lines


def main(argv=None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    as_json = "--json" in argv
    apply = "--apply" in argv
    try:
        plan = repair.plan(repair.inspect())
    except Exception as exc:
        print(f"Repair cannot look at the mode's folder: {exc}")
        return 2
    if not plan:
        print("Nothing to repair.")
        return 0
    if as_json and not apply:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    for line in describe(plan):
        print(line)
    if not apply:
        print("Nothing was changed. Run again with --apply to carry out the safe steps.")
        return 0
    try:
        result = repair.apply(plan)
    except Exception as exc:
        print(f"Repair stopped: {exc}")
        return 1
    print(repair.report(result))
    if as_json:
        print(json.dumps({"done": [item.get("id") for item in result["done"]],
                          "refused": [item.get("id") for item in result["refused"]]},
                         ensure_ascii=False, indent=2))
    return 0 if not result["refused"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
