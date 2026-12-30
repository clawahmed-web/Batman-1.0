"""What the camera thinks it sees, and how sure it is - said out loud.

A vision model answers with a label and a number between 0 and 1, and the app has been
free to treat that number as a fact. That is how a person gets told "there is a car in
front of you" when the model was guessing. The matrix asks for the confidence to be
shown; this is the part that decides what may be said.

The rules:

* a number outside 0..1 is refused, not clamped: a model returning 7 is broken and the
  answer built on it is worthless;
* a weak guess is still shown, but as a guess - it is never worded as a fact;
* nothing found is not the same as nothing there: an empty result says "no estimate",
  because a model that saw nothing has not told you the road is clear;
* the answer as a whole is only as sure as its weakest claim;
* the same thing seen twice is one thing, and the merge is counted so a person can see
  the model was unsure of itself.
"""
from __future__ import annotations

HIGH = "high"
MEDIUM = "medium"
LOW = "low"
UNSURE = "unsure"

#: Below this, an estimate is a guess and has to be worded as one.
UNSURE_BELOW = 0.55
#: At or above this, an estimate can be stated plainly.
HIGH_AT = 0.85
MEDIUM_AT = 0.65

BANDS = (UNSURE, LOW, MEDIUM, HIGH)


class EstimateError(RuntimeError):
    """The model's answer cannot be used as it stands."""


def band(score: float) -> str:
    """Which band a score falls in. The bands are ordered worst to best."""
    if score < UNSURE_BELOW:
        return UNSURE
    if score < MEDIUM_AT:
        return LOW
    if score < HIGH_AT:
        return MEDIUM
    return HIGH


def _score(detection: dict) -> float:
    label = detection.get("label")
    if not str(label or "").strip():
        raise EstimateError("an estimate without a label says nothing")
    score = detection.get("score")
    if not isinstance(score, (int, float)) or isinstance(score, bool):
        raise EstimateError(f"the score for {label!r} is not a number")
    score = float(score)
    if not 0.0 <= score <= 1.0:
        raise EstimateError(f"the score for {label!r} is {score}, which is not a probability")
    return score


def describe(detections) -> dict:
    """Turn a model's answer into something a person can be told honestly."""
    detections = list(detections or [])
    if not detections:
        return {"items": [], "overall": None, "says": "no estimate",
                "note": "the model found nothing; that does not mean nothing is there"}
    best: dict = {}
    merged = 0
    for detection in detections:
        score = _score(detection)
        label = str(detection["label"]).strip()
        if label in best:
            merged += 1
            best[label] = max(best[label], score)
        else:
            best[label] = score
    items = []
    for label, score in sorted(best.items(), key=lambda pair: (-pair[1], pair[0])):
        grade = band(score)
        items.append({
            "label": label,
            "score": round(score, 3),
            "band": grade,
            "says": f"{label} ({_words(grade)}, {round(score * 100)}%)",
            "certain": grade == HIGH,
        })
    overall = min((item["band"] for item in items), key=BANDS.index)
    return {
        "items": items,
        "overall": overall,
        "says": _sentence(items, overall),
        "merged": merged,
        "note": "an estimate, not a fact" if overall != HIGH else None,
    }


def _words(grade: str) -> str:
    return {HIGH: "sure", MEDIUM: "fairly sure", LOW: "not sure", UNSURE: "a guess"}[grade]


def _sentence(items, overall) -> str:
    if len(items) == 1:
        return items[0]["says"]
    labels = ", ".join(item["label"] for item in items[:3])
    if len(items) > 3:
        labels += f" and {len(items) - 3} more"
    return f"{labels} - {_words(overall)} overall"


def may_state_as_fact(result: dict) -> bool:
    """Whether the whole answer is strong enough to be said without hedging."""
    return result.get("overall") == HIGH
