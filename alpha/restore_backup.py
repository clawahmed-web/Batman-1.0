"""Back up an install, check a backup, or put one back - from the command line.

``--backup`` copies everything the install owns into a new snapshot folder.
``--check`` (the default) checks a snapshot against its own record and changes nothing.
``--restore`` puts a checked snapshot back, keeping the state it replaces under
``old/<version>/pre-restore``.

The exit code says what happened, because the installer calls this and shows the
result: 0 done or nothing to do, 1 done but something still failing, 2 the install
cannot be looked at, 3 the backup cannot be trusted.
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

from core import install_backup as backup


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Back up, check or restore a BATMAN install.")
    parser.add_argument("--target", default=None, help="install folder (default: the per-user folder)")
    parser.add_argument("--backup-to", default=None, help="folder for a new snapshot")
    parser.add_argument("--snapshot", default=None, help="the snapshot folder to check or restore")
    parser.add_argument("--backup", action="store_true", help="take a new snapshot")
    parser.add_argument("--check", action="store_true", help="only check a snapshot (default)")
    parser.add_argument("--restore", action="store_true", help="put a checked snapshot back")
    args = parser.parse_args(argv)

    target = Path(args.target) if args.target else None
    if target is None:
        from core import installer
        target = installer.default_target()

    try:
        if args.backup:
            result = backup.create(target, args.backup_to)
            print(f"Backed up {result['files']} file(s), {result['bytes'] / (1024 ** 2):.1f} MB, "
                  f"version {result['version']} to {result['destination']}")
            return 0
        if args.restore:
            if not args.snapshot:
                print("A restore needs --snapshot: the folder holding the backup.", file=sys.stderr)
                return 3
            result = backup.restore(args.snapshot, target)
            print(f"Restored {result['files_restored']} file(s) of version {result['version']} into "
                  f"{result['target']}")
            if result["pre_restore"]:
                print(f"What it replaced is kept in {result['pre_restore']}")
            return 0
        if not args.snapshot:
            print("A check needs --snapshot: the folder holding the backup.", file=sys.stderr)
            return 3
        check = backup.verify(args.snapshot)
        if check["ok"]:
            print(f"The backup is intact: {check['files']} file(s), version {check['version']}, "
                  f"taken {check['created']}")
            return 0
        print(f"The backup cannot be trusted: {len(check['missing'])} file(s) missing, "
              f"{len(check['changed'])} changed.", file=sys.stderr)
        for path in check["missing"][:10]:
            print(f"  missing: {path}", file=sys.stderr)
        for path in check["changed"][:10]:
            print(f"  changed: {path}", file=sys.stderr)
        return 3
    except backup.BackupError as exc:
        print(f"Cannot continue: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
