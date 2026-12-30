"""Checking a skeleton before it is trusted, because a bad rig is found too late.

The matrix asks for a Rig, Bones and Skeleton check before a model is accepted. A model
with a broken skeleton looks fine until it moves: a bone whose parent is missing, two
bones with the same name, a loop in the hierarchy, or a vertex whose weights do not add up.
By then the animation work is already done on top of it.

The rules:

* every bone has a name that is unique, and a parent that exists - or no parent at all,
  which makes it a root;
* there is exactly one root; two roots is a rig that will come apart in the middle;
* the hierarchy has no loop, and the check finds it by walking, not by trusting the file;
* a vertex's weights add up to one, within a small tolerance, and point at bones that are
  there;
* the answer lists every problem with the bone it belongs to, rather than stopping at the
  first one, so a person can fix them in one pass;
* an empty skeleton is refused, not passed.
"""
from __future__ import annotations

WEIGHT_TOLERANCE = 0.01
MAX_BONES = 512


class RigError(RuntimeError):
    """The skeleton cannot be accepted as it stands."""


def _problems(skeleton) -> list:
    if not isinstance(skeleton, dict):
        raise RigError("a skeleton is a mapping with a bones list")
    bones = skeleton.get("bones")
    if not isinstance(bones, list) or not bones:
        raise RigError("a skeleton with no bones is not a skeleton")
    problems = []
    if len(bones) > MAX_BONES:
        problems.append({"kind": "too_many_bones", "bone": "",
                         "detail": f"{len(bones)} bones, over the {MAX_BONES} limit"})
    names = []
    for bone in bones:
        if not isinstance(bone, dict):
            problems.append({"kind": "not_a_bone", "bone": "", "detail": "a bone is a mapping"})
            continue
        name = str(bone.get("name") or "").strip()
        if not name:
            problems.append({"kind": "unnamed_bone", "bone": "", "detail": "a bone needs a name"})
            continue
        names.append(name)
    seen = set()
    for name in names:
        if name in seen:
            problems.append({"kind": "duplicate_bone", "bone": name,
                             "detail": "two bones share this name"})
        seen.add(name)
    known = set(names)
    parents = {}
    for bone in bones:
        if not isinstance(bone, dict):
            continue
        name = str(bone.get("name") or "").strip()
        if not name:
            continue
        parent = bone.get("parent")
        if parent in (None, ""):
            parents[name] = None
            continue
        parent = str(parent).strip()
        if parent not in known:
            problems.append({"kind": "missing_parent", "bone": name,
                             "detail": f"its parent {parent!r} is not in the skeleton"})
            continue
        parents[name] = parent
    roots = [name for name, parent in parents.items() if parent is None]
    if len(roots) > 1:
        problems.append({"kind": "several_roots", "bone": ", ".join(sorted(roots)),
                         "detail": "a skeleton has exactly one root"})
    if not roots and parents:
        problems.append({"kind": "no_root", "bone": "",
                         "detail": "every bone has a parent, so the hierarchy has no start"})
    for name in parents:
        problems.extend(_walk(parents, name))
    problems.extend(_weights(skeleton, known))
    return sorted(problems, key=lambda item: (item["kind"], item["bone"], item["detail"]))


def _walk(parents: dict, start: str) -> list:
    """Follow the parents up; coming back to where we started is a loop."""
    seen = set()
    current = start
    while current is not None:
        if current in seen:
            return [{"kind": "loop", "bone": start,
                     "detail": "the parents lead back to this bone"}]
        seen.add(current)
        current = parents.get(current)
    return []


def _weights(skeleton: dict, known: set) -> list:
    problems = []
    for vertex in skeleton.get("vertices") or []:
        if not isinstance(vertex, dict):
            problems.append({"kind": "not_a_vertex", "bone": "",
                             "detail": "a vertex is a mapping of bone to weight"})
            continue
        index = vertex.get("index", "?")
        weights = vertex.get("weights")
        if not isinstance(weights, dict) or not weights:
            problems.append({"kind": "unweighted_vertex", "bone": str(index),
                             "detail": "a vertex with no weights will not move"})
            continue
        unknown = sorted(bone for bone in weights if bone not in known)
        if unknown:
            problems.append({"kind": "weight_on_missing_bone", "bone": str(index),
                             "detail": "weights point at " + ", ".join(unknown)})
        total = sum(float(value) for value in weights.values())
        if abs(total - 1.0) > WEIGHT_TOLERANCE:
            problems.append({"kind": "weights_do_not_add_up", "bone": str(index),
                             "detail": f"the weights add up to {round(total, 3)}"})
    return problems


def check(skeleton) -> dict:
    """Every problem the skeleton has, with the bone each one belongs to."""
    problems = _problems(skeleton)
    return {"ok": not problems, "problems": problems, "count": len(problems)}


def require_ok(skeleton) -> dict:
    """Accept the skeleton, or refuse with the first few problems said out loud."""
    report = check(skeleton)
    if not report["ok"]:
        first = report["problems"][:3]
        said = "; ".join(f"{item['kind']} ({item['bone']})" for item in first)
        more = "" if report["count"] <= 3 else f" and {report['count'] - 3} more"
        raise RigError(f"the skeleton cannot be used: {said}{more}")
    return report


def summary(report: dict) -> str:
    if report["ok"]:
        return "the skeleton is usable"
    return f"{report['count']} problem(s): " + ", ".join(
        sorted({item["kind"] for item in report["problems"]}))
