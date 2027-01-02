"""private_visibility is applied where memory is shown, and the panel says what it hid.

The rule is that the private side never appears outside its own screen. The panel that lists what the
assistant remembers is the surface where that matters most, so these tests hold it there: a row that
says it belongs to the private side is not shown, its text is not printed, and the panel says how many
rows it left out instead of pretending they were never stored.
"""
from __future__ import annotations

import importlib.util
import unittest
from unittest import mock

from core import private_visibility

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; visibility-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


class RuleTests(unittest.TestCase):
    """The core rule, on a machine with no Qt."""

    def test_a_row_that_says_it_is_private_is_dropped(self):
        visible, hidden = private_visibility.for_normal([
            {"text": "likes tea"},
            {"text": "a private session", "mode": "private"},
        ])
        self.assertEqual([row["text"] for row in visible], ["likes tea"])
        self.assertEqual(hidden, 1)

    def test_a_row_marked_as_a_private_session_is_dropped(self):
        visible, hidden = private_visibility.for_normal([
            {"text": "x", "kind": "private_session"},
        ])
        self.assertEqual(hidden, 1)

    def test_an_ordinary_path_is_not_treated_as_private(self):
        visible, hidden = private_visibility.for_normal([{"text": "x", "path": "/tmp/notes.json"}])
        self.assertEqual(hidden, 0)

    def test_a_row_that_is_not_a_dict_is_not_shown(self):
        visible, hidden = private_visibility.for_normal(["just a string"])
        self.assertEqual(visible, [])
        self.assertEqual(hidden, 1)

    def test_ordinary_rows_pass_through(self):
        rows = [{"text": "likes tea", "category": "preference"}]
        visible, hidden = private_visibility.for_normal(rows)
        self.assertEqual(visible, rows)
        self.assertEqual(hidden, 0)


@NEEDS_QT
class MemoryPanelTests(unittest.TestCase):
    """The panel really applies it: a private row's text never reaches the screen."""

    @staticmethod
    def fact(text, **extra):
        """A fact row shaped the way memory_review_snapshot really returns them."""
        row = {"category": "preference", "key": text, "value": text, "updated": "2026-12-31",
               "fingerprint": "{}"}
        row.update(extra)
        return row

    def panel(self, facts, sessions=()):
        from gui.overlays import MemoryOverlay

        qt_app()
        snapshot = {"facts": list(facts), "sessions": list(sessions),
                    "path": __import__("pathlib").Path("/tmp/does-not-matter/memory.json")}
        with mock.patch("memory.memory_manager.memory_review_snapshot", lambda profile_id: snapshot), \
             mock.patch("core.runtime_identity.runtime_profile",
                        lambda: type("P", (), {"id": "alfred", "display_name": "Alfred"})()):
            return MemoryOverlay()

    def labels(self, widget):
        from PyQt6.QtWidgets import QLabel

        return " | ".join(child.text() for child in widget.findChildren(QLabel))

    def test_a_private_row_is_not_shown_and_is_counted(self):
        panel = self.panel([self.fact("a very private session detail", mode="private"),
                            self.fact("likes tea")])
        shown = self.labels(panel)
        self.assertNotIn("a very private session detail", shown)
        self.assertIn("1", shown)
        panel.close()

    def test_a_panel_with_nothing_private_says_nothing_about_hiding(self):
        panel = self.panel([self.fact("likes tea")])
        self.assertNotIn("جلسة خاصة", self.labels(panel))
        panel.close()


if __name__ == "__main__":
    unittest.main()
