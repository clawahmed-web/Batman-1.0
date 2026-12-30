"""Warn before a resource runs out, and say when the answer is not worth trusting.

The matrix lists Predictive Monitoring as not started. The useful part of it is small:
a series of measurements, a threshold, and a straight answer about when the line gets
there - with the confidence said out loud, because a prediction presented as a fact is
worse than no prediction.

The rules:

* fewer than ``min_samples`` points is not a prediction, it is "not enough data", and
  that is what comes back;
* timestamps are sorted before use, and a series with no time span is an error, not a
  division by zero;
* the slope is fitted by least squares over the points, in units per minute;
* the fit's own quality decides the confidence: a scatter that does not look like a
  line comes back ``low`` even when the arithmetic says the threshold is near;
* a flat or falling series never crosses, and says so instead of returning a date;
* a crossing further away than the horizon is reported as beyond the horizon, not as a
  time nobody should act on.
"""
from __future__ import annotations

from datetime import datetime, timedelta

HIGH = "high"
OK = "ok"
LOW = "low"

DEFAULT_HORIZON_MINUTES = 24 * 60


class ForecastError(RuntimeError):
    """The series cannot be read at all."""


def _minutes(points) -> list[tuple[float, float]]:
    """(minutes since the first point, value), sorted, with the types checked."""
    rows = []
    for point in points or []:
        if not isinstance(point, (tuple, list)) or len(point) != 2:
            raise ForecastError(f"a sample has to be (timestamp, value), not {point!r}")
        moment, value = point
        if not isinstance(moment, datetime):
            raise ForecastError(f"a sample timestamp has to be a datetime, not {type(moment).__name__}")
        if not isinstance(value, (int, float)):
            raise ForecastError(f"a sample value has to be a number, not {type(value).__name__}")
        rows.append((moment, float(value)))
    rows.sort(key=lambda item: item[0])
    if not rows:
        return []
    start = rows[0][0]
    return [((moment - start).total_seconds() / 60.0, value) for moment, value in rows]


def _fit(rows: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Least squares: slope, intercept, and R squared."""
    count = len(rows)
    mean_x = sum(x for x, _ in rows) / count
    mean_y = sum(y for _, y in rows) / count
    denominator = sum((x - mean_x) ** 2 for x, _ in rows)
    if denominator == 0:
        raise ForecastError("every sample has the same timestamp; there is nothing to fit")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in rows) / denominator
    intercept = mean_y - slope * mean_x
    total = sum((y - mean_y) ** 2 for _, y in rows)
    if total == 0:
        r_squared = 1.0  # a perfectly flat line explains itself
    else:
        residual = sum((y - (intercept + slope * x)) ** 2 for x, y in rows)
        r_squared = max(0.0, 1.0 - residual / total)
    return slope, intercept, r_squared


def forecast(points, threshold: float, *, min_samples: int = 5,
             horizon_minutes: float = DEFAULT_HORIZON_MINUTES) -> dict:
    """When the series reaches the threshold, and how much to trust that."""
    rows = _minutes(points)
    if len(rows) < max(2, int(min_samples)):
        return {"will_cross": None, "at": None, "reason": "not enough data",
                "samples": len(rows), "needed": max(2, int(min_samples)),
                "slope_per_minute": None, "confidence": None}
    slope, intercept, r_squared = _fit(rows)
    last_x, last_y = rows[-1]
    base = rows[0][0]
    first_moment = None
    for moment, value in sorted(points, key=lambda item: item[0]):
        first_moment = moment
        break
    if slope <= 0:
        return {"will_cross": False, "at": None, "samples": len(rows),
                "slope_per_minute": round(slope, 6), "confidence": None,
                "reason": "the series is flat or falling, so it never reaches the threshold"}
    crossing_x = (float(threshold) - intercept) / slope
    if crossing_x <= last_x:
        return {"will_cross": True, "at": first_moment + timedelta(minutes=crossing_x),
                "samples": len(rows), "slope_per_minute": round(slope, 6),
                "confidence": LOW if r_squared < 0.5 else OK,
                "reason": "already at or past the threshold"}
    minutes_away = crossing_x - last_x
    if minutes_away > horizon_minutes:
        return {"will_cross": True, "at": None, "samples": len(rows),
                "slope_per_minute": round(slope, 6), "confidence": LOW,
                "reason": f"beyond the {int(horizon_minutes)} minute horizon; the line is going up "
                          f"but not soon enough to act on today"}
    confidence = HIGH if r_squared >= 0.9 else (OK if r_squared >= 0.5 else LOW)
    return {"will_cross": True,
            "at": first_moment + timedelta(minutes=crossing_x),
            "samples": len(rows), "slope_per_minute": round(slope, 6),
            "confidence": confidence,
            "reason": (f"rising {slope:.3f} per minute, fit r2={r_squared:.2f}; "
                       f"about {int(minutes_away)} minutes away")}
