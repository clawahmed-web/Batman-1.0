"""A marketplace of automations, read as data: what exists, what is safe, what is here.

The matrix asks for an Automation Marketplace and there is none. What a marketplace
actually needs before anything can be published or downloaded is an answer to three
questions, and those can be answered offline:

* what does the catalogue offer, and which entries are broken?
* is this entry safe to install, by the same rules the plugin loader already enforces?
* what is already installed on this machine?

The rules:

* the catalogue is one JSON file. A broken entry is reported with its name and the
  first thing wrong with it, and it never hides the entries around it;
* nothing is fetched. An entry whose source is a link says so: this module has no
  network, and pretending to install from a link would be a lie on screen;
* installing checks the plugin folder with `plugin_sdk.validate` before anything is
  copied, and a folder that is already installed is refused rather than overwritten;
* the digest is measured from the files, not taken from the catalogue, so a folder that
  does not match what the catalogue says is refused;
* nothing is deleted. A refused install copies nothing, and there is no uninstall here.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from core import plugin_sdk

CATALOGUE_NAME = "marketplace.json"
FIELDS = ("name", "version", "description", "capabilities", "source")


class MarketplaceError(RuntimeError):
    """The catalogue or the entry cannot be used, and the reason is in the message."""


def digest(folder) -> str:
    """One digest over every file in the folder, measured from the bytes on disk."""
    folder = Path(folder)
    if not folder.is_dir():
        raise MarketplaceError(f"there is no folder at {folder}")
    running = hashlib.sha256()
    for path in sorted(item for item in folder.rglob("*") if item.is_file()):
        running.update(str(path.relative_to(folder)).replace("\\", "/").encode("utf-8"))
        running.update(b"\0")
        running.update(path.read_bytes())
        running.update(b"\0")
    return running.hexdigest()


def _blank(name="", problem=""):
    """An entry with every key, so a broken one still has a shape the screen can draw."""
    return {"name": name, "version": "", "description": "", "capabilities": [],
            "source": "", "kind": "", "digest": "", "approval": False, "problem": problem}


def _entry(raw, folder: Path) -> dict:
    """One catalogue entry, or the reason it cannot be offered."""
    if not isinstance(raw, dict):
        return _blank(problem="the entry is not a mapping")
    name = str(raw.get("name") or "").strip()
    missing = [field for field in FIELDS if not raw.get(field)]
    if missing:
        return _blank(name, "the entry is missing: " + ", ".join(missing))
    source = str(raw["source"])
    kind = "link" if source.startswith(("http://", "https://")) else "folder"
    entry = {
        "name": name,
        "version": str(raw["version"]),
        "description": str(raw["description"]),
        "capabilities": list(raw["capabilities"]) if isinstance(raw["capabilities"], list) else [],
        "source": source,
        "kind": kind,
        "digest": str(raw.get("digest") or ""),
        "approval": raw.get("approval") is True,
        "problem": "",
    }
    if kind == "folder":
        entry["path"] = str((folder / source).resolve())
    return entry


def load(path) -> dict:
    """Read the catalogue. A broken entry comes back as a problem, not as an exception."""
    path = Path(path)
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"entries": [], "problems": [f"there is no catalogue at {path}"], "path": str(path)}
    except (OSError, json.JSONDecodeError) as exc:
        return {"entries": [], "problems": [f"the catalogue cannot be read: {exc}"],
                "path": str(path)}
    raw = body.get("automations") if isinstance(body, dict) else None
    if not isinstance(raw, list):
        return {"entries": [], "problems": ["the catalogue has no automations list"],
                "path": str(path)}
    entries, problems = [], []
    seen = set()
    for item in raw:
        entry = _entry(item, path.parent)
        if entry["name"] in seen:
            entry["problem"] = "the same name appears twice in the catalogue"
        seen.add(entry["name"])
        if entry["problem"]:
            problems.append(f"{entry['name'] or 'unnamed'}: {entry['problem']}")
        entries.append(entry)
    return {"entries": entries, "problems": problems, "path": str(path)}


def search(catalogue, query: str) -> list:
    """The entries whose name or description holds the words asked for."""
    words = [word for word in str(query or "").lower().split() if word]
    if not words:
        return list(catalogue.get("entries") or [])
    found = []
    for entry in catalogue.get("entries") or []:
        haystack = (entry["name"] + " " + entry.get("description", "")).lower()
        if all(word in haystack for word in words):
            found.append(entry)
    return found


def installed(plugins_dir) -> dict:
    """What is already in the plugins folder, and what is wrong with the rest."""
    folder = Path(plugins_dir)
    here, problems = [], []
    if not folder.is_dir():
        return {"installed": here, "problems": [f"there is no plugins folder at {folder}"]}
    for child in sorted(item for item in folder.iterdir() if item.is_dir()):
        try:
            manifest = plugin_sdk.validate(child)
        except plugin_sdk.PluginError as exc:
            problems.append(f"{child.name}: {exc}")
            continue
        here.append({"name": manifest["name"], "version": manifest["version"],
                     "path": str(child), "capabilities": list(manifest["capabilities"])})
    return {"installed": here, "problems": problems}


def state_of(entry: dict, plugins_dir) -> str:
    """One word for the screen: installed, available, link, or problem."""
    if entry.get("problem"):
        return "problem"
    if entry.get("kind") == "link":
        return "link"
    names = {item["name"] for item in installed(plugins_dir)["installed"]}
    return "installed" if entry["name"] in names else "available"


def install(entry: dict, plugins_dir) -> dict:
    """Copy one entry's folder into the plugins folder, after it passes the loader's rules."""
    if not isinstance(entry, dict) or not entry.get("name"):
        raise MarketplaceError("there is no entry to install")
    if entry.get("problem"):
        raise MarketplaceError(entry["problem"])
    if entry.get("kind") == "link":
        raise MarketplaceError("this entry is a link, and this build installs nothing from a link")
    source = Path(str(entry.get("path") or ""))
    target = Path(plugins_dir) / entry["name"]
    if target.exists():
        raise MarketplaceError(f"{entry['name']} is already installed")
    manifest = plugin_sdk.validate(source)
    if manifest["name"] != entry["name"]:
        raise MarketplaceError(
            f"the folder says it is {manifest['name']}, and the catalogue says {entry['name']}")
    if entry.get("digest") and digest(source) != entry["digest"]:
        raise MarketplaceError("the folder does not match the digest the catalogue carries")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    return {"name": entry["name"], "path": str(target),
            "capabilities": list(manifest["capabilities"]),
            "approval": manifest.get("approval") is True}


def screen(catalogue, plugins_dir, query: str = "") -> dict:
    """The screen as data: every entry with its state, and the catalogue's own problems."""
    here = installed(plugins_dir)
    rows = []
    for entry in search(catalogue, query):
        rows.append({"name": entry["name"], "version": entry.get("version", ""),
                     "description": entry.get("description", ""),
                     "capabilities": entry.get("capabilities") or [],
                     "state": state_of(entry, plugins_dir),
                     "problem": entry.get("problem", "")})
    return {"rows": rows,
            "problems": list(catalogue.get("problems") or []) + here["problems"],
            "installed": here["installed"],
            "path": catalogue.get("path", "")}
