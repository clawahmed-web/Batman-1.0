"""P208.53: item-level assistant asset review remains read-only and fail-closed."""
import tempfile
import unittest
from pathlib import Path

from core.profile_asset_review import scan_profile_asset_inventory


class ProfileAssetReviewTests(unittest.TestCase):
    def test_lists_profile_persona_and_avatar_files_with_measured_sizes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "avatars" / "models").mkdir(parents=True)
            files = {
                root / "batman_profiles.json": b"profile",
                root / "batman_persona_library.json": b"persona",
                root / "avatars" / "appearance.json": b"appearance",
                root / "avatars" / "models" / "jarvis.vrm": b"vrm-model",
            }
            for path, payload in files.items():
                path.write_bytes(payload)

            before = {path: path.read_bytes() for path in files}
            inventory = scan_profile_asset_inventory(config_root=root)

            self.assertEqual(inventory.status, "measured")
            self.assertEqual(inventory.measured_bytes, sum(map(len, files.values())))
            self.assertEqual(
                {entry.relative_path for entry in inventory.entries},
                {path.relative_to(root).as_posix() for path in files},
            )
            self.assertEqual({path: path.read_bytes() for path in files}, before)

    def test_missing_configuration_root_is_not_created(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "not-created"
            inventory = scan_profile_asset_inventory(config_root=root)
            self.assertEqual(inventory.status, "not_created")
            self.assertEqual(inventory.measured_bytes, 0)
            self.assertFalse(root.exists())

    def test_symlink_is_reported_but_never_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "config"
            outside = Path(temp) / "outside.json"
            root.mkdir()
            outside.write_bytes(b"outside-secret")
            (root / "linked.json").symlink_to(outside)

            inventory = scan_profile_asset_inventory(config_root=root)
            link = next(item for item in inventory.entries if item.relative_path == "linked.json")
            self.assertTrue(link.symbolic_link)
            self.assertEqual(outside.read_bytes(), b"outside-secret")

    def test_symlinked_configuration_root_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            outside = Path(temp) / "outside"
            outside.mkdir()
            (outside / "private.json").write_bytes(b"private")
            root = Path(temp) / "config-link"
            root.symlink_to(outside, target_is_directory=True)

            inventory = scan_profile_asset_inventory(config_root=root)
            self.assertEqual(inventory.status, "unavailable")
            self.assertIsNone(inventory.measured_bytes)
            self.assertEqual(inventory.entries, ())
            self.assertEqual((outside / "private.json").read_bytes(), b"private")

    def test_dialog_is_inventory_only_and_connected_to_manage_storage(self):
        project = Path(__file__).resolve().parents[1]
        dialog = (project / "app" / "gui" / "profile_asset_review_dialog.py").read_text(encoding="utf-8")
        storage = (project / "app" / "gui" / "storage_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("scan_profile_asset_inventory", dialog)
        self.assertIn("REVIEW ONLY", dialog)
        self.assertIn("export_saved_persona", dialog)
        self.assertIn("export_avatar_model", dialog)
        self.assertIn("QFileDialog.getOpenFileName", dialog)
        self.assertIn("BATMAN Persona JSON (*.json)", dialog)
        self.assertIn("import_saved_persona_export(filename)", dialog)
        self.assertIn("Confirm Persona restore", dialog)
        self.assertIn("QMessageBox.StandardButton.No", dialog)
        self.assertNotIn(".unlink(", dialog)
        self.assertNotIn("shutil.rmtree", dialog)
        self.assertIn("REVIEW ASSISTANT ASSETS", storage)
        self.assertIn("ProfileAssetReviewDialog", storage)


if __name__ == "__main__":
    unittest.main()
