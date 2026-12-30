"""Looking at this project the way a careful maintainer would, and writing down what it finds.

The matrix asks for a self-development engine: analyse the code and its dependencies and
tests, find the defects, then prepare small patches that never land on main directly.
That is a large thing, and this is its first honest piece: the part that looks, and the
part that refuses to let a patch be planned for main.

The rules:

* the analysis only reads. It changes nothing, so it is safe to run on any tree;
* a defect is a fact with a path, not an opinion: a module with no test file that names
  it, a module that the build does not package, a file longer than the limit, a marker
  someone left behind;
* the report is sorted, so the same tree gives the same answer twice;
* a patch is planned, not applied: it names the files it would touch and the suites that
  would have to pass;
* a plan is refused unless it names a branch, and refused outright for main or master -
  the engine's own work goes to a branch, which is the rule the matrix asks for.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

MODULE_DIR = "app/core"
TEST_DIR = "tests"
BUILD_FILE = "alpha/build_alpha.py"
MAX_LINES = 800

#: A branch the engine may plan work on. Main is never one of them.
FORBIDDEN_BRANCHES = ("main", "master", "HEAD")

_TODO = re.compile(r"\b(TODO|FIXME|XXX)\b")


class EngineError(RuntimeError):
    """The analysis or the plan cannot be done as asked."""


@dataclass
class Defect:
    """Something the engine found, said as a fact with a place."""

    kind: str
    path: str
    detail: str

    def as_dict(self) -> dict:
        return {"kind": self.kind, "path": self.path, "detail": self.detail}


@dataclass
class Patch:
    """A small change the engine would make, and what has to pass for it to land."""

    title: str
    branch: str
    files: list = field(default_factory=list)
    tests: list = field(default_factory=list)
    defects: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"title": self.title, "branch": self.branch, "files": list(self.files),
                "tests": list(self.tests), "defects": list(self.defects)}


def _modules(root: Path) -> list:
    folder = root / MODULE_DIR
    if not folder.is_dir():
        raise EngineError(f"there is no {MODULE_DIR} in {root}")
    return sorted(path for path in folder.glob("*.py") if path.name != "__init__.py")


def _tests(root: Path) -> dict:
    """Which test files name which module, by reading them, not by guessing from names."""
    folder = root / TEST_DIR
    if not folder.is_dir():
        raise EngineError(f"there is no {TEST_DIR} in {root}")
    named: dict = {}
    for path in sorted(folder.glob("test_*.py")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for module in re.findall(r"core import (\w+)", text) + re.findall(r"core\.(\w+)", text):
            named.setdefault(module + ".py", []).append(path.name)
    return named


def _packaged(root: Path) -> set:
    build = root / BUILD_FILE
    if not build.is_file():
        return set()
    text = build.read_text(encoding="utf-8")
    return set(re.findall(r"'(app/core/[\w/]+\.py)'", text))


def scan(root) -> dict:
    """Read the tree and report what a maintainer would want fixed first."""
    root = Path(root)
    modules = _modules(root)
    named = _tests(root)
    packaged = _packaged(root)
    defects = []
    for module in modules:
        if module.name not in named:
            defects.append(Defect("module_without_tests", f"{MODULE_DIR}/{module.name}",
                                  "no test file names this module"))
        if packaged and f"{MODULE_DIR}/{module.name}" not in packaged:
            defects.append(Defect("module_not_packaged", f"{MODULE_DIR}/{module.name}",
                                  "the build does not package this module"))
        text = module.read_text(encoding="utf-8", errors="replace")
        lines = text.count("\n") + 1
        if lines > MAX_LINES:
            defects.append(Defect("oversized_file", f"{MODULE_DIR}/{module.name}",
                                  f"{lines} lines, over the {MAX_LINES} limit"))
        for marker in _TODO.findall(text):
            defects.append(Defect("todo_marker", f"{MODULE_DIR}/{module.name}",
                                  f"{marker} left in the file"))
    defects.sort(key=lambda item: (item.kind, item.path, item.detail))
    return {
        "modules": len(modules),
        "tested": sum(1 for module in modules if module.name in named),
        "packaged": len([module for module in modules
                         if f"{MODULE_DIR}/{module.name}" in packaged]) if packaged else None,
        "defects": [defect.as_dict() for defect in defects],
    }


def branch_ok(branch: str) -> str:
    """A branch the engine may work on: named, and not the one people live on."""
    name = str(branch or "").strip()
    if not name:
        raise EngineError("a patch has to say which branch it lands on")
    if name.lower() in FORBIDDEN_BRANCHES:
        raise EngineError("the engine never plans work directly on " + name)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{2,80}", name):
        raise EngineError(f"{name!r} is not a usable branch name")
    return name


def plan_patch(title: str, branch: str, files, defects=None) -> Patch:
    """Plan a small patch: what it touches, and what has to pass before it lands."""
    if not str(title or "").strip():
        raise EngineError("a patch needs a title a person can read")
    branch = branch_ok(branch)
    files = [str(item) for item in (files or [])]
    if not files:
        raise EngineError("a patch that touches no file is not a patch")
    tests = []
    for path in files:
        if path.startswith(MODULE_DIR + "/"):
            module = Path(path).stem
            tests.append(module)
    return Patch(title=title, branch=branch, files=sorted(files),
                 tests=sorted(set(tests)), defects=sorted(str(item) for item in (defects or [])))


def summary(report: dict) -> str:
    """One line a person can read instead of the whole report."""
    defects = report.get("defects", [])
    if not defects:
        return f"{report['modules']} modules, nothing found"
    kinds: dict = {}
    for defect in defects:
        kinds[defect["kind"]] = kinds.get(defect["kind"], 0) + 1
    parts = ", ".join(f"{count} {kind}" for kind, count in sorted(kinds.items()))
    return f"{report['modules']} modules, {len(defects)} to look at: {parts}"
