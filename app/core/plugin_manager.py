"""Installing, enabling, disabling and removing plugins - without ever deleting data.

The SDK says what a plugin is. This says what has happened to it: which plugins are
installed, which are on, which permissions were actually granted, and what to do when
one is switched off or taken out.

The rules, and they are the whole point of the module:

* installing copies the plugin into the app's own plugins folder, so a plugin cannot
  keep pointing at wherever it was unpacked;
* a plugin is installed switched off. Turning it on is a separate, deliberate step;
* the capabilities granted are recorded separately from the ones the manifest asks
  for, so a permission can be taken back without touching the plugin's files;
* taking a permission back never disables the plugin and never removes its data - the
  plugin simply cannot do that thing any more;
* removing a plugin moves its folder into ``old/`` and keeps its data folder where it
  is. Nothing is deleted, here or anywhere, so a removal can be undone by hand;
* the registry is written atomically, so a crash cannot leave half a plugin list.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from core import capabilities, plugin_sdk

REGISTRY_NAME = "plugins.json"
PLUGINS_FOLDER = "plugins"
DATA_FOLDER = "data"
OLD_FOLDER = "old"


class PluginManagerError(RuntimeError):
    """The manager was asked to do something it will not do."""


def _state(state_dir) -> Path:
    folder = Path(state_dir)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _registry_path(state_dir) -> Path:
    return _state(state_dir) / REGISTRY_NAME


def _read_registry(state_dir) -> dict:
    path = _registry_path(state_dir)
    if not path.is_file():
        return {"plugins": {}}
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PluginManagerError(f"the plugin registry cannot be read: {exc}") from exc
    if not isinstance(body, dict) or not isinstance(body.get("plugins"), dict):
        raise PluginManagerError("the plugin registry is not shaped like a registry")
    return body


def _write_registry(state_dir, body: dict) -> None:
    """Write the registry through a temporary file, so a crash leaves the old one."""
    path = _registry_path(state_dir)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    os.replace(temporary, path)


def _entry(body: dict, name: str) -> dict:
    plugins = body["plugins"]
    if name not in plugins:
        raise PluginManagerError(f"no plugin called {name!r} is installed")
    return plugins[name]


def data_folder(state_dir, name: str) -> Path:
    """Where a plugin keeps what it knows. Created once, never removed by this module."""
    folder = _state(state_dir) / DATA_FOLDER / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def install(state_dir, source_folder) -> dict:
    """Check a plugin folder, copy it in, and record it switched off."""
    source = Path(source_folder)
    manifest = plugin_sdk.validate(source)
    name = manifest["name"]
    body = _read_registry(state_dir)
    existing = body["plugins"].get(name)
    if existing is not None:
        raise PluginManagerError(f"{name!r} is already installed"
                                 f" ({existing.get('version')}); remove it first")
    destination = _state(state_dir) / PLUGINS_FOLDER / name
    if destination.exists():
        raise PluginManagerError(f"{destination} already exists; refusing to write over it")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, destination)
    entry = {
        "version": manifest["version"],
        "folder": str(destination),
        "declared": sorted(manifest["capabilities"]),
        # Nothing is granted at install time: switching on is a separate decision.
        "granted": [],
        "enabled": False,
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    body["plugins"][name] = entry
    _write_registry(state_dir, body)
    data_folder(state_dir, name)
    return dict(entry, name=name)


def enable(state_dir, name: str) -> dict:
    """Switch a plugin on. It has to be installed and its files have to still be there."""
    body = _read_registry(state_dir)
    entry = _entry(body, name)
    folder = Path(entry["folder"])
    if not folder.is_dir():
        raise PluginManagerError(f"the files for {name!r} are missing from {folder}")
    plugin_sdk.validate(folder)
    entry["enabled"] = True
    _write_registry(state_dir, body)
    return dict(entry, name=name)


def disable(state_dir, name: str) -> dict:
    """Switch a plugin off. Its files, permissions and data stay exactly as they are."""
    body = _read_registry(state_dir)
    entry = _entry(body, name)
    entry["enabled"] = False
    _write_registry(state_dir, body)
    return dict(entry, name=name)


def grant(state_dir, name: str, capability: str, *, approved: bool = False) -> dict:
    """Give a plugin one of the permissions its manifest asked for."""
    if capability not in capabilities.CAPABILITIES:
        raise PluginManagerError(f"{capability!r} is not a capability that exists")
    body = _read_registry(state_dir)
    entry = _entry(body, name)
    if capability not in entry["declared"]:
        raise PluginManagerError(f"{name!r} never asked for {capability!r}")
    if capability in capabilities.DANGEROUS and not approved:
        raise PluginManagerError(f"{capability!r} needs a person to approve it, every time")
    granted = set(entry["granted"])
    granted.add(capability)
    entry["granted"] = sorted(granted)
    _write_registry(state_dir, body)
    return dict(entry, name=name)


def revoke(state_dir, name: str, capability: str) -> dict:
    """Take one permission back. The plugin stays installed, and its data stays put."""
    body = _read_registry(state_dir)
    entry = _entry(body, name)
    if capability not in entry["granted"]:
        raise PluginManagerError(f"{name!r} does not have {capability!r}")
    entry["granted"] = sorted(set(entry["granted"]) - {capability})
    _write_registry(state_dir, body)
    return dict(entry, name=name)


def may(state_dir, name: str, capability: str) -> bool:
    """Whether the plugin is on and has been granted this capability."""
    entry = _read_registry(state_dir)["plugins"].get(name)
    if entry is None or not entry.get("enabled"):
        return False
    return capability in entry.get("granted", ())


def remove(state_dir, name: str) -> dict:
    """Take a plugin out: its folder goes to ``old/``, its data stays where it is."""
    body = _read_registry(state_dir)
    entry = _entry(body, name)
    folder = Path(entry["folder"])
    moved_to = None
    if folder.is_dir():
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        target = _state(state_dir) / OLD_FOLDER / f"{name}-{stamp}"
        target.parent.mkdir(parents=True, exist_ok=True)
        suffix = 1
        while target.exists():
            suffix += 1
            target = target.with_name(f"{name}-{stamp}-{suffix}")
        shutil.move(str(folder), str(target))
        moved_to = str(target)
    entry["enabled"] = False
    entry["granted"] = []
    entry["removed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    entry["moved_to"] = moved_to
    entry["data_kept"] = str(data_folder(state_dir, name))
    _write_registry(state_dir, body)
    return dict(entry, name=name)


def installed(state_dir) -> list[dict]:
    """Every plugin the registry knows about, in name order."""
    body = _read_registry(state_dir)
    return [dict(entry, name=name) for name, entry in sorted(body["plugins"].items())]


def active(state_dir) -> list[dict]:
    """Only the plugins that are switched on."""
    return [entry for entry in installed(state_dir) if entry.get("enabled")]


def actions_for(entry: dict) -> dict:
    """Which of enable, disable and remove make sense for one plugin, and why not.

    A screen should not decide this itself: the reasons live next to the rules. A plugin whose
    folder is gone cannot be switched on, one that is already on need not be switched on again,
    and one already moved into ``old/`` cannot be removed twice.
    """
    folder = Path(str(entry.get("folder") or ""))
    enabled = bool(entry.get("enabled"))
    moved = bool(entry.get("moved_to"))
    present = bool(str(folder)) and folder.is_dir()
    return {
        "enable": ({"allowed": True, "reason": ""} if present and not enabled and not moved else
                   {"allowed": False,
                    "reason": ("its files are not on this machine any more" if not present else
                               "it is already switched on" if enabled else
                               "it was removed; install it again")}),
        "disable": ({"allowed": True, "reason": ""} if enabled else
                    {"allowed": False, "reason": "it is not switched on"}),
        "remove": ({"allowed": True, "reason": ""} if present and not moved else
                   {"allowed": False,
                    "reason": "its folder is already in old/" if moved else
                              "its files are not on this machine any more"}),
    }
