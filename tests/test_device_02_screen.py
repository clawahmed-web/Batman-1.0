"""The approval screen: the model asks, the person decides, and nothing else can agree.

The rule this holds is the one that matters: the only thing that agrees to an action is the
button a person pressed. There is no path from the loop, or from a model, to that decision.

- the screen shows the action in one line: what, where, why;
- a download also shows the file, its size, its source and its checksum;
- the three buttons answer agree, refuse and stop, and each is recorded;
- an answer that is not one of the three is refused.
"""
import tempfile
import unittest
from pathlib import Path

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QPushButton

from core import device_action
from gui.device_approval import DeviceApproval


def action(kind="run_command", detail=None):
    return device_action.Action(kind=kind, what="run the project's tests", where="the repo",
                                why="to see whether the change works", detail=detail or {})


class ScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def screen(self, made):
        dialog = DeviceApproval(made)
        self.addCleanup(dialog.deleteLater)
        return dialog

    def labels(self, dialog):
        return " ".join(label.text() for label in dialog.findChildren(type(dialog.children()[1]))
                        if hasattr(label, "text"))

    def test_the_screen_shows_what_where_and_why_in_one_line(self):
        dialog = self.screen(action())
        text = dialog.findChildren(type(dialog.children()[1]))
        shown = " ".join(widget.text() for widget in text if hasattr(widget, "text"))
        self.assertIn("run_command", shown)
        self.assertIn("the repo", shown)
        self.assertIn("whether the change works", shown)

    def test_a_download_shows_the_file_its_size_its_source_and_its_checksum(self):
        made = action(kind="download", detail={"name": "app.exe", "size": 1200,
                                               "source": "https://example.test/app.exe",
                                               "sha256": "b" * 64})
        dialog = self.screen(made)
        shown = " ".join(widget.text() for widget in dialog.findChildren(object)
                         if hasattr(widget, "text") and hasattr(widget.text, "__call__"))
        for expected in ("app.exe", "1200", "example.test", "b" * 64):
            self.assertIn(expected, shown)

    def test_the_three_buttons_are_there_and_answer_what_they_say(self):
        dialog = self.screen(action())
        buttons = {button.text(): button for button in dialog.findChildren(QPushButton)}
        self.assertIn("موافقة", buttons)
        self.assertIn("رفض", buttons)
        self.assertIn("وقّف الحلقة", buttons)
        buttons["موافقة"].click()
        self.assertEqual(dialog.answer, "approve")

    def test_refusing_and_stopping_answer_what_they_say(self):
        for label, expected in (("رفض", "reject"), ("وقّف الحلقة", "stop")):
            dialog = self.screen(action())
            buttons = {button.text(): button for button in dialog.findChildren(QPushButton)}
            buttons[label].click()
            self.assertEqual(dialog.answer, expected)


class DecisionPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / "device.jsonl"

    def test_the_decision_on_the_screen_is_what_allows_the_action(self):
        machine = device_action.Machine(log_path=self.log)
        made = action()
        machine.decide(made, "approve")
        self.assertTrue(machine.allowed(made)[0])
        self.assertEqual(device_action.history(self.log)[0]["decision"], "approve")

    def test_the_loop_never_agrees_on_its_own(self):
        # The only place that agrees is decide(), which is called from the screen. The loop
        # asks, gets a refusal, and stops - it has no way to say yes for the person.
        machine = device_action.Machine()
        self.assertFalse(machine.allowed(action())[0])
        self.assertFalse(machine.session_agreed)


if __name__ == "__main__":
    unittest.main()
