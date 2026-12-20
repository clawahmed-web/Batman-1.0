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
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QListWidget, QPushButton, QLabel, QMessageBox
    from gui.agent_tasks import AgentTaskPanel
except ImportError:
    QApplication = None
    AgentTaskPanel = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed in this test environment")
class AgentTaskPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])


    @staticmethod
    def _check_recipient(panel, profile_id, checked=True):
        for index in range(panel.recipient.count()):
            item = panel.recipient.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == profile_id:
                item.setCheckState(
                    Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
                )
                return
        raise AssertionError(f"Recipient {profile_id} was not listed")

    def test_close_stops_refresh_timer(self):
        class Runtime:
            def submit(self, *args, **kwargs):
                raise AssertionError("No task should be submitted")
        panel = AgentTaskPanel(Runtime(), "jarvis")
        self.assertTrue(panel._timer.isActive())
        panel.close()
        self.assertFalse(panel._timer.isActive())

    def test_panel_lists_other_assistants_and_task_controls(self):
        class Runtime:
            def submit(self, sender, recipient, payload, **kwargs):
                future = Future()
                future.set_result("accepted")
                return SimpleNamespace(task_id="ui-task-1", status="completed", future=future)
        panel = AgentTaskPanel(Runtime(), "jarvis")
        self.addCleanup(panel.close)
        self.assertEqual(panel.windowTitle(), "BATMAN · ASSISTANT TASKS")
        # The recipient list is registry-driven: exclude only the sender.
        self.assertEqual(panel.recipient.count(), len(initialize_profiles()) - 1)
        self.assertIsNotNone(panel.findChild(QListWidget, "agentTaskRecipients"))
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
        self._check_recipient(panel, "edith")
        panel.task_input.setPlainText("Summarize the notes")
        panel._submit()
        self.assertIn("REQUESTS CREATED 1/1", panel.status_label.text())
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
                    self._check_recipient(panel, "edith")
                    self._check_recipient(panel, "friday")
                    panel.task_input.setPlainText("Prepare a shared comparison, but answer independently.")
                    panel._submit()

                    self.assertEqual(
                        [(sender, recipient) for sender, recipient, _payload in runtime.calls],
                        [("jarvis", "edith"), ("jarvis", "friday")],
                    )
                    self.assertEqual(
                        [payload["task"] for _sender, _recipient, payload in runtime.calls],
                        ["Prepare a shared comparison, but answer independently."] * 2,
                    )
                    self.assertIn("REQUESTS CREATED 2/2", panel.status_label.text())
                    self.assertIn("BATCH ", panel.status_label.text())
                    batch_labels = [
                        panel.tasks.item(index).text().split(" · ", 1)[0]
                        for index in range(panel.tasks.count())
                    ]
                    self.assertEqual(batch_labels[0], batch_labels[1])
                    self.assertTrue(batch_labels[0].startswith("BATCH "))
                    visible_batch_prefix = batch_labels[0].split(" ", 1)[1]
                    panel.history_search.setText(visible_batch_prefix)
                    self.assertEqual(panel.tasks.count(), 2)
                    panel.history_search.clear()
                    self.assertEqual(panel.tasks.count(), 2)
                    self.assertIn("EDITH · AWAITING_APPROVAL", panel.tasks.item(0).text())
                    self.assertIn("FRIDAY · AWAITING_APPROVAL", panel.tasks.item(1).text())
                finally:
                    panel.close()


    def test_multi_recipient_submit_keeps_successes_when_one_recipient_fails(self):
        class PartialRuntime:
            def __init__(self):
                self.calls = []
            def submit(self, sender, recipient, payload, **kwargs):
                if recipient == "friday":
                    raise RuntimeError("recipient unavailable")
                self.calls.append((sender, recipient, payload))
                future = Future()
                return SimpleNamespace(
                    task_id="partial-success", status="awaiting_approval", future=future
                )

        with tempfile.TemporaryDirectory(prefix="batman-p099-") as tmp:
            root = Path(tmp)
            with patch.object(paths, "_SOURCE_ROOT", root / "Batman"), \
                 patch.object(paths, "is_compiled", return_value=False), \
                 patch.dict(os.environ, {"LOCALAPPDATA": str(root)}):
                initialize_profiles()
                panel = AgentTaskPanel(PartialRuntime(), "jarvis")
                try:
                    self._check_recipient(panel, "edith")
                    self._check_recipient(panel, "friday")
                    panel.task_input.setPlainText("Run independent analysis.")
                    panel._submit()
                    self.assertEqual(len(panel._board._tickets), 1)
                    self.assertIn("REQUESTS CREATED 1/2", panel.status_label.text())
                    self.assertIn("FRIDAY (recipient unavailable)", panel.status_label.text())
                finally:
                    panel.close()

    def test_submit_requires_at_least_one_checked_recipient(self):
        class Runtime:
            def submit(self, *args, **kwargs):
                raise AssertionError("No task should be submitted")
        panel = AgentTaskPanel(Runtime(), "jarvis")
        try:
            panel.task_input.setPlainText("Do not send without a recipient.")
            panel._submit()
            self.assertIn("SELECT AT LEAST ONE RECIPIENT", panel.status_label.text())
        finally:
            panel.close()



    def test_unavailable_recipient_is_reported_as_failure_not_created_request(self):
        class Runtime:
            def submit(self, sender, recipient, payload, **kwargs):
                future = Future()
                if recipient == "friday":
                    future.set_exception(
                        PermissionError("Task transfer blocked: recipient_unavailable")
                    )
                    return SimpleNamespace(
                        task_id="unavailable", status="denied", future=future
                    )
                return SimpleNamespace(
                    task_id="available", status="awaiting_approval", future=future
                )

        with tempfile.TemporaryDirectory(prefix="batman-p099-unavailable-") as tmp:
            root = Path(tmp)
            with patch.object(paths, "_SOURCE_ROOT", root / "Batman"), \
                 patch.object(paths, "is_compiled", return_value=False), \
                 patch.dict(os.environ, {"LOCALAPPDATA": str(root)}):
                initialize_profiles()
                panel = AgentTaskPanel(Runtime(), "jarvis")
                try:
                    self._check_recipient(panel, "edith")
                    self._check_recipient(panel, "friday")
                    panel.task_input.setPlainText("Compare two separate views.")
                    panel._submit()
                    self.assertIn("REQUESTS CREATED 1/2", panel.status_label.text())
                    self.assertIn("FRIDAY (assistant unavailable)", panel.status_label.text())
                finally:
                    panel.close()


    def test_refresh_preserves_selected_share_for_revoke_action(self):
        class Runtime:
            def submit(self, sender, recipient, payload, **kwargs):
                return SimpleNamespace(task_id="ui-task-1", status="awaiting_approval", future=Future())
        with tempfile.TemporaryDirectory(prefix="batman-p102-ui-") as tmp:
            root = Path(tmp)
            with patch.object(paths, "_SOURCE_ROOT", root / "Batman"), \
                 patch.object(paths, "is_compiled", return_value=False), \
                 patch.dict(os.environ, {"LOCALAPPDATA": str(root)}):
                initialize_profiles()
                panel = AgentTaskPanel(Runtime(), "jarvis")
                try:
                    panel._history_store.record_result_share(
                        "ui-share-1", "source-task", "share-task", "jarvis", "friday", "awaiting_approval"
                    )
                    panel.refresh()
                    self.assertEqual(panel.share_audit.count(), 1)
                    panel.share_audit.setCurrentRow(0)
                    panel.refresh()
                    selected = panel.share_audit.currentItem()
                    self.assertIsNotNone(selected)
                    self.assertEqual(selected.data(Qt.ItemDataRole.UserRole), "ui-share-1")
                    self.assertEqual(selected.data(Qt.ItemDataRole.UserRole + 1), "awaiting_approval")
                finally:
                    panel.close()

    def test_panel_distinguishes_visible_and_queued_approval_requests(self):
        class QueueRuntime:
            def __init__(self):
                self.calls = []
                self.states = {}
            def submit(self, sender, recipient, payload, **kwargs):
                self.calls.append(recipient)
                task_id = f"approval-ui-{len(self.calls)}"
                self.states[task_id] = "active" if len(self.calls) == 1 else "queued"
                return SimpleNamespace(
                    task_id=task_id,
                    status="awaiting_approval",
                    future=Future(),
                )
            def approval_state(self, task_id):
                return self.states.get(task_id, "none")

        with tempfile.TemporaryDirectory(prefix="batman-p105-queue-ui-") as tmp:
            root = Path(tmp)
            with patch.object(paths, "_SOURCE_ROOT", root / "Batman"), \
                 patch.object(paths, "is_compiled", return_value=False), \
                 patch.dict(os.environ, {"LOCALAPPDATA": str(root)}):
                initialize_profiles()
                panel = AgentTaskPanel(QueueRuntime(), "jarvis")
                try:
                    self._check_recipient(panel, "edith")
                    self._check_recipient(panel, "friday")
                    panel.task_input.setPlainText("Run two independent approvals.")
                    panel._submit()

                    self.assertEqual(panel.tasks.count(), 2)
                    self.assertIn("APPROVAL SHOWN", panel.tasks.item(0).text())
                    self.assertIn("QUEUED FOR APPROVAL", panel.tasks.item(1).text())
                    labels = [label.text() for label in panel.findChildren(QLabel)]
                    self.assertTrue(any("FIFO order" in value for value in labels))
                finally:
                    panel.close()

    def test_cancel_queued_button_requires_confirmation_and_reports_count(self):
        class QueueRuntime:
            def __init__(self):
                self.cancel_calls = 0
            def submit(self, sender, recipient, payload, **kwargs):
                return SimpleNamespace(
                    task_id="unused-ui-task",
                    status="awaiting_approval",
                    future=Future(),
                )
            def cancel_queued(self):
                self.cancel_calls += 1
                return 2

        panel = AgentTaskPanel(QueueRuntime(), "jarvis")
        try:
            button = panel.findChild(QPushButton, "agentTaskCancelQueued")
            self.assertIsNotNone(button)
            with patch(
                "gui.agent_tasks.QMessageBox.question",
                return_value=QMessageBox.StandardButton.No,
            ):
                button.click()
            self.assertEqual(panel._board._runtime.cancel_calls, 0)

            with patch(
                "gui.agent_tasks.QMessageBox.question",
                return_value=QMessageBox.StandardButton.Yes,
            ):
                button.click()
            self.assertEqual(panel._board._runtime.cancel_calls, 1)
            self.assertEqual(panel.status_label.text(), "CANCELLED 2 QUEUED REQUESTS")
        finally:
            panel.close()

    def test_panel_exposes_batch_overview_and_explicit_share_audit_controls(self):
        class Runtime:
            def submit(self, sender, recipient, payload, **kwargs):
                future = Future()
                return SimpleNamespace(task_id="ui-task-1", status="awaiting_approval", future=future)
        panel = AgentTaskPanel(Runtime(), "jarvis")
        self.addCleanup(panel.close)
        self.assertIsNotNone(panel.findChild(QListWidget, "agentTaskBatchOverview"))
        self.assertIsNotNone(panel.findChild(QListWidget, "agentTaskShareAudit"))
        self.assertIsNotNone(panel.findChild(QPushButton, "agentTaskShareResult"))
        self.assertIsNotNone(panel.findChild(QPushButton, "agentTaskRevokeShare"))


if __name__ == "__main__":
    unittest.main()
