"""P208.61 UI wiring for retained VRM archive review remains owner-scoped."""
from pathlib import Path
import unittest


class RetainedAvatarArchiveUiTests(unittest.TestCase):
    def test_asset_review_exposes_retained_archive_review_and_export(self):
        ui = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "profile_asset_review_dialog.py"
        ).read_text(encoding="utf-8")
        self.assertIn("REVIEW RETAINED AVATAR BACKUPS", ui)
        self.assertIn("list_retained_avatar_backups(", ui)
        self.assertIn("export_retained_avatar_backup(", ui)
        self.assertIn("restore_retained_avatar_backup(", ui)
        self.assertIn("Original assistant ownership cannot be changed", ui)
        self.assertIn("REMOVED ASSISTANT", ui)
        self.assertIn("RESTORE TO ORIGINAL ASSISTANT", ui)
        self.assertIn("QMessageBox.StandardButton.No", ui)
        self.assertIn("The source backup will remain unchanged", ui)

    def test_removed_assistant_offers_export_but_not_restore(self):
        ui = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "profile_asset_review_dialog.py"
        ).read_text(encoding="utf-8")
        self.assertIn('actions = ["EXPORT BACKUP PACKAGE"]', ui)
        self.assertIn('if backup["profile_active"]:', ui)
        self.assertNotIn("DELETE RETAINED AVATAR BACKUP", ui)
        self.assertNotIn("shutil.rmtree", ui)
        self.assertNotIn(".unlink(", ui)


if __name__ == "__main__":
    unittest.main()
