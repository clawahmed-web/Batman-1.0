"""Install the payload into a per-user folder, in one step, with no internet.

An install is a plan and then an apply, so the user can be shown exactly what will
be written before anything is:

* the target is a per-user folder (``LOCALAPPDATA/BATMAN`` on Windows,
  ``~/.local/share/BATMAN`` elsewhere) - never a system folder, so no elevation;
* every file is copied from the payload that came with the installer; nothing is
  downloaded, and this module imports nothing that can reach the network;
* the install writes ``install-manifest.json`` last, so an interrupted install has
  no manifest and Repair treats it as an unfinished install rather than a broken
  one;
* a copy that already holds another version is refused unless the caller says
  ``upgrade=True``, so an install never downgrades silently.

Files that are not in the manifest belong to the user. They are never overwritten
by a copy the payload does not contain, and never deleted.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from core import install_manifest

APP_FOLDER = "BATMAN"
PAYLOAD_FOLDER = "payload"


class InstallError(RuntimeError):
    """The install cannot go ahead, and nothing has been written."""


def _home() -> Path:
    """The user's home folder, without trusting that the environment has one."""
    profile = os.environ.get("USERPROFILE") or os.environ.get("HOME")
    if profile:
        return Path(profile)
    try:
        return Path.home()
    except RuntimeError:
        return Path(os.getcwd())


def default_target() -> Path:
    """The per-user install folder. No admin rights, no system paths."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / APP_FOLDER
    if sys.platform.startswith("win"):
        return _home() / "AppData" / "Local" / APP_FOLDER
    return _home() / ".local" / "share" / APP_FOLDER


def _inside(root: Path, path: Path) -> Path:
    root = root.resolve()
    resolved = path.resolve()
    if resolved != root and root not in resolved.parents:
        raise InstallError(f"path escapes its root: {path}")
    return resolved


COMPONENTS = ("app", "assets", "models")


def _component(relative: str) -> str:
    """Which component a payload path belongs to, from its top folder."""
    top = relative.split("/", 1)[0]
    return top if top in COMPONENTS else "app"


def plan(payload_root, target=None, *, version: str = "1.0", upgrade: bool = False,
         acceptance=None) -> dict:
    """What an install would write, without writing anything.

    Returns ``{"target", "version", "files", "install_version", "upgrade"}`` where
    ``files`` is the manifest entry list in payload order.

    Model files are not installed on a nod: every model the payload carries has to
    appear in ``acceptance`` (the SHA-256 the user was shown and agreed to). Without
    that, the plan is refused, so a bundle can never smuggle a model past the gate.
    """
    payload_root = Path(payload_root)
    if not payload_root.is_dir():
        raise InstallError(f"the payload folder is missing: {payload_root}")
    target = Path(target) if target is not None else default_target()
    payload_root = payload_root.resolve()
    if target.resolve() == payload_root or payload_root in target.resolve().parents:
        raise InstallError("the install target cannot be inside the payload")

    entries = []
    for path in sorted(payload_root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(payload_root).as_posix()
        if relative == install_manifest.MANIFEST_NAME:
            continue
        entries.append({
            "path": relative,
            "size": _inside(payload_root, path).stat().st_size,
            "sha256": install_manifest.file_digest(path),
            "version": version,
            "component": _component(relative),
        })
    if not entries:
        raise InstallError("the payload is empty")

    accepted = set(acceptance or ())
    refused = [entry["path"] for entry in entries
               if entry["component"] == "models" and entry["sha256"] not in accepted]
    if refused:
        raise InstallError(
            "these model files were not accepted by the user, so nothing is installed: "
            + ", ".join(refused)
        )

    installed_version = None
    manifest_path = target / install_manifest.MANIFEST_NAME
    if manifest_path.is_file():
        try:
            existing = install_manifest.read(manifest_path)
        except install_manifest.ManifestError:
            existing = None
        if existing is not None:
            installed_version = next(
                (item.get("version") for item in existing.get("files", []) if item.get("version")),
                None,
            )
    if installed_version is not None and installed_version != version and not upgrade:
        raise InstallError(
            f"this folder already holds version {installed_version}; "
            f"installing {version} over it needs upgrade=True"
        )
    return {
        "target": str(target),
        "version": version,
        "install_version": installed_version,
        "upgrade": bool(installed_version is not None),
        "files": entries,
    }


def apply(install_plan: dict, payload_root) -> dict:
    """Carry out a plan: copy every payload file, then write the manifest last."""
    payload_root = Path(payload_root)
    target = Path(install_plan["target"])
    target.mkdir(parents=True, exist_ok=True)
    written = 0
    for entry in install_plan["files"]:
        source = _inside(payload_root, payload_root / entry["path"])
        destination = target / entry["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        shutil.copyfile(source, temporary)
        os.replace(temporary, destination)
        written += 1
    manifest = {
        "version": install_manifest.MANIFEST_VERSION,
        "files": install_plan["files"],
    }
    install_manifest.write(target / install_manifest.MANIFEST_NAME, manifest)
    return {
        "target": str(target),
        "version": install_plan["version"],
        "files_written": written,
        "manifest": str(target / install_manifest.MANIFEST_NAME),
    }


def install(payload_root, target=None, *, version: str = "1.0", upgrade: bool = False,
            acceptance=None) -> dict:
    """Plan and apply in one call, which is what the installer's button does."""
    return apply(
        plan(payload_root, target, version=version, upgrade=upgrade, acceptance=acceptance),
        payload_root,
    )
