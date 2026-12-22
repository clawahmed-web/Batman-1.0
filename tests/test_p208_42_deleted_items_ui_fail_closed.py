"""P208.42: an unsafe Deleted Items inventory is visible and non-actionable."""
import unittest
from pathlib import Path


class DeletedItemsFailClosedUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "task_storage_review_dialog.py"
        ).read_text(encoding="utf-8")

    def test_deleted_inventory_errors_are_caught_and_not_shown_as_empty(self):
        method = self.source.split("    def refresh_deleted(self)", 1)[1].split(
            "    def _selected_deleted_task_id", 1
        )[0]
        self.assertIn("try:", method)
        self.assertIn("except Exception as exc:", method)
        self.assertIn("UNAVAILABLE — REVIEW REQUIRED", method)
        self.assertIn("Preserve the quarantine folder", method)

    def test_restore_is_disabled_when_inventory_cannot_be_verified(self):
        method = self.source.split("    def _sync_actions(self)", 1)[1].split(
            "    def delete_selected", 1
        )[0]
        self.assertIn("self._deleted_available and bool(self._selected_deleted_task_id())", method)

    def test_unavailable_inventory_has_spoken_status(self):
        self.assertIn('setAccessibleName("Deleted Items inventory status")', self.source)
        self.assertIn("No restore or purge action is available.", self.source)

    def test_successful_empty_inventory_is_distinguished_from_unavailable(self):
        self.assertIn(
            'f"{len(entries)} quarantined task bundle(s) available for review and restore."',
            self.source,
        )
        self.assertIn('self._deleted_available = True', self.source)


if __name__ == "__main__":
    unittest.main()
