"""A case can be written from the screen, and the file it lands in is still the truth.

The screen used to tell the person to hand-write `quality_cases.json` in the shape it wanted - the
kind of instruction that means the feature exists and is unusable. "ADD A CASE" takes a name, the
points an answer has to make and the words it must not say, and writes them into the same file the
screen reads.

The rules the file already had are kept, because a case is a claim about quality and a quiet
overwrite would throw one away: a name that is already in the file is refused, a case that fails
validation writes nothing, and a file that cannot be read is not clobbered.

No Qt needed for the file rules; the screen's own path is checked where Qt is installed.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import quality_eval

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; quality-screen installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


class TheFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "quality_cases.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_case_written_to_a_file_that_did_not_exist_can_be_read_back(self):
        case = quality_eval.Case(name="greeting", points=("hello", "name"))
        quality_eval.add_case(self.path, case)

        back = quality_eval.load_cases(self.path)
        self.assertEqual([c.name for c in back], ["greeting"])
        self.assertEqual(back[0].points, ("hello", "name"))

    def test_the_file_is_plain_json_a_person_can_still_edit(self):
        quality_eval.add_case(self.path, quality_eval.Case(name="one", points=("a",), threshold=0.5))
        body = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(body[0]["name"], "one")
        self.assertEqual(body[0]["threshold"], 0.5)
        self.assertEqual(body[0]["points"], ["a"])

    def test_a_second_case_with_the_same_name_is_refused_and_the_file_is_untouched(self):
        quality_eval.add_case(self.path, quality_eval.Case(name="one", points=("a",)))
        before = self.path.read_bytes()

        with self.assertRaises(quality_eval.QualityError) as caught:
            quality_eval.add_case(self.path, quality_eval.Case(name="one", points=("b",)))

        self.assertIn("already", str(caught.exception))
        self.assertEqual(self.path.read_bytes(), before)

    def test_a_case_with_no_points_is_refused_before_anything_is_written(self):
        with self.assertRaises(quality_eval.QualityError):
            quality_eval.Case(name="empty", points=())
        self.assertFalse(self.path.exists())

    def test_a_file_that_is_not_a_cases_file_is_not_clobbered(self):
        self.path.write_text('{"not": "a list"}', encoding="utf-8")
        before = self.path.read_bytes()

        with self.assertRaises(quality_eval.QualityError):
            quality_eval.add_case(self.path, quality_eval.Case(name="one", points=("a",)))

        self.assertEqual(self.path.read_bytes(), before)

    def test_a_threshold_outside_zero_and_one_is_refused(self):
        with self.assertRaises(quality_eval.QualityError):
            quality_eval.Case(name="one", points=("a",), threshold=1.5)


class TheScreen(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.quality_screen import QualityScreen
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "quality_cases.json"
        self.screen = QualityScreen(cases_path=self.path, answer="hello there")

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    @NEEDS_QT
    def test_typing_a_case_and_saving_it_puts_it_in_the_picker(self):
        result = self.screen.add_case("greeting", "hello | there", "sorry")

        self.assertTrue(result["ok"], result)
        self.assertGreaterEqual(self.screen._picker.findText("greeting"), 0)
        saved = quality_eval.load_cases(self.path)
        self.assertEqual(saved[0].points, ("hello", "there"))
        self.assertEqual(saved[0].forbidden, ("sorry",))

    @NEEDS_QT
    def test_a_case_with_no_points_says_why_and_writes_nothing(self):
        result = self.screen.add_case("empty", "")

        self.assertFalse(result["ok"])
        said = (self.screen.detail() + " " + result["error"]).lower()
        self.assertIn("not saved", said)
        self.assertIn("what an answer has to make", said)
        self.assertFalse(self.path.exists(), "a refused case still created the file")

    @NEEDS_QT
    def test_saving_the_same_name_twice_is_refused_and_the_first_case_stays(self):
        self.screen.add_case("greeting", "hello")
        before = self.path.read_bytes()

        result = self.screen.add_case("greeting", "different")

        self.assertFalse(result["ok"])
        self.assertEqual(self.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
