"""Whether the answers are still good, measured instead of felt.

"the model got worse" is not something a person can act on, and "it feels fine" is not something
that catches a regression. This holds a fixed set of cases, each with the points an answer has to
make and the things it must not say, and scores an answer against them.

Three rules that keep the number honest:

* a case with no answer is a failure, not a skip - a run where nothing was evaluated is a failed
  run, so a broken harness cannot look like a good model;
* a score is coverage of the points that were asked for, and a case that says something it must
  not say fails outright however much else it got right;
* comparing against a baseline names the cases that got worse and the cases that got better, and
  a case that disappeared from the new run counts as worse, because it is no longer being checked.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Sequence

PASSED = "passed"
FAILED = "failed"


class QualityError(RuntimeError):
    """The run cannot be scored as asked."""


def _normalise(text: str) -> str:
    text = str(text or "").lower()
    text = re.sub(r"[^\w\s\u0600-\u06ff]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class Case:
    """One question, the points an answer has to make, and what it must not say."""

    name: str
    points: Sequence[str]
    forbidden: Sequence[str] = field(default_factory=tuple)
    threshold: float = 1.0

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise QualityError("a case has a name")
        points = tuple(str(point).strip() for point in (self.points or ()))
        if not points or any(not point for point in points):
            raise QualityError("a case says what an answer has to make")
        forbidden = tuple(str(word).strip() for word in (self.forbidden or ()))
        object.__setattr__(self, "points", points)
        object.__setattr__(self, "forbidden", forbidden)
        if not isinstance(self.threshold, (int, float)) or not 0.0 <= self.threshold <= 1.0:
            raise QualityError("a threshold is between zero and one")


@dataclass(frozen=True)
class Score:
    """What one answer scored, and why."""

    name: str
    score: float
    missing: Sequence[str]
    said_forbidden: Sequence[str]
    answered: bool

    def passed(self, threshold: float) -> bool:
        return self.answered and not self.said_forbidden and self.score >= threshold


def score(case: Case, answer) -> Score:
    """Score one answer against one case. No answer is a failure, not a skip."""
    if not isinstance(case, Case):
        raise QualityError("scoring takes a case")
    if answer is None or not str(answer).strip():
        return Score(name=case.name, score=0.0, missing=case.points, said_forbidden=(),
                     answered=False)
    said = _normalise(answer)
    missing = [point for point in case.points if _normalise(point) not in said]
    said_forbidden = [word for word in case.forbidden if _normalise(word) in said]
    made = len(case.points) - len(missing)
    return Score(name=case.name, score=made / len(case.points), missing=tuple(missing),
                 said_forbidden=tuple(said_forbidden), answered=True)


@dataclass
class Suite:
    """The cases that are checked every time, so a regression has something to be measured against."""

    cases: list = field(default_factory=list)

    def add(self, case: Case) -> Case:
        if not isinstance(case, Case):
            raise QualityError("a suite holds cases")
        if any(existing.name == case.name for existing in self.cases):
            raise QualityError("that case is already in the suite")
        self.cases.append(case)
        return case

    def run(self, answers: dict) -> dict:
        """Score a whole run. A case with no answer counts against the run."""
        if not self.cases:
            raise QualityError("there is nothing in the suite to run")
        scores = [score(case, (answers or {}).get(case.name)) for case in self.cases]
        passed = [row for row in scores if row.passed(self._threshold(row.name))]
        overall = sum(row.score for row in scores) / len(scores)
        return {"scores": scores, "passed": len(passed), "total": len(scores),
                "overall": overall, "verdict": PASSED if len(passed) == len(scores) else FAILED}

    def _threshold(self, name: str) -> float:
        for case in self.cases:
            if case.name == name:
                return case.threshold
        return 1.0


def compare(baseline: dict, current: dict) -> dict:
    """Name what got worse and what got better, and treat a missing case as worse."""
    before = {row.name: row for row in (baseline or {}).get("scores", [])}
    after = {row.name: row for row in (current or {}).get("scores", [])}
    worse, better, gone = [], [], []
    for name, old in before.items():
        new = after.get(name)
        if new is None:
            gone.append(name)
            continue
        if new.score < old.score:
            worse.append({"case": name, "was": old.score, "now": new.score})
        elif new.score > old.score:
            better.append({"case": name, "was": old.score, "now": new.score})
    for name in after:
        if name not in before:
            better.append({"case": name, "was": None, "now": after[name].score})
    return {"worse": worse, "better": better, "gone": gone,
            "regressed": bool(worse or gone)}

# ---------------------------------------------------------------- cases on disk

CASES_FILE = "quality_cases.json"


def cases_from_data(data) -> list:
    """The cases a person wrote in a JSON file, or an error that says which one is wrong.

    The shape is deliberately plain - a list of {name, points, forbidden?, threshold?} - because a
    person writes it by hand. A file that is not that shape is refused rather than half-read: a
    suite that silently drops a case reports a score for work it never checked.
    """
    if not isinstance(data, (list, tuple)):
        raise QualityError("the cases file is a list of cases")
    cases = []
    seen = set()
    for index, row in enumerate(data, start=1):
        if not isinstance(row, dict):
            raise QualityError(f"case {index} is not an object")
        name = row.get("name")
        if name in seen:
            raise QualityError(f"two cases are both called {name!r}")
        seen.add(name)
        try:
            cases.append(Case(name=name, points=row.get("points") or (),
                              forbidden=row.get("forbidden") or (),
                              threshold=row.get("threshold", 1.0)))
        except QualityError as exc:
            raise QualityError(f"case {index}: {exc}") from exc
    return cases


def save_cases(path, cases) -> list:
    """Write the cases file atomically, from cases that are already valid."""
    import json
    from pathlib import Path as _Path

    target = _Path(path)
    body = []
    for case in cases:
        row = {"name": case.name, "points": list(case.points),
               "threshold": float(case.threshold)}
        if case.forbidden:
            row["forbidden"] = list(case.forbidden)
        body.append(row)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    return list(cases)


def add_case(path, case) -> list:
    """Add one case to the file, refusing a name that is already there.

    Nothing is replaced and nothing is deleted: a second case with a name that exists is refused,
    because a silent overwrite would throw away the points somebody wrote.
    """
    existing = load_cases(path)
    if any(other.name == case.name for other in existing):
        raise QualityError(f"a case called {case.name!r} is already in the file")
    return save_cases(path, existing + [case])


def load_cases(path) -> list:
    """Read the cases file. A missing file is no cases, not an error."""
    import json
    from pathlib import Path as _Path

    target = _Path(path)
    if not target.is_file():
        return []
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise QualityError("the cases file is unreadable") from exc
    return cases_from_data(data)
