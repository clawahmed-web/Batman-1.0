"""The status board reaches a screen, and a section that did not report is named as missing.

core.status_board could say what the app, the assistants, the models and the machine are doing and
no screen showed it. This suite holds the end that now does: the six sections, the reason for each
one that is unknown, and a summary that counts what answered instead of implying all is well.

The read lives in core.status_sources, so most of this runs with no Qt at all.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import status_board, status_sources

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; status-screen-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def partial_sources():
    """Two sections that answer, one that fails, and three nobody gave a source for."""
    return {
        "assistants": lambda: {"count": 2, "active": "Alfred"},
        "models": lambda: {"model": "llama3.2", "provider": "ollama", "url": "http://localhost:11434"},
        "resources": lambda: (_ for _ in ()).throw(RuntimeError("psutil is not installed")),
    }


class ReadTests(unittest.TestCase):
    """What the screen reads, with no Qt involved."""

    def test_every_section_is_present_even_when_nothing_answered(self):
        read = status_sources.read(partial_sources)
        self.assertEqual(sorted(read["board"]["sections"]), sorted(status_board.SECTIONS))

    def test_a_section_with_no_source_is_unknown_with_the_reason(self):
        read = status_sources.read(partial_sources)
        self.assertEqual(read["board"]["sections"]["devices"]["status"], status_board.UNKNOWN)
        self.assertIn("no source", read["board"]["sections"]["devices"]["reason"])

    def test_a_source_that_fails_is_unknown_with_its_own_reason(self):
        read = status_sources.read(partial_sources)
        section = read["board"]["sections"]["resources"]
        self.assertEqual(section["status"], status_board.UNKNOWN)
        self.assertIn("psutil", section["reason"])

    def test_a_section_that_answered_carries_its_own_numbers(self):
        read = status_sources.read(partial_sources)
        self.assertEqual(read["board"]["sections"]["assistants"]["data"]["count"], 2)

    def test_the_summary_counts_what_answered_instead_of_saying_all_is_well(self):
        read = status_sources.read(partial_sources)
        self.assertIn("2 of 6", read["summary"])
        self.assertIn("resources", read["summary"])

    def test_the_real_collector_hands_on_the_modules_it_has(self):
        collected = status_sources.collect()
        self.assertIn("assistants", collected)
        self.assertTrue(all(callable(source) for source in collected.values()))


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    """The screen shows that board, and a board that cannot be read is said plainly."""

    def test_the_screen_lists_the_sections_and_the_summary(self):
        from gui.status_screen import StatusScreen

        qt_app()
        screen = StatusScreen(data=partial_sources)
        try:
            body = screen._body.toPlainText()
            self.assertIn("ASSISTANTS", body)
            self.assertIn("no source", body)
            self.assertIn("2 of 6", screen._summary.text())
        finally:
            screen.close()

    def test_a_collector_that_fails_is_said_instead_of_an_empty_panel(self):
        from gui.status_screen import StatusScreen

        qt_app()
        screen = StatusScreen(data=lambda: (_ for _ in ()).throw(RuntimeError("the machine said no")))
        try:
            self.assertIn("the machine said no", screen._body.toPlainText())
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
