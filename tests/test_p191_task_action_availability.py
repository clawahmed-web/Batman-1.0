"""P191: action affordances follow the selected task and pending-share state."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "agent_tasks.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "AgentTaskPanel")


def method(name):
    return next(node for node in PANEL.body if isinstance(node, ast.FunctionDef) and node.name == name)


class TaskActionAvailabilityTests(unittest.TestCase):
    def test_refresh_runs_action_sync_after_rebuilding_task_and_share_rows(self):
        refresh = method("refresh")
        calls = [
            node for node in ast.walk(refresh)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "_sync_action_availability"
        ]
        self.assertEqual(len(calls), 1)
        self.assertEqual(ast.unparse(calls[0].args[0]), "all_snapshots")
        self.assertEqual(ast.unparse(calls[0].args[1]), "share_events")
        source = ast.unparse(refresh)
        self.assertLess(source.index("share_events ="), source.index("_sync_action_availability"))

    def test_action_enablement_uses_authoritative_task_statuses(self):
        sync = ast.unparse(method("_sync_action_availability"))
        for state in ("requesting_approval", "awaiting_approval", "failed", "denied",
                      "cancelled", "interrupted", "completed", "running"):
            with self.subTest(state=state):
                self.assertIn(state, sync)
        for control in ("cancel_button", "retry_button", "recover_button",
                        "share_result_button", "delete_record_button",
                        "revoke_share_button", "cancel_queued_button"):
            with self.subTest(control=control):
                self.assertIn(f"self.{control}.setEnabled", sync)

    def test_sharing_requires_completed_result_and_exactly_one_recipient(self):
        sync = ast.unparse(method("_sync_action_availability"))
        self.assertIn("selected.result.strip()", sync)
        self.assertIn("recipient_count == 1", sync)
        self.assertIn("status == 'completed'", sync)

    def test_delete_and_revoke_never_advertise_actions_for_active_or_terminal_share(self):
        sync = ast.unparse(method("_sync_action_availability"))
        self.assertIn("status not in", sync)
        self.assertIn("'running'", sync)
        self.assertIn("share_status in", sync)
        self.assertIn("'requesting_approval'", sync)
        self.assertIn("'awaiting_approval'", sync)

    def test_queued_cancellation_count_comes_from_current_approval_state(self):
        sync = ast.unparse(method("_sync_action_availability"))
        self.assertIn("row.approval_state == 'queued'", sync)
        self.assertIn("self.cancel_queued_button.setEnabled(True)", sync)
        self.assertNotIn("self.cancel_queued_button.setEnabled(queued_count > 0)", sync)
        self.assertIn("live queue", sync)

    def test_every_action_gets_selection_specific_accessible_guidance(self):
        sync = ast.unparse(method("_sync_action_availability"))
        for control in ("cancel_button", "retry_button", "recover_button",
                        "share_result_button", "delete_record_button",
                        "revoke_share_button", "cancel_queued_button"):
            with self.subTest(control=control):
                self.assertIn(f"self.{control}.setAccessibleDescription", sync)
        self.assertIn("sender confirmation", sync)
        self.assertIn("explicit confirmation", sync)


if __name__ == "__main__":
    unittest.main()
