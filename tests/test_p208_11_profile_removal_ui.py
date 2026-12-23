"""P208.11 desktop custom-profile removal integration guard tests."""
import unittest
from pathlib import Path


class ProfileRemovalUiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.window = (cls.root / "app/gui/window.py").read_text(encoding="utf-8")
        cls.overlays = (cls.root / "app/gui/overlays.py").read_text(encoding="utf-8")

    def test_profile_selector_has_accessible_remove_control(self):
        self.assertIn('QPushButton("−", w)', self.window)
        self.assertIn('setObjectName("removeAssistantProfileButton")', self.window)
        self.assertIn("self._remove_profile_btn.clicked.connect(self._remove_assistant_profile)", self.window)

    def test_builtins_and_active_runtime_profiles_are_protected(self):
        self.assertIn('profile_id not in builtins', self.window)
        self.assertIn('profile_id not in active_ids', self.window)
        self.assertIn('profile_id in {get_active_profile().id, runtime_profile().id}', self.window)

    def test_open_conversation_windows_and_active_task_tickets_block_removal(self):
        self.assertIn('self._assistant_conversation_windows.values()', self.window)
        self.assertIn('if session is not None and session.profile_id == candidate_id:', self.window)
        self.assertIn('not row[1].future.done()', self.window)
        self.assertIn('if recipient == candidate_id and not ticket.future.done():', self.window)

    def test_recovery_backups_are_copied_outside_managed_roots(self):
        self.assertIn('StorageItemTransferService(roots)', self.window)
        self.assertIn('operation="copy"', self.window)
        self.assertIn('Recovery backups must be copied outside the managed conversation and backup folders.', self.window)

    def test_review_inventory_displays_archive_storage_size(self):
        self.assertIn("archived_conversation_bytes", self.window)
        self.assertIn("recovery_backup_bytes", self.window)
        self.assertIn("avatar_data_bytes", self.window)

    def test_task_metadata_is_exported_and_original_database_retained(self):
        self.assertIn('task_store.export_profile_metadata(candidate_id)', self.window)
        self.assertIn('The original task database records were retained.', self.window)
        self.assertIn('active_result_share_count', self.window)

    def test_successful_removal_unregisters_dispatch_and_refreshes_registry(self):
        self.assertIn('self._agent_task_runtime.hub.unregister(profile_id)', self.window)
        self.assertIn('self._agent_dispatcher.forget_profile_context(profile_id)', self.window)
        self.assertIn('self._assistant_session_registry.refresh_profile_catalog(remaining_profiles.keys())', self.window)

    def test_removing_another_profile_does_not_change_saved_active_assistant(self):
        self.assertIn("QSignalBlocker(self._profile_selector)", self.window)
        self.assertIn("active_id = get_active_profile().id", self.window)
        self.assertIn("self._profile_selector.setCurrentIndex(active_index)", self.window)

    def test_profile_removal_keeps_active_selector_selection_stable(self):
        self.assertIn("QSignalBlocker(self._profile_selector)", self.window)
        self.assertIn("active_id = get_active_profile().id", self.window)
        self.assertIn("self._profile_selector.setCurrentIndex(active_index)", self.window)

    def test_archive_bytes_are_part_of_the_pre_delete_inventory(self):
        self.assertIn("archived_conversation_bytes", self.window)
        self.assertIn("archived_conversation_bytes", (self.root / "app/core/profile_lifecycle.py").read_text(encoding="utf-8"))

    def test_interrupted_removal_reports_committed_state_and_journal_review(self):
        self.assertIn("inspect_profile_removal", self.window)
        self.assertIn("profile_still_exists = profile_id in initialize_profiles()", self.window)
        self.assertIn("lifecycle._journal_path(profile_id)", self.window)
        self.assertIn("Removal committed — recovery review required", self.window)
        self.assertIn("No automatic cleanup was attempted.", self.window)

    def test_committed_removal_without_journal_is_not_reported_as_failure(self):
        self.assertIn('elif outcome == "removal_committed":', self.window)
        self.assertIn("Assistant removal committed", self.window)
        self.assertIn("The assistant remains registered; removal did not commit.", self.window)

    def test_cleanup_pending_message_preserves_operator_review_boundary(self):
        self.assertIn("Quarantined profile data remains", self.window)
        self.assertIn("BATMAN has not attempted automatic cleanup.", self.window)

    def test_create_profile_copy_explains_reviewed_removal(self):
        self.assertIn('can be removed later from the assistant selector', self.overlays)


if __name__ == "__main__":
    unittest.main()
