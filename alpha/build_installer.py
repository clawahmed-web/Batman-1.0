"""Build the one-file installer: one payload, one spec, one reproducible plan.

The build has three steps and each one is a function here so it can be tested
without PyInstaller:

1. ``payload`` - the files that go inside the installer, taken from the source
   tree by component, each with its hash.
2. ``plan`` - a deterministic record of that payload plus the build settings
   (version, entry script, source date). Two runs on the same tree produce the
   same bytes, which is what makes a build comparable.
3. ``spec_text`` - the PyInstaller spec for a onefile build that carries the
   payload as data files.

Nothing here downloads anything: the payload has to be on disk before the build
starts, because the installer must work with no internet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path, PurePosixPath

# The scripts in this folder are run as ``python alpha/<script>.py`` from the
# repository root, and also imported by the tests. Python puts ``alpha/`` on the
# path in the first case and ``app/`` in the second, so ``from core import ...``
# only worked one way. Put ``app/`` on the path here, once, before the import.
_APP_DIR = Path(__file__).resolve().parent.parent / "app"
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from core import install_manifest

ENTRY_SCRIPT = "app/main.py"
APP_NAME = "BATMAN"
PAYLOAD_COMPONENTS = ("app", "assets", "models")
DEFAULT_EPOCH = 1767225600  # 2026-01-01T00:00:00Z, fixed so timestamps do not drift
SKIPPED_FOLDER = "__pycache__"
SKIPPED_SUFFIXES = (".pyc", ".pyo")


class BuildError(RuntimeError):
    """The tree cannot produce a payload, or the plan was asked for something unsafe."""


def _inside(source: Path, path: Path) -> Path:
    source = source.resolve()
    resolved = path.resolve()
    if resolved != source and source not in resolved.parents:
        raise BuildError(f"payload file escapes the source tree: {path}")
    return resolved


def payload(source_root, components=PAYLOAD_COMPONENTS) -> list[dict]:
    """Every file of every component, sorted, with its size and hash.

    Compiled Python is not payload: ``__pycache__`` folders and ``.pyc``/``.pyo``
    files are skipped, so a tree that has been run in carries exactly the same
    payload as a fresh checkout and two builds of the same source agree. They are
    also the wrong thing to ship - the interpreter makes its own on first import,
    and a stale one can shadow the source it came from.
    """
    source = Path(source_root)
    if not (source / ENTRY_SCRIPT).is_file():
        raise BuildError(f"the entry script is missing: {ENTRY_SCRIPT}")
    files = []
    for name in components:
        folder = source / name
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            if SKIPPED_FOLDER in path.parts or path.suffix in SKIPPED_SUFFIXES:
                continue
            resolved = _inside(source, path)
            files.append({
                "path": path.relative_to(source).as_posix(),
                "component": name,
                "size": resolved.stat().st_size,
                "sha256": install_manifest.file_digest(resolved),
            })
    if not files:
        raise BuildError("the payload is empty")
    return sorted(files, key=lambda item: item["path"])


def plan(source_root, *, version: str, epoch: int | None = None,
         components=PAYLOAD_COMPONENTS) -> dict:
    """The build plan: payload, entry, version and a fixed timestamp."""
    files = payload(source_root, components)
    body = {
        "app": APP_NAME,
        "entry": ENTRY_SCRIPT,
        "version": version,
        "source_date_epoch": int(DEFAULT_EPOCH if epoch is None else epoch),
        "components": list(components),
        "files": files,
        "total_bytes": sum(item["size"] for item in files),
    }
    body["digest"] = plan_digest(body)
    return body


def canonical(body: dict) -> bytes:
    """The bytes the plan digest covers: no timestamp drift, stable key order."""
    trimmed = {key: value for key, value in body.items() if key != "digest"}
    return json.dumps(trimmed, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def plan_digest(body: dict) -> str:
    return hashlib.sha256(canonical(body)).hexdigest()


def write_plan(path, body: dict) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def spec_text(body: dict) -> str:
    """A PyInstaller spec for a onefile build that carries the payload as data.

    The spec is text on purpose: it can be read and diffed, and the plan digest is
    written into it so a built binary can be traced back to the plan it came from.

    Every path in it is built from ``SPECPATH``, the folder PyInstaller puts the spec
    in, and every relative path is written with forward slashes. Without that, a
    relative entry script was looked for next to the spec (``build/app/main.py``) and
    a folder written with backslashes on Windows came out as an escape sequence.
    """
    datas = []
    for item in body["files"]:
        relative = item["path"].replace("\\", "/")
        parent = str(PurePosixPath(relative).parent)
        folder = "." if parent in ("", ".") else parent
        datas.append(f"    (_src({relative!r}), {folder!r}),")
    entry = body["entry"].replace("\\", "/")
    lines = [
        "# Generated by alpha/build_installer.py - do not edit by hand.",
        f"# plan digest: {body['digest']}",
        f"# version: {body['version']}",
        "import os",
        "",
        "# The spec sits in the folder the build wrote it to, one level under the tree.",
        "ROOT = os.path.dirname(os.path.abspath(SPECPATH))",
        "",
        "",
        "def _src(relative):",
        "    \"\"\"A payload file, named the same way on every system.\"\"\"",
        "    return os.path.join(ROOT, *relative.split('/'))",
        "",
        "",
        "block_cipher = None",
        "",
        "a = Analysis(",
        f"    [_src({entry!r})],",
        "    pathex=[_src('app')],",
        "    binaries=[],",
        "    datas=[",
        *datas,
        "    ],",
        "    hiddenimports=['PyQt6.QtCore', 'PyQt6.QtGui', 'PyQt6.QtWidgets'],",
        "    hookspath=[],",
        "    runtime_hooks=[],",
        "    excludes=[],",
        "    noarchive=False,",
        ")",
        "pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)",
        "exe = EXE(",
        "    pyz,",
        "    a.scripts,",
        "    a.binaries,",
        "    a.zipfiles,",
        "    a.datas,",
        "    [],",
        f"    name={body['app']!r},",
        "    debug=False,",
        "    strip=False,",
        "    upx=False,",
        "    runtime_tmpdir=None,",
        "    console=False,",
        "    onefile=True,",
        ")",
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Plan and describe the BATMAN installer build.")
    parser.add_argument("--source", default=".", help="source tree root")
    parser.add_argument("--version", required=True)
    parser.add_argument("--epoch", type=int, default=None)
    parser.add_argument("--plan", help="write the build plan to this file")
    parser.add_argument("--spec", help="write the PyInstaller spec to this file")
    parser.add_argument("--summary", action="store_true", help="print a short summary")
    args = parser.parse_args(argv)
    try:
        body = plan(args.source, version=args.version, epoch=args.epoch)
    except BuildError as exc:
        print(f"cannot build a payload: {exc}", file=sys.stderr)
        return 2
    if args.plan:
        write_plan(args.plan, body)
    if args.spec:
        Path(args.spec).write_text(spec_text(body), encoding="utf-8")
    if args.summary or not (args.plan or args.spec):
        megabytes = body["total_bytes"] / (1024 ** 2)
        print(f"{body['app']} {body['version']}: {len(body['files'])} files, {megabytes:.1f} MB")
        print(f"plan digest: {body['digest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
