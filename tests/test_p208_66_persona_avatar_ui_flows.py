"""P208.66 offscreen interaction coverage for Persona and VRM asset actions."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QMessageBox

from gui import profile_asset_review_dialog as ui


class FakeAvatarStore:
    def __init__(self, profile_path):
        self._profile_path = profile_path

    def profile_dir(self, profile_id):
        return self._profile_path

    def has_model(self, profile_id):
        return True


class PersonaAvatarUiFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dialog = ui.ProfileAssetReviewDialog(config_root=self.root / "config")
        self.addCleanup(self.dialog.close)
        self.addCleanup(self.dialog.deleteLater)
        self.profile = SimpleNamespace(id="jarvis", display_name="Jarvis")
        self.profiles = {"jarvis": self.profile}
        self.persona = SimpleNamespace(id="analyst", name="Research Analyst")

    def test_persona_export_cancel_at_selection_does_not_export(self):
        with patch.object(ui, "list_saved_personas", return_value=[self.persona]), \
             patch.object(ui.QInputDialog, "getItem", return_value=("", False)), \
             patch.object(ui, "export_saved_persona") as export:
            self.dialog._export_persona_record()
        export.assert_not_called()

    def test_persona_export_cancel_at_destination_does_not_export(self):
        with patch.object(ui, "list_saved_personas", return_value=[self.persona]), \
             patch.object(ui.QInputDialog, "getItem", return_value=("Research Analyst (analyst)", True)), \
             patch.object(ui.QFileDialog, "getSaveFileName", return_value=("", "")), \
             patch.object(ui, "export_saved_persona") as export:
            self.dialog._export_persona_record()
        export.assert_not_called()

    def test_persona_import_requires_explicit_yes_and_defaults_to_no(self):
        source = self.root / "persona.json"
        source.write_text("{}", encoding="utf-8")
        with patch.object(ui.QFileDialog, "getOpenFileName", return_value=(str(source), "")), \
             patch.object(ui.QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as confirm, \
             patch.object(ui, "import_saved_persona_export") as importer:
            self.dialog._import_persona_record()
        self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
        importer.assert_not_called()

    def test_avatar_export_cancel_at_destination_does_not_export(self):
        store = FakeAvatarStore(self.root / "jarvis")
        with patch.object(ui, "initialize_profiles", return_value=self.profiles), \
             patch.object(ui, "AvatarModelStore", return_value=store), \
             patch.object(ui.QInputDialog, "getItem", return_value=("Jarvis (jarvis)", True)), \
             patch.object(ui.QFileDialog, "getSaveFileName", return_value=("", "")), \
             patch.object(ui, "export_avatar_model") as export:
            self.dialog._export_avatar_model()
        export.assert_not_called()

    def test_new_avatar_import_requires_explicit_yes_and_defaults_to_no(self):
        source = self.root / "candidate.vrm"
        source.write_bytes(b"synthetic input; importer is mocked")
        store = FakeAvatarStore(self.root / "not-created")
        with patch.object(self.dialog, "_avatar_store_and_profiles", return_value=(self.profiles, store)), \
             patch.object(self.dialog, "_choose_avatar_profile", return_value=self.profile), \
             patch.object(ui.QFileDialog, "getOpenFileName", return_value=(str(source), "")), \
             patch.object(ui.QMessageBox, "question", return_value=QMessageBox.StandardButton.No) as confirm, \
             patch.object(ui, "import_vrm_model") as importer:
            self.dialog._import_avatar_model()
        self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
        importer.assert_not_called()
        self.assertTrue(source.is_file())

    def test_avatar_replacement_requires_explicit_yes_and_defaults_to_no(self):
        source = self.root / "replacement.vrm"
        source.write_bytes(b"synthetic input; importer is mocked")
        existing = self.root / "existing-profile"
        existing.mkdir()
        store = FakeAvatarStore(existing)
        with patch.object(self.dialog, "_avatar_store_and_profiles", return_value=(self.profiles, store)), \
             patch.object(self.dialog, "_choose_avatar_profile", return_value=self.profile), \
             patch.object(ui.QFileDialog, "getOpenFileName", return_value=(str(source), "")), \
             patch.object(ui.QMessageBox, "warning", return_value=QMessageBox.StandardButton.No) as confirm, \
             patch.object(ui, "import_vrm_model") as importer:
            self.dialog._import_avatar_model()
        self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
        importer.assert_not_called()
        self.assertTrue(existing.is_dir())
        self.assertTrue(source.is_file())

    def test_avatar_backup_restore_requires_explicit_yes_and_defaults_to_no(self):
        store = FakeAvatarStore(self.root / "existing-profile")
        backup = {
            "backup_id": "backup-001",
            "size_bytes": 256,
            "sha256": "b" * 64,
        }
        with patch.object(self.dialog, "_avatar_store_and_profiles", return_value=(self.profiles, store)), \
             patch.object(self.dialog, "_choose_avatar_profile", return_value=self.profile), \
             patch.object(ui, "list_avatar_model_backups", return_value=[backup]), \
             patch.object(ui.QInputDialog, "getItem", return_value=("backup-001 · 256 bytes · bbbbbbbbbbbb", True)), \
             patch.object(ui.QMessageBox, "warning", return_value=QMessageBox.StandardButton.No) as confirm, \
             patch.object(ui, "restore_avatar_model_backup") as restore:
            self.dialog._restore_avatar_backup()
        self.assertEqual(confirm.call_args.args[-1], QMessageBox.StandardButton.No)
        restore.assert_not_called()


if __name__ == "__main__":
    unittest.main()
