"""Split a bundle into parts, and put it back together only when every part checks.

GitHub refuses a file over 2 GB, so the installer ships as parts. That makes the
join a place where a download can go wrong quietly, so it is the strictest step in
the installer:

* every part has a line in ``SHA256SUMS.txt`` (name, size, sha256) written by
  ``split`` and checked by ``verify``;
* ``bundle.json`` records the size and digest of the whole file, so the joined
  result is checked against the original, not just against its parts;
* ``join`` writes to a temporary file and only renames it when the digest matches,
  so a bad join never leaves a half-bundle where the installer can find it;
* a missing, extra, renumbered or tampered part stops the join with a reason.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

SUMS_NAME = "SHA256SUMS.txt"
BUNDLE_NAME = "bundle.json"
PART_PATTERN = re.compile(r"^(?P<name>.+)\.part-(?P<index>\d+)$")
CHUNK = 4 * 1024 * 1024


class PartsError(RuntimeError):
    """The parts cannot be produced, trusted, or joined."""


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def split(bundle, out_dir, *, part_size: int) -> dict:
    """Cut ``bundle`` into parts of ``part_size`` bytes and write the checksums."""
    bundle = Path(bundle)
    out_dir = Path(out_dir)
    if not bundle.is_file():
        raise PartsError(f"there is no bundle at {bundle}")
    if part_size <= 0:
        raise PartsError("the part size has to be positive")
    out_dir.mkdir(parents=True, exist_ok=True)
    total = bundle.stat().st_size
    count = max(1, -(-total // part_size))
    name = bundle.name
    parts = []
    with open(bundle, "rb") as source:
        for index in range(count):
            path = out_dir / f"{name}.part-{index}"
            written = 0
            with open(path, "wb") as target:
                while written < part_size:
                    block = source.read(min(CHUNK, part_size - written))
                    if not block:
                        break
                    target.write(block)
                    written += len(block)
            parts.append({"name": path.name, "index": index, "size": path.stat().st_size,
                          "sha256": _digest(path)})
    sums = "".join(f"{item['sha256']}  {item['name']}\n" for item in parts)
    (out_dir / SUMS_NAME).write_text(sums, encoding="utf-8")
    bundle_body = {
        "name": name,
        "size": total,
        "sha256": _digest(bundle),
        "parts": len(parts),
        "part_size": part_size,
    }
    (out_dir / BUNDLE_NAME).write_text(
        json.dumps(bundle_body, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {"bundle": str(bundle), "parts": parts, "bundle_body": bundle_body, "dir": str(out_dir)}


def read_sums(folder) -> dict[str, dict]:
    """The checksum file as ``{name: {"sha256": ..., "size": None}}``."""
    folder = Path(folder)
    path = folder / SUMS_NAME
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as exc:
        raise PartsError(f"there is no {SUMS_NAME} in {folder}") from exc
    entries = {}
    for line in lines:
        if not line.strip():
            continue
        try:
            sha, name = line.split("  ", 1)
        except ValueError as exc:
            raise PartsError(f"a line in {SUMS_NAME} is malformed: {line!r}") from exc
        entries[name.strip()] = {"sha256": sha.strip()}
    if not entries:
        raise PartsError(f"{SUMS_NAME} lists no parts")
    return entries


def read_bundle(folder) -> dict:
    folder = Path(folder)
    try:
        body = json.loads((folder / BUNDLE_NAME).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PartsError(f"there is no {BUNDLE_NAME} in {folder}") from exc
    except json.JSONDecodeError as exc:
        raise PartsError(f"{BUNDLE_NAME} is not readable: {exc}") from exc
    for key in ("name", "size", "sha256", "parts"):
        if key not in body:
            raise PartsError(f"{BUNDLE_NAME} does not say {key}")
    return body


def verify(folder) -> dict:
    """Check every part against the checksum file, and say exactly what is wrong."""
    folder = Path(folder)
    sums = read_sums(folder)
    problems = []
    found = sorted(path.name for path in folder.iterdir()
                   if path.is_file() and PART_PATTERN.match(path.name))
    for name in sorted(sums):
        path = folder / name
        if not path.is_file():
            problems.append({"name": name, "problem": "missing"})
            continue
        if _digest(path) != sums[name]["sha256"]:
            problems.append({"name": name, "problem": "checksum-mismatch"})
    for name in found:
        if name not in sums:
            problems.append({"name": name, "problem": "not-listed"})
    indexes = sorted(int(PART_PATTERN.match(name).group("index")) for name in found)
    if indexes and indexes != list(range(len(indexes))):
        problems.append({"name": "parts", "problem": f"numbering has a gap: {indexes}"})
    return {"ok": not problems, "problems": problems, "parts": found}


def join(folder, output) -> dict:
    """Join verified parts into ``output``; the file only appears if it verifies."""
    folder = Path(folder)
    output = Path(output)
    report = verify(folder)
    if not report["ok"]:
        raise PartsError("the parts do not verify: "
                         + ", ".join(f"{item['name']} ({item['problem']})" for item in report["problems"]))
    body = read_bundle(folder)
    if len(report["parts"]) != body["parts"]:
        raise PartsError(f"{BUNDLE_NAME} says {body['parts']} parts, found {len(report['parts'])}")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".joining")
    with open(temporary, "wb") as target:
        for name in sorted(report["parts"], key=lambda item: int(PART_PATTERN.match(item).group("index"))):
            with open(folder / name, "rb") as part:
                for block in iter(lambda: part.read(CHUNK), b""):
                    target.write(block)
    size = temporary.stat().st_size
    digest = _digest(temporary)
    if size != body["size"] or digest != body["sha256"]:
        temporary.unlink(missing_ok=True)
        raise PartsError("the joined file does not match the bundle record; nothing was kept")
    os.replace(temporary, output)
    return {"output": str(output), "size": size, "sha256": digest, "parts": len(report["parts"])}
