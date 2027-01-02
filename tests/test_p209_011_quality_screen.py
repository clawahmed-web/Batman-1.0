"""quality_eval reaches a screen, and the screen refuses to score against a case nobody wrote.

The rule the module states is that a case has to be written down before an answer can be measured
against it; this suite holds the screen to that, and to naming what was missing rather than a bare
percentage.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import quality_eval

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; quality-01 installs it")

_APP = None

CASES = [
    {"name": "mentions the date", "points": ["12 May"], "forbidden": ["maybe"]},
    {"name": "no promises", "points": ["I checked"], "threshold": 0.5},
]


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


class CasesFileTests(unittest.TestCase):
    """Pure: reading the file a person writes, and refusing one that is not that shape."""

    def write(self, payload):
        folder = Path(tempfile.mkdtemp())
        path = folder / quality_eval.CASES_FILE
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_a_missing_file_is_no_cases_not_an_error(self):
        self.assertEqual(quality_eval.load_cases("/tmp/no-such-cases-1234.json"), [])

    def test_the_cases_are_read_with_their_points_and_thresholds(self):
        cases = quality_eval.load_cases(self.write(CASES))
        self.assertEqual([case.name for case in cases], ["mentions the date", "no promises"])
        self.assertEqual(cases[1].threshold, 0.5)

    def test_a_case_with_no_points_is_refused(self):
        with self.assertRaises(quality_eval.QualityError):
            quality_eval.load_cases(self.write([{"name": "empty", "points": []}]))

    def test_two_cases_with_one_name_are_refused(self):
        with self.assertRaises(quality_eval.QualityError):
            quality_eval.load_cases(self.write([{"name": "x", "points": ["a"]},
                                                {"name": "x", "points": ["b"]}]))

    def test_a_file_that_is_not_a_list_is_refused(self):
        with self.assertRaises(quality_eval.QualityError):
            quality_eval.load_cases(self.write({"cases": []}))


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    def screen(self, answer, cases=CASES):
        from gui.quality_screen import QualityScreen

        qt_app()
        folder = Path(tempfile.mkdtemp())
        path = folder / quality_eval.CASES_FILE
        if cases is not None:
            path.write_text(json.dumps(cases), encoding="utf-8")
        return QualityScreen(cases_path=path, answer=answer)

    def test_an_answer_that_makes_every_point_passes(self):
        screen = self.screen("The meeting is on 12 May and I checked.")
        scored = screen.check()
        self.assertTrue(scored.answered)
        self.assertEqual(scored.missing, ())
        self.assertIn("Passed", screen.detail())
        screen.close()

    def test_an_answer_that_misses_a_point_says_which(self):
        screen = self.screen("I checked, it is soon.")
        screen.check()
        self.assertIn("12 May", screen.detail())
        screen.close()

    def test_saying_what_it_should_not_is_named(self):
        screen = self.screen("maybe on 12 May, I checked")
        screen.check()
        self.assertIn("maybe", screen.detail())
        screen.close()

    def test_no_cases_file_says_so_instead_of_inventing_one(self):
        screen = self.screen("anything", cases=None)
        self.assertTrue(screen.headline())
        self.assertIsNone(screen.check())
        screen.close()


@NEEDS_QT
class ReachableTests(unittest.TestCase):
    def test_the_setup_drawer_offers_the_button(self):
        import inspect

        qt_app()
        from gui import window as window_module

        source = inspect.getsource(window_module.MainWindow._build_quick_drawer)
        self.assertIn("CHECK THE LAST ANSWER", source)
        self.assertIn("self._open_quality", source)

    def test_the_opener_builds_the_screen(self):
        from PyQt6.QtWidgets import QWidget
        from gui import window as window_module

        qt_app()

        class Log:
            def append_log(self, text):
                pass

        class Stub(QWidget):
            def __init__(self):
                super().__init__()
                self._log = Log()
                self._quality_screen = None
                self._assistant_session_registry = None

        stub = Stub()
        window_module.MainWindow._open_quality(stub)
        self.assertIsNotNone(stub._quality_screen)
        stub._quality_screen.close()
        stub.close()


if __name__ == "__main__":
    unittest.main()
