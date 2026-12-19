import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from concurrent.futures import Future
from types import SimpleNamespace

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


if __name__ == "__main__":
    unittest.main()
