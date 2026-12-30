"""Stage three and four: put a planned patch on a branch, and let the tests decide.

The engine can already read a tree and plan a small patch. What it could not do is the part
that makes it useful and dangerous: change the code. This is that part, and it is written
to fail safely.

The rules, in the order they are enforced:

* the tree has to be clean before anything starts, so an attempt can be undone exactly;
* the patch may only write the files the plan named - a change to any other file stops it
  before a single byte is written;
* files that carry money, messages, accounts, secrets or deletion are never touched by an
  attempt, whatever the plan says;
* the work happens on a branch of the engine's own making, and never on the branch it
  started from;
* the project's own tests are run from inside the engine and their real output is read;
  a run that reports no tests at all is a failure, not a pass;
* green leaves the branch in place and says a pull request can be opened; red puts the
  tree back, throws the branch away and records which tests failed;
* every attempt is written to a log that is only ever appended to, so what it tried is not
  something anyone has to remember.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

GREEN = "green"
RED = "red"

#: Paths an attempt may never touch, whoever asked.
GUARDED = ("payment", "checkout", "transfer", "send_message", "send_email", "accounts",
           "secrets", "keystore", "delete", "signing")

_RAN = re.compile(r"Ran (\d+) test")
_FAILED = re.compile(r"^(FAILED|ERROR)", re.MULTILINE)
_FAIL_NAME = re.compile(r"^(?:FAIL|ERROR): (\S+)", re.MULTILINE)


class ApplyError(RuntimeError):
    """The attempt cannot be made as asked."""


@dataclass
class Attempt:
    """One try, as it will be read later."""

    attempt_id: str
    branch: str
    title: str
    files: list = field(default_factory=list)
    outcome: str = ""
    tests_ran: int = 0
    failed_tests: list = field(default_factory=list)
    note: str = ""
    at: str = ""

    def as_dict(self) -> dict:
        return {"attempt": self.attempt_id, "branch": self.branch, "title": self.title,
                "files": list(self.files), "outcome": self.outcome,
                "tests_ran": self.tests_ran, "failed_tests": list(self.failed_tests),
                "note": self.note, "at": self.at}


def _git(repo: Path, *args, timeout: int = 120) -> str:
    done = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                          timeout=timeout)
    if done.returncode != 0:
        raise ApplyError(f"git {' '.join(args)} failed: {(done.stderr or done.stdout).strip()[:300]}")
    return done.stdout


def _clean(repo: Path) -> None:
    if not (repo / ".git").exists():
        raise ApplyError(f"{repo} is not a git repository")
    if _git(repo, "status", "--porcelain").strip():
        raise ApplyError("the tree has changes in it; an attempt needs a clean tree to undo")


def _guard(path: str) -> None:
    lowered = path.lower()
    for word in GUARDED:
        if word in lowered:
            raise ApplyError(f"{path!r} carries {word}, and an attempt never touches that")


def run_tests(repo: Path, command, *, timeout: int = 900) -> dict:
    """Run the project's tests and read what really happened."""
    if not command:
        raise ApplyError("an attempt runs the project's tests; there is no command to run")
    # Run the tests against the source that is on disk, not against a bytecode cache: a
    # cache written a moment earlier by a different version of the file would make a
    # failing test look like it passed, which is the worst possible bug in this engine.
    environment = dict(os.environ)
    environment["PYTHONPYCACHEPREFIX"] = tempfile.mkdtemp(prefix="engine-pyc-")
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run(command, cwd=str(repo), shell=isinstance(command, str),
                          capture_output=True, text=True, timeout=timeout, env=environment)
    output = (done.stdout or "") + (done.stderr or "")
    ran = _RAN.search(output)
    count = int(ran.group(1)) if ran else 0
    failed = sorted(set(_FAIL_NAME.findall(output)))
    ok = done.returncode == 0 and count > 0
    note = "no tests ran, which is not a pass" if count == 0 else (
        "the tests failed" if not ok else "the tests passed")
    return {"ok": ok, "tests_ran": count, "failed_tests": failed, "note": note,
            "tail": output[-1500:]}


def apply_and_test(repo, plan, changes, *, test_command, log_path, timeout: int = 900,
                   attempt_id: str | None = None) -> Attempt:
    """Write the patch on its own branch and let the project's tests decide what happens."""
    repo = Path(repo)
    _clean(repo)
    if not getattr(plan, "files", None):
        raise ApplyError("a plan with no files is not a patch")
    if not getattr(plan, "branch", ""):
        raise ApplyError("a plan without a branch cannot be applied")
    if plan.branch.lower() in ("main", "master", "head"):
        raise ApplyError("an attempt never works on " + plan.branch)
    allowed = {str(item) for item in plan.files}
    for path in changes:
        if str(path) not in allowed:
            raise ApplyError(f"{path!r} is not in the plan, so the attempt will not touch it")
        _guard(str(path))
    base = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").strip()
    if base == plan.branch:
        raise ApplyError("the plan's branch is the branch we are already on")
    if _git(repo, "branch", "--list", plan.branch).strip():
        raise ApplyError(f"a branch called {plan.branch!r} already exists")
    identifier = attempt_id or time.strftime("%Y%m%dT%H%M%S", time.gmtime())
    attempt = Attempt(attempt_id=identifier, branch=plan.branch, title=plan.title,
                      files=sorted(allowed),
                      at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    _git(repo, "checkout", "-q", "-b", plan.branch)
    try:
        for path, text in changes.items():
            target = repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(text), encoding="utf-8")
        _git(repo, "add", "--", *changes.keys())
        _git(repo, "commit", "-q", "-m", f"{plan.title}\n\nAttempted by the self-development engine.")
        result = run_tests(repo, test_command, timeout=timeout)
    except subprocess.TimeoutExpired:
        result = {"ok": False, "tests_ran": 0, "failed_tests": [],
                  "note": "the tests did not finish in time", "tail": ""}
    except Exception as exc:
        result = {"ok": False, "tests_ran": 0, "failed_tests": [],
                  "note": f"{type(exc).__name__}: {exc}", "tail": ""}
    attempt.tests_ran = result["tests_ran"]
    attempt.failed_tests = result["failed_tests"]
    attempt.note = result["note"]
    if result["ok"]:
        attempt.outcome = GREEN
        attempt.note = "green: the branch is kept and a pull request can be opened"
        # The work stays on its branch; the person is left where they were.
        _git(repo, "checkout", "-q", base)
    else:
        attempt.outcome = RED
        _git(repo, "checkout", "-q", base)
        _git(repo, "branch", "-D", plan.branch)
        attempt.note = f"red: the branch was thrown away; {result['note']}"
    _log(Path(log_path), attempt)
    return attempt


def _log(path: Path, attempt: Attempt) -> None:
    """Append one line. Nothing already in the log is ever rewritten."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(attempt.as_dict(), ensure_ascii=False, sort_keys=True) + "\n")


def attempts(log_path) -> list:
    """Every attempt so far, oldest first."""
    path = Path(log_path)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def summary(log_path) -> dict:
    """How the engine has been doing, counted rather than remembered."""
    rows = attempts(log_path)
    green = sum(1 for row in rows if row.get("outcome") == GREEN)
    return {"attempts": len(rows), "green": green, "red": len(rows) - green}
