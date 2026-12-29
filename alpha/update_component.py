"""Update one component of an install from a bundle, or say what that would do.

``--check`` (the default) verifies the bundle and prints what it would change, and
changes nothing. ``--apply`` carries it out, keeping every replaced file under
``old/<version>/<component>/``.

The exit code says what happened: 0 nothing to do or done, 2 the install cannot be
looked at, 3 the bundle cannot be trusted or cannot be applied here.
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

from core import component_update, install_manifest


def describe(plan: dict) -> list[str]:
    lines = [f"{plan['component']} {plan['from_version'] or '(not installed)'} -> {plan['to_version']}"]
    for label, key in (("added", "added"), ("replaced", "replaced"), ("unchanged", "unchanged")):
        for path in plan[key]:
            lines.append(f"  [{label}] {path}")
    for path in plan["absent"]:
        lines.append(f"  [kept, not in this bundle] {path}")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Update one component of a BATMAN install from a bundle.")
    parser.add_argument("--target", default=None, help="install folder (default: the per-user folder)")
    parser.add_argument("--bundle", required=True, help="folder holding component.json and its files")
    parser.add_argument("--check", action="store_true", help="only say what would happen (default)")
    parser.add_argument("--apply", action="store_true", help="carry out the update")
    args = parser.parse_args(argv)

    target = Path(args.target) if args.target else None
    if target is None:
        from core import installer
        target = installer.default_target()

    try:
        plan = component_update.plan(target, args.bundle)
    except install_manifest.ManifestError as exc:
        print(f"The install cannot be read: {exc}", file=sys.stderr)
        return 2
    except component_update.ComponentError as exc:
        print(f"Cannot continue: {exc}", file=sys.stderr)
        return 3

    for line in describe(plan):
        print(line)
    if not args.apply:
        print(f"{len(plan['added'])} added, {len(plan['replaced'])} replaced, "
              f"{len(plan['unchanged'])} unchanged. Nothing was changed.")
        return 0
    try:
        result = component_update.apply(plan, args.bundle)
    except component_update.ComponentError as exc:
        print(f"The update stopped: {exc}", file=sys.stderr)
        return 3
    print(f"Updated {result['component']} to {result['version']}: "
          f"{result['files_written']} file(s) written, {len(result['kept'])} kept in old/. "
          f"Journal: {result['journal']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
