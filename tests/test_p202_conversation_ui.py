"""P202: static integration guards for the independent Qt conversation UI."""
import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ConversationUiIntegrationTests(unittest.TestCase):
    def test_dialog_module_parses_and_declares_hub_and_window(self):
        text = source("app/gui/assistant_conversations.py")
        tree = ast.parse(text)
        classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
        self.assertIn("AssistantConversationWindow", classes)
        self.assertIn("AssistantConversationHub", classes)

    def test_each_window_is_bound_to_one_profile_and_session(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn("args=(self._session.session_id, self._session.profile_id, text)", text)
        self.assertIn("self._registry.get(", text)
        self.assertIn("profile_id=self._session.profile_id", text)

    def test_provider_work_runs_off_the_qt_thread_and_returns_via_signals(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn("threading.Thread(target=self._run_request", text)
        self.assertIn("self._reply_ready.emit(session)", text)
        self.assertIn("self._reply_failed.emit(type(exc).__name__)", text)
        self.assertIn("self._reply_ready.connect(self._on_reply)", text)

    def test_hub_scopes_listing_and_deletion_to_selected_profile(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn("list_sessions(profile_id=profile_id)", text)
        normalized = " ".join(text.split())
        self.assertIn("delete( session.session_id, profile_id=session.profile_id )", normalized)
        self.assertIn("QMessageBox.StandardButton.Yes", text)

    def test_conversation_hub_warns_when_a_profile_is_recovered_from_backup(self):
        text = source("app/gui/window.py")
        normalized = " ".join(text.split())
        self.assertIn('QMessageBox.warning( self, "Conversation backup restored",', normalized)
        self.assertIn("Recent changes after that backup may be missing.", text)
        self.assertIn("session_store.recovered_profiles", text)

    def test_conversation_hub_discloses_local_automatic_storage(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn("Conversations are saved automatically on this device.", text)
        self.assertIn("They are not synced to the cloud.", text)
        self.assertIn('setAccessibleName("Saved conversations")', text)

    def test_conversation_hub_uses_profile_isolated_disk_store_and_restores_sessions(self):
        text = source("app/gui/window.py")
        self.assertIn("storage_settings.conversation_root", text)
        self.assertIn("quota_manager=self._assistant_storage_quota_manager", text)
        self.assertIn("backup_directory=storage_settings.backup_root", text)
        self.assertIn("backup_quota_manager=self._assistant_backup_quota_manager", text)
        self.assertIn("restore_profiles=tuple(profiles)", text)
        self.assertIn("session_store.recovered_profiles", text)

    def test_main_window_exposes_accessible_conversation_entry_point(self):
        text = source("app/gui/window.py")
        self.assertIn('setObjectName("assistantConversationsButton")', text)
        self.assertIn('setAccessibleName("Open independent assistant conversations")', text)
        self.assertIn("self._sessions_button.clicked.connect(self._open_assistant_conversations)", text)
        self.assertIn("AssistantConversationService.from_config(", text)

    def test_delete_purges_open_transcripts_and_ignores_queued_replies(self):
        dialog = source("app/gui/assistant_conversations.py")
        window = source("app/gui/window.py")
        self.assertIn("def purge(self)", dialog)
        self.assertIn("if self._deleted:", dialog)
        self.assertIn("on_delete=self._forget_assistant_conversation", window)
        self.assertIn("window.purge()", window)

    def test_active_turn_blocks_delete_before_registry_mutation(self):
        dialog = source("app/gui/assistant_conversations.py")
        window = source("app/gui/window.py")
        self.assertIn("can_delete=self._can_delete_assistant_conversation", window)
        self.assertIn("if window is not None and window._busy:", window)
        self.assertIn("Wait for the current assistant response before deleting this conversation.", window)
        self.assertLess(dialog.index("if not self._can_delete(session):"), dialog.index("self._registry.delete("))

    def test_worker_callbacks_are_guarded_during_main_window_shutdown(self):
        dialog = source("app/gui/assistant_conversations.py")
        window = source("app/gui/window.py")
        self.assertIn("def prepare_close(self)", dialog)
        self.assertIn("if not self._closing:", dialog)
        self.assertIn("conversation_window.prepare_close()", window)

    def test_first_user_turn_names_the_conversation_and_refreshes_window_title(self):
        registry = source("app/core/assistant_sessions.py")
        window = source("app/gui/assistant_conversations.py")
        self.assertIn('if row["title"] == "New conversation"', registry)
        self.assertIn('self.setWindowTitle(f"{self._profile_name} — {session.title}")', window)

    def test_closed_or_deleted_sessions_cannot_keep_accepting_messages(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn("This conversation was deleted.", text)
        self.assertIn("This session has ended and is read only.", text)
        self.assertIn("self._set_input_enabled(False)", text)


if __name__ == "__main__":
    unittest.main()
