"""A workflow reaches the screen in the order it would run, and the screen never pretends it ran.

core.workflow_model could validate, refuse a file edited after saving, and dry-run a workflow step
by step, and no screen could reach any of it. This suite holds the end that now can: SETUP >
WORKFLOWS opens a file, shows every step in order, names the tools it would touch, and says that no
executor exists. An unreadable or edited file is said plainly rather than drawn as a blank panel.

The decision - what a preview is made of - lives in core.workflow_model.describe, so most of this
runs on a machine with no Qt at all.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import workflow_model

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; workflow-screen-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def a_simple_workflow():
    """No condition in it: what the screen can show without a context to check against."""
    workflow = a_workflow()
    workflow["steps"] = [step for step in workflow["steps"] if step["kind"] != "condition"]
    return workflow


def a_workflow():
    return {
        "id": "morning",
        "name": "Morning brief",
        "trigger": {"kind": "schedule"},
        "steps": [
            {"kind": "condition", "field": "workday", "operator": "equals", "value": True},
            {"kind": "action", "tool": next(iter(__import__("core.capabilities",
                                                          fromlist=["TOOLS"]).TOOLS))},
            {"kind": "delay", "seconds": 30},
        ],
    }


class PreviewTests(unittest.TestCase):
    """What a preview is made of, with no Qt involved."""

    def test_the_steps_come_back_in_the_order_they_would_run(self):
        described = workflow_model.describe(a_workflow(), {"workday": True})
        self.assertEqual(len(described["steps"]), 3)
        self.assertTrue(described["steps"][0].startswith("0:condition"))
        self.assertTrue(described["steps"][1].startswith("1:action"))
        self.assertTrue(described["steps"][2].startswith("2:delay"))

    def test_a_condition_that_says_no_stops_the_rest_and_is_named(self):
        described = workflow_model.describe(a_workflow(), {"workday": False})
        self.assertEqual(described["steps"], [])
        self.assertEqual(len(described["skipped"]), 1)
        self.assertIn("workday", described["skipped"][0])

    def test_the_tools_it_would_touch_are_named(self):
        described = workflow_model.describe(a_workflow(), {"workday": True})
        self.assertEqual(len(described["actions"]), 1)

    def test_the_preview_says_that_nothing_runs(self):
        described = workflow_model.describe(a_workflow(), {"workday": True})
        self.assertIn("nothing", described["note"].lower())

    def test_a_workflow_that_is_not_one_is_refused(self):
        with self.assertRaises(workflow_model.WorkflowError):
            workflow_model.describe({"id": "x", "name": "y", "steps": []})


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    """The screen shows that preview, and an unreadable file is said plainly."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def saved(self):
        return workflow_model.export(a_simple_workflow(), self.root / "morning.json")

    def test_the_screen_lists_every_step_and_says_nothing_runs(self):
        from gui.workflow_screen import WorkflowScreen

        qt_app()
        screen = WorkflowScreen(path=str(self.saved()))
        try:
            body = screen._body.toPlainText()
            self.assertIn("0:action", body)
            self.assertIn("1:delay", body)
            self.assertIn("nothing", screen._note.text().lower())
            self.assertTrue(screen._export_btn.isEnabled())
        finally:
            screen.close()

    def test_a_file_changed_after_it_was_saved_is_refused_on_the_screen(self):
        from gui.workflow_screen import WorkflowScreen

        qt_app()
        path = self.saved()
        body = json.loads(path.read_text(encoding="utf-8"))
        body["name"] = "edited by hand"
        path.write_text(json.dumps(body), encoding="utf-8")
        screen = WorkflowScreen(path=str(path))
        try:
            self.assertIn("changed", screen._body.toPlainText())
            self.assertFalse(screen._export_btn.isEnabled())
        finally:
            screen.close()

    def test_a_missing_file_is_said_plainly_instead_of_an_empty_panel(self):
        from gui.workflow_screen import WorkflowScreen

        qt_app()
        screen = WorkflowScreen(path=str(self.root / "nope.json"))
        try:
            self.assertNotEqual(screen._body.toPlainText().strip(), "")
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
