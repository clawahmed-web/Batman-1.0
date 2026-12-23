"""P208.56 UI wiring keeps VRM actions explicit and separately confirmed."""
from pathlib import Path
import unittest


class AvatarModelRestoreUiTests(unittest.TestCase):
    def test_asset_review_exposes_import_and_backup_restore_actions(self):
        ui = (Path(__file__).resolve().parents[1] / "app" / "gui" /
              "profile_asset_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("IMPORT VRM MODEL FOR ASSISTANT", ui)
        self.assertIn("RESTORE AVATAR MODEL BACKUP", ui)
        self.assertIn("import_vrm_model(", ui)
        self.assertIn("list_avatar_model_backups(", ui)
        self.assertIn("restore_avatar_model_backup(", ui)
        self.assertIn("Confirm avatar model replacement", ui)
        self.assertIn("Confirm avatar backup restore", ui)
        self.assertIn("QMessageBox.StandardButton.No", ui)
        self.assertIn("retained as a restorable backup", ui)
        self.assertNotIn(".unlink(", ui)
        self.assertNotIn("shutil.rmtree", ui)


if __name__ == "__main__":
    unittest.main()
