"""private_audit is reachable from a screen, and the screen shows what it read.

Ahmed's rule of 31 Dec: nothing counts as done until something in the interface reaches it. These
tests are the "reaches it" part: the private space opens the screen, the screen reads the mode's
real trail file, and a line that carries a secret is reported rather than shown as clean.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
import unittest.mock

# Same rule as the rest of the GUI tests: no Qt on the runner means skipped, not failed.
# audit-02-screen installs Qt and runs these for real on both systems.
HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; audit-02-screen installs it")
from pathlib import Path

from core import private_audit


_APP = None


def qt_app():
    """One QApplication for the whole file. A local one is collected and takes its widgets with it."""
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def trail_with(*rows) -> Path:
    folder = Path(tempfile.mkdtemp())
    path = folder / "adult_mode_audit.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    return path


class TrailReadingTests(unittest.TestCase):
    def test_the_modes_own_rows_are_read_with_their_times(self):
        path = trail_with({"ts": 1767000000.0, "event": "unlock"},
                          {"ts": 1767000100.0, "event": "lock"})
        rows = private_audit.trail_rows(path)
        self.assertEqual([row["event"] for row in rows], ["unlock", "lock"])
        self.assertTrue(rows[0]["at"].startswith("20"))

    def test_an_empty_or_missing_trail_is_empty_not_an_error(self):
        self.assertEqual(private_audit.trail_rows(Path("/tmp/nothing-here-1234.jsonl")), [])

    def test_a_clean_trail_has_no_problems(self):
        path = trail_with({"ts": 1767000000.0, "event": "unlock"})
        self.assertEqual(private_audit.check_trail(path), [])

    def test_a_line_that_carries_a_secret_is_named(self):
        path = trail_with({"ts": 1767000000.0, "event": "unlock", "note": "password=hunter2"})
        problems = private_audit.check_trail(path)
        self.assertTrue(problems)
        self.assertEqual(problems[0]["line"], 1)


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    def screen(self, path):
        from gui.audit_screen import AuditScreen

        qt_app()
        return AuditScreen(trail_path=path)

    def test_the_screen_shows_the_events_it_read(self):
        path = trail_with({"ts": 1767000000.0, "event": "activate"},
                          {"ts": 1767000100.0, "event": "unlock"})
        screen = self.screen(path)
        text = screen.rows_text()
        self.assertIn("activate", text)
        self.assertIn("unlock", text)
        screen.close()

    def test_the_screen_says_when_there_is_nothing_yet(self):
        screen = self.screen(Path("/tmp/nothing-here-5678.jsonl"))
        self.assertEqual(screen.rows_text(), "")
        self.assertTrue(screen.problems_text())
        screen.close()

    def test_the_screen_reports_a_dirty_line(self):
        path = trail_with({"ts": 1767000000.0, "event": "unlock", "note": "password=hunter2"})
        screen = self.screen(path)
        self.assertIn("1", screen.problems_text())
        screen.close()


@NEEDS_QT
class ReachableTests(unittest.TestCase):
    """The private space has the button, and pressing it opens the screen."""

    def space(self, path):
        from core import adult_mode
        from gui.adult_mode_space import AdultModeSpace

        qt_app()
        unlocked = unittest.mock.patch.object(adult_mode, "is_unlocked", lambda: True)
        unlocked.start()
        self.addCleanup(unlocked.stop)
        return AdultModeSpace(parent=None, trail_path=path)

    def test_the_space_has_a_button_that_opens_the_audit_screen(self):
        path = trail_with({"ts": 1767000000.0, "event": "unlock"})
        space = self.space(path)
        self.assertIsNotNone(space._audit_button)
        self.assertTrue(space.open_audit())
        self.assertIn("unlock", space.audit_rows())
        space._audit_screen.close()
        space.close()

    def test_without_a_trail_the_button_does_nothing_rather_than_lie(self):
        from core import adult_mode
        from gui.adult_mode_space import AdultModeSpace

        qt_app()
        with unittest.mock.patch.object(adult_mode, "is_unlocked", lambda: True):
            space = AdultModeSpace(parent=None)
        self.assertFalse(space.open_audit())
        space.close()


if __name__ == "__main__":
    unittest.main()
