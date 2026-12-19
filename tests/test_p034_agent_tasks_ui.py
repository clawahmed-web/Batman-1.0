import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import tempfile
import unittest
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import paths
from core.assistant_profiles import initialize_profiles

try:
    from PyQt6.QtWidgets import QApplication, QListWidget
    from gui.agent_tasks import AgentTaskPanel
except ImportError:
    QApplication = None
    AgentTaskPanel = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed in this test environment")
class AgentTaskPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_panel_lists_other_assistants_and_task_controls(self):
        class Runtime:
            def submit(self, sender, recipient, payload, **kwargs):
                future = Future()
                future.set_result("accepted")
                return SimpleNamespace(task_id="ui-task-1", status="completed", future=future)
        panel = AgentTaskPanel(Runtime(), "jarvis")
        self.addCleanup(panel.close)
        self.assertEqual(panel.windowTitle(), "BATMAN · ASSISTANT TASKS")
        self.assertEqual(panel.recipient.count(), 5)
        self.assertIsNotNone(panel.findChild(QListWidget, "agentTaskResults"))
        self.assertEqual(panel.cancel_button.text(), "CANCEL PENDING")
        self.assertEqual(panel.retry_button.text(), "RETRY FAILED")
        self.assertEqual(panel.recover_button.text(), "RESUBMIT INTERRUPTED")
        self.assertEqual(panel.export_history_button.text(), "EXPORT HISTORY")
        status_values = {
            panel.history_status.itemData(index)
            for index in range(panel.history_status.count())
        }
        self.assertTrue({"requesting_approval", "awaiting_approval", "running"} <= status_values)
        self.assertTrue({"completed", "failed", "denied", "cancelled", "interrupted", "resubmitted"} <= status_values)
        panel.task_input.setPlainText("Summarize the notes")
        panel._submit()
        self.assertEqual(panel.status_label.text().split(" · ")[0], "SUBMITTED")
        self.assertEqual(panel.tasks.count(), 1)


    def test_panel_can_queue_tasks_for_two_recipients_while_both_wait_for_approval(self):
        class MultiRuntime:
            def __init__(self):
                self.calls = []
            def submit(self, sender, recipient, payload, **kwargs):
                self.calls.append((sender, recipient, payload))
                future = Future()
                return SimpleNamespace(
                    task_id=f"ui-task-{len(self.calls)}",
                    status="awaiting_approval",
                    future=future,
                )

        with tempfile.TemporaryDirectory(prefix="batman-p070-") as tmp:
            root = Path(tmp)
            with patch.object(paths, "_SOURCE_ROOT", root / "Batman"), \
                 patch.object(paths, "is_compiled", return_value=False), \
                 patch.dict(os.environ, {"LOCALAPPDATA": str(root)}):
                initialize_profiles()
                runtime = MultiRuntime()
                panel = AgentTaskPanel(runtime, "jarvis")
                try:
                    edith_index = panel.recipient.findData("edith")
                    friday_index = panel.recipient.findData("friday")
                    self.assertGreaterEqual(edith_index, 0)
                    self.assertGreaterEqual(friday_index, 0)

                    panel.recipient.setCurrentIndex(edith_index)
                    panel.task_input.setPlainText("Summarize EDITH's notes")
                    panel._submit()

                    panel.recipient.setCurrentIndex(friday_index)
                    panel.task_input.setPlainText("Review FRIDAY's checklist")
                    panel._submit()

                    self.assertEqual(
                        [(sender, recipient) for sender, recipient, _payload in runtime.calls],
                        [("jarvis", "edith"), ("jarvis", "friday")],
                    )
                    self.assertEqual(panel.tasks.count(), 2)
                    self.assertIn("EDITH · AWAITING_APPROVAL", panel.tasks.item(0).text())
                    self.assertIn("FRIDAY · AWAITING_APPROVAL", panel.tasks.item(1).text())
                finally:
                    panel.close()


if __name__ == "__main__":
    unittest.main()
