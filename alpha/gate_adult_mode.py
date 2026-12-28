"""The acceptance gate for Adult Fantasy Mode.

Runs every mode suite and the storage family it depends on, and fails when any of
them fails. A gate that ran nothing does not pass: an empty run is a failure, so a
renamed or missing suite cannot make a release look safe.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
MODE_PATTERN = "test_p208_1*_adult_mode_*.py"


class GateError(RuntimeError):
    """The gate cannot run as asked."""


def mode_suites() -> list[str]:
    """Every mode suite in the tree, by module name."""
    if not TESTS.is_dir():
        raise GateError("The tests folder is missing")
    return sorted(path.stem for path in TESTS.glob(MODE_PATTERN))


def run_suite(module: str) -> tuple[bool, str]:
    """Run one suite in the application's import layout."""
    environment = dict(os.environ)
    # The tests folder is not a package, so each suite is run the way the
    # workflows run it: discovery with the file name as the pattern.
    environment["PYTHONPATH"] = "app"
    environment.setdefault("QT_QPA_PLATFORM", "offscreen")
    completed = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", f"{module}.py", "-v"],
        cwd=str(ROOT),
        env=environment,
        capture_output=True,
        text=True,
        timeout=600,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode == 0, output


def gate(suites: list[str], runner=run_suite) -> dict:
    """Run each suite and report which ones failed."""
    suites = list(suites or [])
    if not suites:
        raise GateError("The gate has nothing to run, so it cannot pass")
    results = []
    for module in suites:
        try:
            ok, output = runner(module)
        except Exception as exc:  # a suite that cannot even start is a failure
            ok, output = False, f"{type(exc).__name__}: {exc}"
        results.append({"suite": module, "ok": bool(ok), "output": output})
    failed = [row["suite"] for row in results if not row["ok"]]
    return {"ok": not failed, "ran": len(results), "failed": failed, "results": results}


def report(verdict: dict) -> str:
    """One readable verdict for the release notes and the log."""
    if verdict["ok"]:
        return f"Adult Fantasy Mode gate passed: {verdict['ran']} suites, no failures."
    return (
        f"Adult Fantasy Mode gate failed: {len(verdict['failed'])} of "
        f"{verdict['ran']} suites failed - " + ", ".join(verdict["failed"])
    )


def expand(patterns: list[str]) -> list[str]:
    """Turn file patterns into suite names, so the gate can cover a wider family."""
    names = []
    for pattern in patterns:
        names.extend(path.stem for path in sorted(TESTS.glob(pattern)))
    return sorted(dict.fromkeys(names))


def main(argv=None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    suites = expand(argv) if any("*" in item for item in argv) else (argv or mode_suites())
    try:
        verdict = gate(suites)
    except GateError as exc:
        print(f"Adult Fantasy Mode gate refused: {exc}")
        return 2
    print(report(verdict))
    out = Path(os.environ.get("GATE_REPORT", "gate-adult-mode.json"))
    out.write_text(json.dumps(verdict, indent=2), encoding="utf-8")
    return 0 if verdict["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
