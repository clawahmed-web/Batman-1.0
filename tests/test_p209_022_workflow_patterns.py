"""Every test pattern a workflow runs matches at least one file.

A workflow that runs `unittest discover -p "some_pattern.py"` and matches nothing exits non-zero,
so a typo in a pattern turns a job red for a reason that has nothing to do with the product. That
happened twice: once with test_*notification*.py, once with test_*assistant_control*.py.

This test reads the workflows the way GitHub does - as text with `-p "pattern"` in it - and fails
when a pattern would run nothing. It is deliberately a plain scan rather than a YAML parser: the
workflows are the input, and a pattern is a pattern wherever it appears.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
TESTS = ROOT / "tests"

PATTERN = re.compile(r'-p\s+"([^"]+)"')


def patterns() -> list:
    found = []
    for path in sorted(WORKFLOWS.glob("*.yml")):
        for match in PATTERN.finditer(path.read_text(encoding="utf-8")):
            pattern = match.group(1)
            if "$" in pattern:
                # A shell variable: the workflow builds the pattern while it runs, so there is no
                # literal file to check here.
                continue
            found.append((path.name, pattern))
    return found


class PatternTests(unittest.TestCase):
    def test_there_are_workflows_to_check(self):
        self.assertTrue(patterns(), "no workflow runs a test pattern any more")

    def test_every_pattern_matches_at_least_one_file(self):
        empty = [(name, pattern) for name, pattern in patterns()
                 if not list(TESTS.glob(pattern))]
        self.assertEqual(empty, [], "these patterns would run nothing, and discovery with no "
                                    "tests exits non-zero: " + ", ".join(
                                        f"{name}: {pattern}" for name, pattern in empty))


if __name__ == "__main__":
    unittest.main()
