"""A dry run that says what would happen, and does none of it.

The guarantee that matters is the second half: the executor is wired to fail if it is ever called,
so a preview that quietly ran something cannot pass.
"""
import tempfile
import unittest
from pathlib import Path

from core import device_action, plan_preview


def machine(with_executor=False, agreed=False):
    def explode(action):
        raise AssertionError(f"the preview executed something: {action.kind} {action.what}")

    built = device_action.Machine(log_path=None,
                                 executor=explode if with_executor else None)
    if agreed:
        built.agree_to_session()
    return built


def action(kind="read_log", what="the last run", where="the repo"):
    return device_action.Action(kind=kind, what=what, where=where, why="to see what happened")


class PreviewTests(unittest.TestCase):
    def test_it_lists_every_step_with_what_it_would_do(self):
        result = plan_preview.preview(machine(agreed=True), [action(), action()])
        self.assertEqual(len(result.steps), 2)
        self.assertIn("read_log", result.steps[0].would)

    def test_a_read_is_a_read_and_a_change_is_a_change(self):
        result = plan_preview.preview(machine(agreed=True),
                                      [action("read_log"), action("run_command")])
        self.assertEqual(result.steps[0].effect, plan_preview.READ)
        self.assertEqual(result.steps[1].effect, plan_preview.CHANGE)

    def test_nothing_is_executed(self):
        # the machine's executor raises if it is ever reached, so this passing is the guarantee
        result = plan_preview.preview(machine(with_executor=True, agreed=True),
                                      [action(), action("run_command")])
        self.assertEqual(len(result.steps), 2)

    def test_a_run_with_everything_agreed_can_run(self):
        result = plan_preview.preview(machine(agreed=True), [action()])
        self.assertTrue(result.can_run())
        self.assertEqual(result.blocked_at, None)

    def test_a_change_without_its_own_agreement_blocks_the_run(self):
        result = plan_preview.preview(machine(agreed=True), [action("run_command")])
        self.assertFalse(result.can_run())
        self.assertEqual(result.blocked_at, 0)

    def test_a_read_without_the_session_agreed_blocks_the_run(self):
        result = plan_preview.preview(machine(), [action()])
        self.assertFalse(result.can_run())

    def test_what_comes_after_the_block_is_marked_not_reached(self):
        result = plan_preview.preview(machine(agreed=True),
                                      [action("run_command"), action()])
        self.assertTrue(result.steps[0].reached)
        self.assertFalse(result.steps[1].reached)

    def test_the_count_of_things_needing_agreement_is_the_reached_ones(self):
        result = plan_preview.preview(machine(), [action(), action(), action()])
        self.assertEqual(result.needs_agreement(), 1)

    def test_the_count_of_changes_is_only_the_reached_ones(self):
        result = plan_preview.preview(machine(agreed=True),
                                      [action("run_command"), action("run_command")])
        self.assertEqual(result.changes(), 1)

    def test_each_step_says_why_it_is_allowed_or_not(self):
        result = plan_preview.preview(machine(), [action()])
        self.assertTrue(result.steps[0].reason.strip())

    def test_a_plan_with_nothing_in_it_is_refused(self):
        with self.assertRaises(plan_preview.PreviewError):
            plan_preview.preview(machine(), [])

    def test_something_that_is_not_an_action_is_refused(self):
        with self.assertRaises(plan_preview.PreviewError):
            plan_preview.preview(machine(), ["read the log"])

    def test_a_preview_needs_a_machine(self):
        with self.assertRaises(plan_preview.PreviewError):
            plan_preview.preview({}, [action()])

    def test_the_preview_reads_as_a_list_a_screen_can_show(self):
        rows = plan_preview.preview(machine(agreed=True), [action()]).as_list()
        for key in ("kind", "what", "where", "effect", "allowed", "reason", "would", "reached"):
            self.assertIn(key, rows[0])


if __name__ == "__main__":
    unittest.main()
