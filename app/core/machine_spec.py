"""What this machine can carry, said with the numbers it was decided from.

``core.lite_mode`` decides which features a machine can hold and why, but it deliberately queries
nothing - the caller hands it the numbers. This is that caller: it reads the machine through
``core.adult_mode_hardware`` and passes on exactly what it got.

One thing is not known on most machines: whether there is a usable GPU. The app reports video
memory only when something told it, so a machine that never reported one is not the same as a
machine without one - and the difference decides whether it is classified as full. The report says
which of the two it is instead of passing a quiet ``False`` that reads like a measurement.
"""
from __future__ import annotations

from core import adult_mode_hardware, lite_mode

MB_PER_GB = 1024.0


def spec(snapshot=None) -> dict:
    """The three numbers lite_mode asks for, and whether the GPU one was really known."""
    data = snapshot if snapshot is not None else adult_mode_hardware.snapshot()
    memory_mb = int(data.get("ram_total_mb") or 0)
    cores = int(data.get("cpu_count") or 0)
    vram = data.get("vram_mb")
    known = isinstance(vram, (int, float)) and vram > 0
    return {
        "memory_gb": round(memory_mb / MB_PER_GB, 1),
        "cores": cores,
        "has_gpu": bool(known),
        #: True when nothing on this machine said whether it has a usable GPU.
        "gpu_unknown": not known,
        "source": str(data.get("source") or ""),
    }


def report(snapshot=None) -> dict:
    """The decision, its reasons, and the one line about what is not known."""
    machine = spec(snapshot)
    decided = lite_mode.decide(machine)
    decided["gpu_unknown"] = machine["gpu_unknown"]
    decided["gpu_note"] = (
        "no GPU was reported on this machine, so the decision assumed there is none - "
        "it is a gap in the reading, not a measurement"
        if machine["gpu_unknown"] else "a GPU was reported on this machine")
    decided["gpu_note_key"] = ("machine.gpu_unknown" if machine["gpu_unknown"]
                               else "machine.gpu_reported")
    decided["enforced"] = False
    decided["enforced_note"] = ("this is a report: nothing in the app switches these features off yet")
    decided["enforced_note_key"] = "machine.not_enforced"
    return decided
