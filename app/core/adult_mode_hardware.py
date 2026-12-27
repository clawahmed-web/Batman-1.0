"""What this machine can run, and a suggestion the user is free to ignore.

The mode never picks settings for the user. This module reads the machine and
returns a suggested level with the context size that goes with it; nothing is
written, and no model is chosen or downloaded.
"""
from __future__ import annotations

import os
import platform

MB = 1024 * 1024
TIERS = {
    "A": {"context_tokens": 4096, "label": "small"},
    "B": {"context_tokens": 8192, "label": "medium"},
    "C": {"context_tokens": 16384, "label": "large"},
}


class HardwareError(RuntimeError):
    """The machine cannot be read well enough to suggest anything."""


def _from_psutil() -> dict:
    import psutil  # noqa: F401 - optional, imported for its numbers only

    memory = psutil.virtual_memory()
    return {
        "cpu_count": psutil.cpu_count(logical=True) or 1,
        "ram_total_mb": int(memory.total // MB),
        "ram_available_mb": int(memory.available // MB),
        "vram_mb": None,
        "source": "psutil",
    }


def _from_stdlib() -> dict:
    total = available = 0
    try:
        page = os.sysconf("SC_PAGE_SIZE")
        total = os.sysconf("SC_PHYS_PAGES") * page
        available = os.sysconf("SC_AVPHYS_PAGES") * page
    except (ValueError, OSError, AttributeError):
        total = available = 0
    return {
        "cpu_count": os.cpu_count() or 1,
        "ram_total_mb": int(total // MB),
        "ram_available_mb": int(available // MB),
        "vram_mb": None,
        "source": "stdlib",
    }


def snapshot() -> dict:
    """The machine as it is now: processors, memory, and video memory if known."""
    try:
        data = _from_psutil()
    except Exception:
        data = _from_stdlib()
    data["platform"] = platform.system() or "unknown"
    return data


def suggest(data: dict) -> dict:
    """A level and context size to suggest; the user decides whether to take it."""
    for key in ("cpu_count", "ram_total_mb", "ram_available_mb", "vram_mb"):
        if key not in data:
            raise HardwareError(f"The machine reading is missing {key}")
    ram = int(data["ram_total_mb"])
    vram = data["vram_mb"]
    if ram >= 32768 and isinstance(vram, int) and vram >= 12288:
        tier = "C"
    elif ram >= 16384:
        tier = "B"
    else:
        tier = "A"
    reason = f"{ram} MB memory"
    if isinstance(vram, int):
        reason += f", {vram} MB video memory"
    else:
        reason += ", video memory unknown"
    return {
        "tier": tier,
        "context_tokens": TIERS[tier]["context_tokens"],
        "label": TIERS[tier]["label"],
        "reason": reason,
    }


def describe(data: dict | None = None) -> list[dict]:
    """Rows for the model screen: what the machine has, and what it suggests."""
    data = data if data is not None else snapshot()
    choice = suggest(data)
    return [
        {"name": "Processors", "value": str(data.get("cpu_count"))},
        {"name": "Memory", "value": f"{data.get('ram_total_mb')} MB"},
        {"name": "Memory free", "value": f"{data.get('ram_available_mb')} MB"},
        {
            "name": "Video memory",
            "value": f"{data['vram_mb']} MB" if isinstance(data.get("vram_mb"), int) else "unknown",
        },
        {"name": "Suggested level", "value": f"{choice['tier']} ({choice['label']})"},
        {"name": "Suggested context", "value": f"{choice['context_tokens']} tokens"},
        {"name": "Why", "value": choice["reason"]},
    ]
