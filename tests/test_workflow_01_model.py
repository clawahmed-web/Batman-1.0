"""Workflows as data: checked before they run, and refusing what cannot be trusted.

The matrix asks for a Workflow Builder and none of it existed. The part that can be
built and tested without a screen is the workflow itself, and the failures worth
catching are the ones a drag-and-drop screen makes easy:

- a step that is not condition, action, delay or loop is refused;
- a loop without a bounded count, a delay without a duration, a condition without a
  field or operator, and an action naming a tool the app does not have, are refused;
- a step that names a token, password or key is refused: secrets live in the vault;
- export writes a digest, and load refuses a file changed after it was saved;
- a dry run lists what would run, in order, against a context, and calls nothing.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import workflow_model as wf


def basic(**overrides):
    body = {
        "id": "daily-brief",
        "name": "Daily brief",
        "trigger": {"kind": "schedule", "at": "08:00"},
        "steps": [
            {"kind": "condition", "field": "hour", "operator": "less_than", "value": 12},
            {"kind": "action", "tool": "web_search", "params": {"query": "news"}},
            {"kind": "delay", "seconds": 5},
            {"kind": "loop", "count": 2, "steps": [{"kind": "action", "tool": "reminder"}]},
        ],
    }
    body.update(overrides)
    return body


class ValidationTests(unittest.TestCase):
    def test_a_reasonable_workflow_passes(self):
        self.assertEqual(wf.validate(basic())["id"], "daily-brief")

    def test_the_shape_is_required(self):
        for broken in ({"name": "x", "trigger": {"kind": "manual"}, "steps": [{"kind": "delay", "seconds": 1}]},
                       {"id": "x", "trigger": {"kind": "manual"}, "steps": [{"kind": "delay", "seconds": 1}]},
                       {"id": "x", "name": "n", "steps": [{"kind": "delay", "seconds": 1}]},
                       {"id": "x", "name": "n", "trigger": {"kind": "manual"}, "steps": []}):
            with self.subTest(broken=broken):
                with self.assertRaises(wf.WorkflowError):
                    wf.validate(broken)

    def test_an_unknown_trigger_or_step_kind_is_refused(self):
        with self.assertRaises(wf.WorkflowError):
            wf.validate(basic(trigger={"kind": "telepathy"}))
        with self.assertRaises(wf.WorkflowError):
            wf.validate(basic(steps=[{"kind": "teleport"}]))

    def test_a_delay_needs_a_positive_duration(self):
        for seconds in (0, -5, "5", None):
            with self.subTest(seconds=seconds):
                with self.assertRaises(wf.WorkflowError):
                    wf.validate(basic(steps=[{"kind": "delay", "seconds": seconds}]))

    def test_a_loop_needs_a_bounded_count_and_steps(self):
        for step in ({"kind": "loop", "steps": [{"kind": "delay", "seconds": 1}]},
                     {"kind": "loop", "count": 0, "steps": [{"kind": "delay", "seconds": 1}]},
                     {"kind": "loop", "count": 5000, "steps": [{"kind": "delay", "seconds": 1}]},
                     {"kind": "loop", "count": 2, "steps": []}):
            with self.subTest(step=step):
                with self.assertRaises(wf.WorkflowError):
                    wf.validate(basic(steps=[step]))

    def test_a_condition_needs_a_field_and_a_known_operator(self):
        with self.assertRaises(wf.WorkflowError):
            wf.validate(basic(steps=[{"kind": "condition", "operator": "equals", "value": 1}]))
        with self.assertRaises(wf.WorkflowError):
            wf.validate(basic(steps=[{"kind": "condition", "field": "x", "operator": "roughly"}]))

    def test_an_action_must_name_a_tool_the_app_has(self):
        with self.assertRaises(wf.WorkflowError) as raised:
            wf.validate(basic(steps=[{"kind": "action", "tool": "launch_missiles"}]))
        self.assertIn("launch_missiles", str(raised.exception))

    def test_a_secret_in_a_step_is_refused(self):
        for name in ("api_key", "token", "password", "openai_secret"):
            with self.subTest(name=name):
                with self.assertRaises(wf.WorkflowError) as raised:
                    wf.validate(basic(steps=[{"kind": "action", "tool": "web_search",
                                              "params": {name: "sk-123"}}]))
                self.assertIn("vault", str(raised.exception))


class SaveLoadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "daily.json"

    def test_export_and_load_round_trip(self):
        wf.export(basic(), self.path)
        loaded = wf.load(self.path)
        self.assertEqual(loaded["id"], "daily-brief")
        self.assertEqual(len(loaded["steps"]), 4)

    def test_a_file_changed_after_saving_is_refused(self):
        wf.export(basic(), self.path)
        body = json.loads(self.path.read_text(encoding="utf-8"))
        body["steps"].append({"kind": "action", "tool": "open_app"})
        self.path.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(wf.WorkflowError) as raised:
            wf.load(self.path)
        self.assertIn("changed after it was saved", str(raised.exception))

    def test_a_file_that_is_not_a_workflow_is_refused(self):
        self.path.write_text(json.dumps({"hello": "world"}), encoding="utf-8")
        with self.assertRaises(wf.WorkflowError):
            wf.load(self.path)

    def test_a_missing_file_is_named(self):
        with self.assertRaises(wf.WorkflowError) as raised:
            wf.load(self.path)
        self.assertIn("no workflow", str(raised.exception))


class DryRunTests(unittest.TestCase):
    def test_a_passing_condition_lets_the_rest_run(self):
        body = wf.dry_run(basic(), {"hour": 9})
        self.assertEqual(body["actions"], ["web_search", "reminder", "reminder"])
        self.assertTrue(any("wait=5s" in step for step in body["steps"]))
        self.assertTrue(any("repeat=2x" in step for step in body["steps"]))

    def test_a_failing_condition_stops_the_list_and_is_reported(self):
        body = wf.dry_run(basic(), {"hour": 15})
        self.assertEqual(body["actions"], [])
        self.assertTrue(body["skipped"])
        self.assertIn("no", body["skipped"][0])

    def test_a_dry_run_calls_nothing(self):
        # There is no call to make: the run returns a description and no side effect.
        body = wf.dry_run(basic(), {"hour": 1})
        self.assertIn("steps", body)
        self.assertNotIn("results", body)


if __name__ == "__main__":
    unittest.main()
