"""What one feature costs: its own time, its own CPU, its own memory.

The matrix asks for RAM, CPU, GPU and VRAM measured per feature, and today the app
measures the machine, not the feature. A whole-app number cannot tell anyone which
feature to switch off on a weak laptop.

What this measures, honestly:

* wall time and CPU time for a named block, exactly;
* the resident memory the process had at the start and at the end of the block, and
  the larger of the two - a *peak* needs sampling while the block runs, which this
  does not do, and calling it a peak when it is not would be a lie in a report;
* GPU and VRAM are not measured here at all. They need a vendor query that does not
  exist on every machine, and a made-up number is worse than a missing one.

The rules:

* a measurement needs a name; an unnamed one is refused rather than recorded as
  "unknown";
* a block that raises still records its cost, marked failed, and the exception goes on
  out of the block - measuring must not swallow an error;
* records are appended to one JSONL file, one line per run, so a crash cannot corrupt
  the ones already there;
* the report aggregates by feature: how many runs, the mean and worst seconds, the
  largest memory seen - and it says which fields are measured and which are absent.
"""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

RECORD_NAME = "feature-resources.jsonl"
MEASURED = ("seconds", "cpu_seconds", "memory_mb")
NOT_MEASURED = ("gpu_seconds", "vram_mb")


class FeatureResourceError(RuntimeError):
    """A measurement was asked for without a name, or the record cannot be read."""


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _rss_mb() -> float | None:
    """Resident memory now, in MB, or None when the machine will not say."""
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / (1024 ** 2), 2)
    except Exception:
        return None


def _cpu_seconds() -> float:
    return round(time.process_time(), 6)


@contextmanager
def measure(name: str, *, path=None, details=None):
    """Time and measure one named block, and record it even when the block raises."""
    feature = str(name or "").strip()
    if not feature:
        raise FeatureResourceError("a measurement needs a feature name")
    started_wall, started_cpu, started_rss = time.perf_counter(), _cpu_seconds(), _rss_mb()
    outcome = {"failed": False, "error": None}
    try:
        yield outcome
    except BaseException as exc:
        outcome["failed"] = True
        outcome["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        record = {
            "feature": feature,
            "at": _now(),
            "seconds": round(time.perf_counter() - started_wall, 6),
            "cpu_seconds": round(_cpu_seconds() - started_cpu, 6),
            "memory_mb": max(value for value in (started_rss, _rss_mb(), 0.0) if value is not None),
            "memory_is_peak": False,
            "failed": outcome["failed"],
            "error": outcome["error"],
            "details": details or {},
        }
        if path is not None:
            append(path, record)


def append(path, record: dict) -> Path:
    """Add one record to the JSONL file, flushing as it goes."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return path


def read(path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        return []
    records = []
    with open(path, "r", encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise FeatureResourceError(f"line {number} is not a record: {exc}") from exc
    return records


def report(path, *, limit: int = 10) -> dict:
    """Per feature: runs, mean and worst seconds, largest memory, failures."""
    by_feature: dict[str, dict] = {}
    for record in read(path):
        feature = record.get("feature") or "unknown"
        entry = by_feature.setdefault(feature, {
            "feature": feature, "runs": 0, "failed": 0, "total_seconds": 0.0,
            "worst_seconds": 0.0, "largest_memory_mb": 0.0,
        })
        entry["runs"] += 1
        entry["failed"] += 1 if record.get("failed") else 0
        entry["total_seconds"] += float(record.get("seconds") or 0.0)
        entry["worst_seconds"] = max(entry["worst_seconds"], float(record.get("seconds") or 0.0))
        entry["largest_memory_mb"] = max(entry["largest_memory_mb"],
                                          float(record.get("memory_mb") or 0.0))
    rows = []
    for entry in by_feature.values():
        entry["mean_seconds"] = round(entry["total_seconds"] / entry["runs"], 6) if entry["runs"] else 0.0
        rows.append(entry)
    rows.sort(key=lambda item: item["worst_seconds"], reverse=True)
    return {
        "features": rows[:max(1, limit)],
        "measured": list(MEASURED),
        "not_measured": list(NOT_MEASURED),
        "total_runs": sum(item["runs"] for item in rows),
    }
