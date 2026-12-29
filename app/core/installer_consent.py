"""The model gate inside the installer: show it, then ask, then install it.

The installer carries models, but carrying a model is not permission to install it.
Before any model file is written, the installer shows its name, size, where it came
from and its licence, and records the user's explicit acceptance against that exact
file. The record is bound to the file's SHA-256, so a different build of "the same"
model is a different question.

Nothing here decides what a licence allows: it records what the user was shown and
what they answered, so the answer can be audited later.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ACCEPTANCE_NAME = "installer-acceptance.json"
LICENCES = ("apache-2.0", "mit", "llama", "gemma", "qwen", "cc-by-4.0", "other", "unknown")


class ConsentError(ValueError):
    """A term is malformed, or an acceptance does not match the file it names."""


def term(name: str, *, path: str, size: int, sha256: str, source: str, licence: str) -> dict:
    """One model as the installer must present it: name, size, source, licence."""
    if licence not in LICENCES:
        raise ConsentError(f"unknown licence: {licence!r}")
    if not source.strip():
        raise ConsentError("a model has to say where it came from")
    return {
        "name": name,
        "path": path,
        "size": int(size),
        "sha256": sha256,
        "source": source.strip(),
        "licence": licence,
    }


def terms_from_manifest(manifest: dict, sources: dict | None = None) -> list[dict]:
    """The model terms a payload implies, read from its manifest entries.

    ``sources`` maps a model file name to its origin and licence; a model with no
    entry there is still listed, with ``source`` "not recorded" and licence
    "unknown", because hiding it would be worse than admitting we do not know.
    """
    sources = sources or {}
    found = []
    for entry in manifest.get("files", []):
        if entry.get("component") != "models":
            continue
        name = Path(entry["path"]).name
        meta = sources.get(name, {})
        found.append(term(
            name,
            path=entry["path"],
            size=entry["size"],
            sha256=entry["sha256"],
            source=meta.get("source", "not recorded"),
            licence=meta.get("licence", "unknown"),
        ))
    return sorted(found, key=lambda item: item["path"])


def acceptance_path(folder) -> Path:
    return Path(folder) / ACCEPTANCE_NAME


def record(folder, accepted: list[dict], *, declined: list[dict] | None = None) -> Path:
    """Write what the user answered, bound to each file's hash."""
    body = {
        "version": 1,
        "accepted": sorted(
            ({"path": item["path"], "sha256": item["sha256"], "name": item["name"]} for item in accepted),
            key=lambda item: item["path"],
        ),
        "declined": sorted(
            ({"path": item["path"], "sha256": item["sha256"], "name": item["name"]} for item in (declined or [])),
            key=lambda item: item["path"],
        ),
    }
    path = acceptance_path(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def read(folder) -> dict:
    path = acceptance_path(folder)
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"version": 1, "accepted": [], "declined": []}
    except (OSError, json.JSONDecodeError) as exc:
        raise ConsentError(f"the acceptance record is not readable: {exc}") from exc
    if not isinstance(body, dict) or not isinstance(body.get("accepted"), list):
        raise ConsentError("the acceptance record is not an acceptance record")
    return body


def accepted_hashes(folder) -> set[str]:
    """The hashes the user agreed to, ready to hand to ``installer.plan``."""
    return {item.get("sha256") for item in read(folder).get("accepted", []) if item.get("sha256")}


def pending(terms: list[dict], folder) -> list[dict]:
    """The terms the user has not accepted yet, in the order they must be asked."""
    done = accepted_hashes(folder)
    return [item for item in terms if item["sha256"] not in done]


def summary(terms: list[dict]) -> list[str]:
    """One readable line per model, for the screen before the question."""
    lines = []
    for item in terms:
        megabytes = item["size"] / (1024 ** 2)
        lines.append(
            f"{item['name']} - {megabytes:.0f} MB - from {item['source']} - licence {item['licence']}"
        )
    return lines
