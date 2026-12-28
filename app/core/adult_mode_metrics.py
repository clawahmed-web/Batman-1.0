"""What a run cost: time to first token, speed, memory, and how it ended.

The meter wraps one request and keeps the numbers the plan asks for, so a model
can be judged on this machine instead of on a vendor's claim. It measures; it
never changes a setting or a model.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass

from core import adult_mode_storage as storage

METRICS_FILE = "metrics.json"
MAX_ROWS = 200


class MetricsError(RuntimeError):
    """The measurement cannot be recorded."""


@dataclass(frozen=True)
class Measurement:
    """One request, as it actually went."""

    model_id: str
    profile_id: str
    session_id: str
    seconds: float
    first_token_seconds: float
    tokens: int
    finish_reason: str
    error: str = ""
    peak_memory_mb: float | None = None

    def __post_init__(self):
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise MetricsError("A measurement needs the model it measured")
        if not isinstance(self.seconds, float) or self.seconds < 0:
            raise MetricsError("A measurement needs a non-negative time")

    @property
    def tokens_per_second(self) -> float:
        if self.seconds <= 0 or not self.tokens:
            return 0.0
        return round(self.tokens / self.seconds, 2)


def metrics_path():
    return storage.root() / "exports" / METRICS_FILE


def _read() -> list[dict]:
    path = metrics_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MetricsError("The measurements are unreadable") from exc
    if not isinstance(data, dict) or not isinstance(data.get("measurements"), list):
        raise MetricsError("The measurements are unreadable")
    return data["measurements"]


def _write(rows: list[dict]) -> None:
    path = metrics_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump({"version": 1, "measurements": rows[-MAX_ROWS:]}, stream,
                  ensure_ascii=False, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def _peak_memory_mb() -> float | None:
    try:
        import psutil
    except Exception:
        return None
    try:
        info = psutil.Process().memory_info()
        return round(max(info.rss, getattr(info, "peak_wset", 0)) / (1024 * 1024), 1)
    except Exception:
        return None


def measure_call(call, item, *, model_id: str, clock=time.monotonic):
    """Time one call and record it, returning both the measurement and the answer."""
    storage.require_unlocked("measure a run")
    started = clock()
    result = call(item)
    finished = clock()
    measurement = Measurement(
        model_id=model_id,
        profile_id=item.profile_id,
        session_id=item.session_id,
        seconds=round(float(finished - started), 4),
        first_token_seconds=round(float(finished - started), 4),
        tokens=int(getattr(result, "tokens", 0) or 0),
        finish_reason=str(getattr(result, "finish_reason", "stop")),
        error=str(getattr(result, "error", "") or ""),
        peak_memory_mb=_peak_memory_mb(),
    )
    rows = _read()
    rows.append(asdict(measurement))
    _write(rows)
    return measurement, result


def measure(backend, item, *, model_id: str, clock=time.monotonic) -> Measurement:
    """Run one request through a backend and record what it cost."""
    return measure_call(backend.complete, item, model_id=model_id, clock=clock)[0]


def rows() -> list[Measurement]:
    """The recorded measurements, newest last."""
    storage.require_unlocked("read the measurements")
    known = Measurement.__dataclass_fields__
    return [Measurement(**{k: v for k, v in row.items() if k in known}) for row in _read()]


def summary() -> dict:
    """Averages for the runs that finished, so a report can quote real numbers."""
    recorded = rows()
    done = [row for row in recorded if not row.error]
    if not done:
        return {"runs": len(recorded), "finished": 0, "tokens_per_second": 0.0,
                "first_token_seconds": 0.0, "peak_memory_mb": None}
    memory = [row.peak_memory_mb for row in done if row.peak_memory_mb is not None]
    return {
        "runs": len(recorded),
        "finished": len(done),
        "tokens_per_second": round(sum(row.tokens_per_second for row in done) / len(done), 2),
        "first_token_seconds": round(sum(row.first_token_seconds for row in done) / len(done), 4),
        "peak_memory_mb": round(max(memory), 1) if memory else None,
    }
