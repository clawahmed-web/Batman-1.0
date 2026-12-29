"""Repair an installed copy from the command line, or from the installer's button.

``--check`` (the default) prints what a repair would do and changes nothing.
``--apply`` carries it out and writes ``repair-report.json`` next to the install.

The exit code says what happened, because the installer calls this and shows the
result: 0 nothing to do or repaired, 1 repaired with something still failing,
2 the install cannot be looked at, 3 the payload cannot supply what is needed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# The scripts in this folder are run as ``python alpha/<script>.py`` from the
# repository root, and also imported by the tests. Python puts ``alpha/`` on the
# path in the first case and ``app/`` in the second, so ``from core import ...``
# only worked one way. Put ``app/`` on the path here, once, before the import.
_APP_DIR = Path(__file__).resolve().parent.parent / "app"
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from core import installer, installer_repair as repair


def describe(actions: list[dict]) -> list[str]:
    lines = []
    for action in actions:
        mark = {
            repair.RESTORE: "will restore",
            repair.NEED_BUNDLE: "needs the bundle",
            repair.REPORT_ONLY: "reported only",
        }.get(action["action"], action["action"])
        size = action.get("bytes")
        suffix = f" ({size / (1024 ** 2):.1f} MB)" if size else ""
        lines.append(f"[{mark}] {action['path']}{suffix} - {action['what']}")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Repair a BATMAN install from its payload.")
    parser.add_argument("--target", default=None, help="install folder (default: the per-user folder)")
    parser.add_argument("--payload", required=True, help="folder holding the payload the installer carried")
    parser.add_argument("--check", action="store_true", help="only say what would happen (default)")
    parser.add_argument("--apply", action="store_true", help="carry out the repair")
    args = parser.parse_args(argv)

    target = Path(args.target) if args.target else installer.default_target()
    payload = Path(args.payload)
    try:
        inspected = repair.inspect(target)
    except repair.RepairError as exc:
        print(f"Cannot look at the install: {exc}", file=sys.stderr)
        return 2

    if inspected["status"] == "ok":
        print(f"Nothing to repair in {target}.")
        return 0
    if inspected["status"] == "no-manifest":
        print(f"{target} has no install record; it is an unfinished install, not a broken one.")
    elif inspected["status"] == "bad-manifest":
        print(f"The install record in {target} cannot be trusted: {inspected.get('reason', '')}")

    actions = repair.plan(inspected, payload)
    for line in describe(actions):
        print(line)
    restorable = [item for item in actions if item["action"] == repair.RESTORE]
    needed = [item for item in actions if item["action"] == repair.NEED_BUNDLE]
    if not args.apply:
        print(f"{len(restorable)} file(s) can be restored, {len(needed)} need the bundle again. Nothing was changed.")
        return 0 if not needed else 3
    if not restorable:
        print("Nothing can be restored from this payload.")
        return 3
    result = repair.apply(inspected, actions, payload)
    print(f"Restored {len(result['restored'])} file(s). Report: {result['report']}")
    if result["failed"]:
        for item in result["failed"]:
            print(f"Failed: {item['path']} - {item['error']}", file=sys.stderr)
        return 1
    return 0 if not result["not-restored"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
