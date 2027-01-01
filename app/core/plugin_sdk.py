"""Plugins as data: a manifest that says what a plugin is and what it may do.

The matrix asks for a Developer Platform - SDK, plugin templates, documentation - and
none of it exists. The piece that decides whether a plugin is safe to load is its
manifest, and that can be built and tested tonight without a marketplace.

The rules:

* a plugin is a folder with ``plugin.json`` and the entry file it names;
* the manifest says the name, the version, the entry, a description and the
  capabilities the plugin needs - from the same vocabulary the built-in tools use, so
  a plugin cannot invent a permission;
* the entry has to sit inside the plugin's own folder: a manifest that points outside
  it is refused, not resolved;
* a capability that deletes files, runs commands or sends messages needs
  ``"approval": true`` in the manifest, because the plugin is asking for something a
  person has to agree to;
* ``scaffold`` writes a template that already passes validation, and refuses to write
  over a folder that is already there - nothing is deleted, here or anywhere.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from core import capabilities

MANIFEST_NAME = "plugin.json"
TEMPLATE_ENTRY = "plugin.py"
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
VERSION_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")
REQUIRED = ("name", "version", "entry", "description", "capabilities")


class PluginError(RuntimeError):
    """The plugin cannot be read, cannot be trusted, or cannot be scaffolded."""


def _inside(folder: Path, relative: str) -> Path:
    candidate = (folder / relative).resolve()
    folder = folder.resolve()
    if candidate == folder or folder not in candidate.parents:
        raise PluginError(f"the entry {relative!r} is outside the plugin folder")
    return candidate


def validate(folder) -> dict:
    """Read and check a plugin folder, or raise with the first thing that is wrong."""
    folder = Path(folder)
    path = folder / MANIFEST_NAME
    if not path.is_file():
        raise PluginError(f"there is no {MANIFEST_NAME} in {folder}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PluginError(f"the plugin manifest cannot be read: {exc}") from exc
    if not isinstance(manifest, dict):
        raise PluginError("the plugin manifest has to be a mapping")
    missing = [field for field in REQUIRED if field not in manifest]
    if missing:
        raise PluginError("the plugin manifest is missing: " + ", ".join(missing))
    if not NAME_PATTERN.match(str(manifest["name"])):
        raise PluginError("the plugin name has to be lower case letters, digits, - or _")
    if not VERSION_PATTERN.match(str(manifest["version"])):
        raise PluginError("the plugin version has to look like 1.0.0")
    if not str(manifest["description"]).strip():
        raise PluginError("the plugin needs a description")
    entry = _inside(folder, str(manifest["entry"]))
    if not entry.is_file():
        raise PluginError(f"the entry file does not exist: {manifest['entry']}")
    declared = manifest["capabilities"]
    if not isinstance(declared, list) or not declared:
        raise PluginError("a plugin has to declare the capabilities it needs")
    unknown = sorted(set(declared) - capabilities.CAPABILITIES)
    if unknown:
        raise PluginError("the plugin asks for capabilities that do not exist: "
                          + ", ".join(unknown))
    dangerous = sorted(set(declared) & capabilities.DANGEROUS)
    if dangerous and manifest.get("approval") is not True:
        raise PluginError("the plugin asks for " + ", ".join(dangerous)
                          + ", so its manifest has to say \"approval\": true")
    return manifest


TEMPLATE_MANIFEST = {
    "name": "example_plugin",
    "version": "0.1.0",
    "entry": TEMPLATE_ENTRY,
    "description": "What this plugin does, in one line.",
    "capabilities": ["read_files"],
    "approval": False,
}

TEMPLATE_ENTRY_TEXT = '''"""An example plugin: one tool, one handler, nothing hidden."""
from __future__ import annotations


def run(parameters: dict) -> str:
    """Called with what the assistant passed. Return what should be said back."""
    return "the plugin ran"


TOOL = {
    "name": "example_plugin",
    "description": "What this plugin does, in one line.",
    "parameters": {"type": "OBJECT", "properties": {}},
    "handler": run,
}
'''

TEMPLATE_README = """# {name}

{description}

## What it may do

{capabilities}

## How it is loaded

Drop this folder into the app's plugins folder. The manifest is checked before
anything runs: an unknown capability, an entry outside this folder, or a dangerous
capability without `"approval": true` stops it from loading.
"""


def check_name(name: str) -> str:
    """The name has to be one this app can load, and that is decided before anything is written."""
    name = str(name or "")
    if not NAME_PATTERN.match(name):
        raise PluginError("the plugin name has to be lower case letters, digits, - or _ "
                          f"(got {name!r})")
    return name


def scaffold(folder, *, name: str, description: str, capabilities_wanted=("read_files",)) -> dict:
    """Write a plugin template that already validates. Refuses to write over a folder.

    Everything is checked before the folder is made. A refused name or a capability that does not
    exist must not leave an empty folder behind: a folder that appeared for a request that was
    refused is a change nobody asked for.
    """
    folder = Path(folder)
    check_name(name)
    if not str(description or "").strip():
        raise PluginError("the plugin needs a description")
    unknown = sorted(set(capabilities_wanted) - capabilities.CAPABILITIES)
    if unknown:
        raise PluginError("the plugin asks for capabilities that do not exist: "
                          + ", ".join(unknown))
    if folder.exists() and any(folder.iterdir()):
        raise PluginError(f"{folder} already has something in it; refusing to write over it")
    manifest = dict(TEMPLATE_MANIFEST)
    manifest["name"] = name
    manifest["description"] = description
    manifest["capabilities"] = list(capabilities_wanted)
    manifest["approval"] = bool(set(capabilities_wanted) & capabilities.DANGEROUS)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (folder / TEMPLATE_ENTRY).write_text(TEMPLATE_ENTRY_TEXT, encoding="utf-8")
    (folder / "README.md").write_text(
        TEMPLATE_README.format(name=name, description=description,
                              capabilities=", ".join(capabilities_wanted)),
        encoding="utf-8")
    validate(folder)
    return manifest
