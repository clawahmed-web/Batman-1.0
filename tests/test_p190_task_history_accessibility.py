"""P190: dynamic task history, batch and share rows expose safe accessible metadata."""
import ast
from pathlib import Path
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "agent_tasks.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "AgentTaskPanel")


def method(name):
    return next(node for node in PANEL.body if isinstance(node, ast.FunctionDef) and node.name == name)


class TaskHistoryAccessibilityTests(unittest.TestCase):
    def test_accessibility_helper_sets_both_qt_item_roles(self):
        helper = method("_set_item_accessibility")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class ItemDataRole:
            AccessibleTextRole = 11
            AccessibleDescriptionRole = 12

        class FakeItem:
            def __init__(self):
                self.data = {}

            def setData(self, role, value):
                self.data[role] = value

        namespace = {"Qt": SimpleNamespace(ItemDataRole=ItemDataRole)}
        exec(compile(module, "agent_tasks.py", "exec"), namespace)
        item = FakeItem()
        namespace["_set_item_accessibility"](
            item, "EDITH task 12345678 — RUNNING",
            "Assistant: edith. Status: running. Task and result contents are omitted.",
        )
        self.assertEqual(item.data[11], "EDITH task 12345678 — RUNNING")
        self.assertIn("contents are omitted", item.data[12])

    def test_refresh_adds_accessibility_metadata_to_all_dynamic_row_types(self):
        refresh = ast.unparse(method("refresh"))
        self.assertEqual(refresh.count("_set_item_accessibility("), 3)
        self.assertIn("group_item", refresh)
        self.assertIn("row", refresh)
        self.assertIn("audit_item", refresh)
        self.assertIn("summary", refresh)
        self.assertIn("approval", refresh)
        self.assertIn("event['recipient_profile']", refresh)

    def test_task_accessibility_metadata_does_not_copy_private_task_or_result_text(self):
        refresh = ast.unparse(method("refresh"))
        calls = [
            node for node in ast.walk(method("refresh"))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "_set_item_accessibility"
        ]
        self.assertEqual(len(calls), 3)
        for call in calls:
            description = ast.unparse(call.args[2])
            self.assertNotIn("item.result", description)
            self.assertNotIn("item.task", description)
            self.assertNotIn("event['result']", description)
        self.assertIn("Task and result contents are intentionally omitted", refresh)
        self.assertIn("if item.result", refresh)

    def test_interrupted_task_explains_safe_resubmission_without_claiming_original_text_is_saved(self):
        refresh = ast.unparse(method("refresh"))
        self.assertIn("item.status == 'interrupted'", refresh)
        self.assertIn("Original task text was not retained", refresh)
        self.assertIn("replacement text to resubmit", refresh)

    def test_share_audit_accessibility_remains_metadata_only(self):
        refresh = ast.unparse(method("refresh"))
        self.assertIn("audit entry contains metadata only", refresh)
        self.assertIn("event['source_task_id']", refresh)
        self.assertIn("event['share_id']", refresh)


if __name__ == "__main__":
    unittest.main()
