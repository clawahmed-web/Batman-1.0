"""The install manifest: what an installed copy owns, and what it does not.

The manifest is written once at install time and is the only thing Repair trusts.
For every file the installer put down it records the relative path, the size, the
SHA-256, the version it came from and which component owns it (``app``, ``lib``,
``model``, ``asset``). Anything the manifest does not name is not the installer's
file, so Repair leaves it alone.

Two rules shape this module:

* A path is only ever a path inside the install root. Absolute paths, ``..`` and
  symlinks that resolve outside the root are refused, not silently skipped.
* The manifest carries its own digest, so a manifest that was edited by hand is
  reported as unreadable instead of being used to "repair" files with a bad hash.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

MANIFEST_NAME = "install-manifest.json"
MANIFEST_VERSION = 1
COMPONENTS = ("app", "lib", "model", "asset")
# A folder may be named in the plural (assets/, models/); the manifest records the
# canonical singular so one install reads the same everywhere.
FOLDER_COMPONENTS = {
    "app": "app", "lib": "lib",
    "model": "model", "models": "model",
    "asset": "asset", "assets": "asset",
}
CHUNK = 1024 * 1024

# What a verification found for one entry.
OK = "ok"
MISSING = "missing"
CORRUPT = "corrupt"
VERSION_DIFFERENT = "version-different"


class ManifestError(ValueError):
    """The manifest is unreadable, edited, or names something outside the root."""


def file_digest(path: Path) -> str:
    """SHA-256 of a file, read in chunks so a 2 GB model does not sit in memory."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _relative(path: str) -> str:
    """A safe relative path, or ManifestError. Never returns anything with ``..``."""
    text = str(path).replace("\\", "/").strip()
    if not text or text.startswith("/") or (len(text) > 1 and text[1] == ":"):
        raise ManifestError(f"not a relative path: {path!r}")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise ManifestError(f"path escapes the install root: {path!r}")
    return "/".join(parts)


def _inside(root: Path, relative: str) -> Path:
    """The absolute path for a manifest entry, refusing anything that escapes root."""
    root = Path(root).resolve()
    candidate = (root / relative).resolve()
    if candidate != root and root not in candidate.parents:
        raise ManifestError(f"path escapes the install root: {relative!r}")
    return candidate


def canonical(manifest: dict) -> bytes:
    """The bytes the manifest digest is taken over: stable key order, no whitespace."""
    body = {
        "version": manifest.get("version"),
        "files": sorted(manifest.get("files", []), key=lambda item: item.get("path", "")),
    }
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(manifest: dict) -> str:
    return hashlib.sha256(canonical(manifest)).hexdigest()


def build(root, entries=None, *, version: str = "1.0", components=COMPONENTS) -> dict:
    """A manifest for every file under ``root``, or only for ``entries``.

    ``entries`` is a list of relative paths; when it is given, only those files are
    recorded, which is how the installer records just the payload it laid down.
    """
    root = Path(root)
    if entries is None:
        paths = [path for path in root.rglob("*") if path.is_file() and not path.is_symlink()]
    else:
        paths = [_inside(root, _relative(item)) for item in entries]
    files = []
    for path in sorted(paths):
        # posix relative paths, because a Windows backslash in a manifest would make
        # the same install unreadable on Linux and vice versa
        relative = _relative(Path(path).resolve().relative_to(root.resolve()).as_posix())
        if relative == MANIFEST_NAME:
            continue
        top = relative.split("/", 1)[0]
        component = FOLDER_COMPONENTS.get(top, "app")
        if component not in components:
            component = "app"
        files.append({
            "path": relative,
            "size": path.stat().st_size,
            "sha256": file_digest(path),
            "version": version,
            "component": component,
        })
    manifest = {"version": MANIFEST_VERSION, "files": files}
    manifest["digest"] = digest(manifest)
    return manifest


def write(path, manifest: dict) -> Path:
    """Write the manifest next to the install, atomically, with its digest inside."""
    path = Path(path)
    if path.is_dir():
        path = path / MANIFEST_NAME
    manifest = dict(manifest)
    manifest["digest"] = digest(manifest)
    body = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(body + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def read(path) -> dict:
    """Read and check a manifest. A digest that does not match is an error."""
    path = Path(path)
    if path.is_dir():
        path = path / MANIFEST_NAME
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ManifestError(f"no manifest at {path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"manifest is not readable: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("version") != MANIFEST_VERSION:
        raise ManifestError("manifest is not a version 1 install manifest")
    files = manifest.get("files")
    if not isinstance(files, list):
        raise ManifestError("manifest has no file list")
    stored = manifest.pop("digest", None)
    expected = digest(manifest)
    manifest["digest"] = stored
    if stored != expected:
        raise ManifestError("manifest digest does not match its contents")
    for entry in files:
        if not isinstance(entry, dict) or "path" not in entry:
            raise ManifestError("manifest entry has no path")
        entry["path"] = _relative(entry["path"])
    return manifest


def verify(root, manifest: dict, *, version: str | None = None) -> dict:
    """Compare the install on disk with the manifest.

    Returns ``{"entries": [...], "counts": {...}, "owned": [...]}``. Every entry
    gets a state; a file the manifest names but that is not on disk is ``missing``,
    one whose size or hash differs is ``corrupt``, and one recorded under another
    version is ``version-different`` (a repair must not upgrade silently).
    """
    root = Path(root)
    entries = []
    counts = {OK: 0, MISSING: 0, CORRUPT: 0, VERSION_DIFFERENT: 0}
    for item in manifest.get("files", []):
        relative = item["path"]
        try:
            path = _inside(root, relative)
        except ManifestError:
            state = CORRUPT
            entries.append({"path": relative, "state": state, "reason": "path escapes the install root"})
            counts[state] += 1
            continue
        if not path.is_file() or path.is_symlink():
            state = MISSING
            entries.append({"path": relative, "state": state, "component": item.get("component")})
            counts[state] += 1
            continue
        if version is not None and item.get("version") not in (None, version):
            state = VERSION_DIFFERENT
            entries.append({"path": relative, "state": state, "component": item.get("component"),
                            "manifest_version": item.get("version"), "install_version": version})
            counts[state] += 1
            continue
        size = path.stat().st_size
        if size != item.get("size") or file_digest(path) != item.get("sha256"):
            state = CORRUPT
            entries.append({"path": relative, "state": state, "component": item.get("component")})
            counts[state] += 1
            continue
        entries.append({"path": relative, "state": OK, "component": item.get("component")})
        counts[OK] += 1
    owned = {item["path"] for item in manifest.get("files", [])}
    return {"entries": entries, "counts": counts, "owned": sorted(owned)}


def unowned(root, manifest: dict) -> list[str]:
    """Files under the install root that the manifest does not name.

    Repair never deletes these. They are reported so the user can see them.
    """
    root = Path(root)
    owned = {item["path"] for item in manifest.get("files", [])}
    found = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = _relative(Path(path).resolve().relative_to(root.resolve()).as_posix())
        if relative == MANIFEST_NAME or relative in owned:
            continue
        found.append(relative)
    return found
