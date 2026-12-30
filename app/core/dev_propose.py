"""Stage one of the loop: the model writes the change, and says when it is not sure.

The engine could plan a patch and apply it, but the words of the fix had to come from a
person. This asks the model for them - and treats the answer as a proposal from something
that is often wrong, which is why every part of it is checked before it can be applied.

The rules:

* the model is asked for a change in one shape only: for each file, the exact text to find
  and the text to put in its place. A model that wants to rewrite a whole file is not
  doing a small patch, and a small patch is the only thing the engine applies;
* the text to find has to be in the file exactly once - not missing, not in three places -
  or the proposal is refused, because a change that lands somewhere else is worse than no
  change;
* the files have to be in the repository, and never one that carries money, messages,
  accounts, secrets or deletion;
* the model says how sure it is. Below the bar, or an answer it did not give in the shape
  asked for, the answer is "not sure" with the reason - never a guess dressed as a patch;
* the result is a plan the engine already knows how to apply, on a branch, with the tests
  to run, so nothing here is a second way of doing it.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from core import dev_apply, dev_engine

DEFAULT_THRESHOLD = 0.6
MAX_PROMPT_CHARS = 12_000

CONTRACT = """Answer with JSON only, in this shape:
{
  "confident": true or false,
  "confidence": a number from 0 to 1,
  "reason": one sentence a person can read,
  "changes": [
    {"path": "app/core/example.py", "find": "the exact text already in the file",
     "replace": "the text that goes in its place"}
  ]
}
Rules: find must appear exactly once in the file. Keep each change small. If you cannot
make the change safely, answer with "confident": false and say why in "reason"."""


class ProposalError(RuntimeError):
    """The model's answer cannot be turned into a change."""


@dataclass
class Proposal:
    """A change the model proposed, already checked against the files on disk."""

    title: str
    why: str
    confidence: float
    plan: object
    changes: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"title": self.title, "why": self.why, "confidence": self.confidence,
                "branch": self.plan.branch, "files": list(self.plan.files),
                "tests": list(self.plan.tests)}


class NotSure(RuntimeError):
    """The model did not give an answer that is safe to act on, and said why."""

    def __init__(self, reason: str, *, answer: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.answer = answer


def build_prompt(problem: str, files: dict) -> str:
    """What the model is shown: the problem, the files, and the shape of the answer."""
    if not str(problem or "").strip():
        raise ProposalError("a proposal needs a problem to solve")
    if not files:
        raise ProposalError("a proposal needs at least one file to look at")
    parts = [CONTRACT, "", "Problem:", str(problem).strip(), ""]
    used = sum(len(part) for part in parts)
    for path, text in files.items():
        block = f"\n--- {path} ---\n{text}\n"
        if used + len(block) > MAX_PROMPT_CHARS:
            break
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def _json(answer: str) -> dict:
    text = str(answer or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text).strip()
    try:
        body = json.loads(text)
    except json.JSONDecodeError as exc:
        raise NotSure("the model did not answer in the shape it was asked for", answer=str(answer)) from exc
    if not isinstance(body, dict):
        raise NotSure("the model's answer is not an object", answer=str(answer))
    return body


def _confidence(body: dict) -> float:
    value = body.get("confidence", 0.0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise NotSure("the model did not say how sure it is", answer=json.dumps(body))
    return float(value)


def propose(problem: str, *, files, ask, branch: str, threshold: float = DEFAULT_THRESHOLD,
            title: str = "") -> Proposal:
    """Ask the model for a change, and refuse anything that is not safe to apply.

    ``files`` is a mapping of path to the file's text as it is now. ``ask`` is the model:
    it takes the prompt and returns the answer.
    """
    files = dict(files or {})
    prompt = build_prompt(problem, files)
    try:
        answer = ask(prompt)
    except Exception as exc:  # the model being down is not a patch
        raise NotSure(f"the model could not be reached: {type(exc).__name__}") from exc
    body = _json(answer)
    confidence = _confidence(body)
    if body.get("confident") is False:
        raise NotSure(str(body.get("reason") or "the model said it is not sure"), answer=str(answer))
    if confidence < threshold:
        raise NotSure(f"the model is only {round(confidence * 100)}% sure, under the "
                      f"{round(threshold * 100)}% bar it needs", answer=str(answer))
    changes_in = body.get("changes")
    if not isinstance(changes_in, list) or not changes_in:
        raise NotSure("the model proposed no change", answer=str(answer))
    changes = {}
    for item in changes_in:
        path, new_text = _one_change(item, files)
        changes[path] = new_text
    plan = dev_engine.plan_patch(title or problem.strip()[:80], branch, sorted(changes))
    return Proposal(title=plan.title, why=str(body.get("reason") or ""), confidence=confidence,
                    plan=plan, changes=changes)


def _one_change(item, files: dict) -> tuple:
    if not isinstance(item, dict):
        raise NotSure("a change has to be an object with a path, a find and a replace")
    path = str(item.get("path") or "").strip()
    find = item.get("find")
    replace = item.get("replace")
    if not path or not isinstance(find, str) or not isinstance(replace, str):
        raise NotSure("a change needs a path, the text to find and the text to put there")
    if path not in files:
        raise NotSure(f"the model wants to change {path!r}, which it was not shown")
    lowered = path.lower()
    for word in dev_apply.GUARDED:
        if word in lowered:
            raise NotSure(f"{path!r} carries {word}, and the engine never changes that")
    if not find:
        raise NotSure(f"the change to {path!r} does not say what to look for")
    current = files[path]
    seen = current.count(find)
    if seen == 0:
        raise NotSure(f"the text to find is not in {path!r}")
    if seen > 1:
        raise NotSure(f"the text to find appears {seen} times in {path!r}, so the change "
                      "would not land where the model meant")
    return path, current.replace(find, replace, 1)
