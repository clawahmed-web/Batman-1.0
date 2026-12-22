"""P170: reject blank delegation text before creating any recipient request."""
from pathlib import Path
import ast
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "agent_tasks.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "AgentTaskPanel")
METHOD = next(node for node in PANEL.body if isinstance(node, ast.FunctionDef) and node.name == "_submit")
MODULE = ast.Module(body=[METHOD], type_ignores=[])
ast.fix_missing_locations(MODULE)
NAMESPACE = {}
exec(compile(MODULE, "agent_tasks.py", "exec"), NAMESPACE)
submit = NAMESPACE["_submit"]


class FakeInput:
    def __init__(self, value):
        self.value = value
        self.focused = False
        self.cleared = False

    def toPlainText(self):
        return self.value

    def setFocus(self):
        self.focused = True

    def clear(self):
        self.cleared = True


class FakeLabel:
    def __init__(self):
        self.value = ""

    def setText(self, value):
        self.value = value


class DelegationInputTests(unittest.TestCase):
    def make_panel(self, text):
        calls = []
        panel = SimpleNamespace(
            task_input=FakeInput(text),
            status_label=FakeLabel(),
            _selected_recipients=lambda: calls.append("recipients-read") or ("edith",),
            _board=SimpleNamespace(submit=lambda *a, **k: calls.append("submitted")),
            refresh=lambda: None,
        )
        return panel, calls

    def test_empty_text_is_rejected_before_recipient_lookup_or_submission(self):
        for value in ("", "   ", "\n\t  "):
            with self.subTest(value=repr(value)):
                panel, calls = self.make_panel(value)
                submit(panel)
                self.assertEqual(panel.status_label.value, "NOT SENT · ENTER TASK TEXT")
                self.assertTrue(panel.task_input.focused)
                self.assertFalse(panel.task_input.cleared)
                self.assertEqual(calls, [])

    def test_every_interactive_panel_control_gets_accessibility_metadata(self):
        node = next(
            item for item in PANEL.body
            if isinstance(item, ast.FunctionDef)
            and item.name == "_apply_accessibility_metadata"
        )
        module = ast.Module(body=[node], type_ignores=[])
        ast.fix_missing_locations(module)
        namespace = {}
        exec(compile(module, "agent_tasks.py", "exec"), namespace)

        class AccessibleStub:
            def setAccessibleName(self, value):
                self.name = value

            def setAccessibleDescription(self, value):
                self.description = value

        names = (
            "recipient", "task_input", "submit_button", "status_label",
            "cancel_button", "cancel_queued_button", "retry_button",
            "recover_button", "retention_days", "prune_button",
            "clear_history_button", "history_search", "history_status",
            "export_history_button", "share_result_button", "delete_record_button",
            "batch_overview", "tasks", "share_audit", "revoke_share_button",
        )
        panel = SimpleNamespace(**{name: AccessibleStub() for name in names})
        namespace["_apply_accessibility_metadata"](panel)
        for name in names:
            control = getattr(panel, name)
            self.assertTrue(control.name, name)
            self.assertTrue(control.description, name)
        self.assertEqual(panel.task_input.name, "Task instructions")
        self.assertEqual(panel.status_label.name, "Task submission status")


if __name__ == "__main__":
    unittest.main()
