"""P208.8 functional tests for stable, collision-resistant export names."""
import unittest
from pathlib import Path

from core.storage_export import build_export_filename


class StorageExportCollisionSafetyTests(unittest.TestCase):
    def test_manage_storage_uses_the_core_filename_helper(self):
        root = Path(__file__).resolve().parents[1]
        dialog = (root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("from core.storage_export import build_export_filename", dialog)
        self.assertIn("filename = build_export_filename(", dialog)
        self.assertIn("result.sha256", dialog)
        self.assertIn('operation="copy"', dialog)
        move = dialog.index("def _move_selected_files")
        export = dialog.index("def _export_selected_files")
        self.assertIn('operation="copy"', dialog[export:move])
        self.assertIn('operation="move"', dialog[move:])

    def test_archive_names_include_profile_and_session_identity(self):
        first = build_export_filename("archive", "jarvis", Path("same-title.json"), "session-one")
        second = build_export_filename("archive", "jarvis", Path("same-title.json"), "session-two")
        self.assertNotEqual(first, second)
        self.assertIn("archive-jarvis-session-one", first)
        self.assertTrue(first.endswith(".json"))

    def test_same_profile_and_filename_different_item_kinds_do_not_collide(self):
        backup = build_export_filename("backup", "jarvis", "snapshot.json")
        legacy = build_export_filename("legacy_backup", "jarvis", "snapshot.json")
        self.assertNotEqual(backup, legacy)

    def test_same_filename_different_assistants_do_not_collide(self):
        jarvis = build_export_filename("backup", "jarvis", "snapshot.json")
        edith = build_export_filename("backup", "edith", "snapshot.json")
        self.assertNotEqual(jarvis, edith)

    def test_filename_is_bounded_and_extension_is_preserved(self):
        result = build_export_filename("archive", "assistant", "x" * 300 + ".json", "s" * 64)
        self.assertLessEqual(len(result), 240)
        self.assertTrue(result.endswith(".json"))

    def test_archive_requires_a_session_identity(self):
        with self.assertRaisesRegex(ValueError, "session identity"):
            build_export_filename("archive", "jarvis", "chat.json")

    def test_invalid_or_empty_identity_is_rejected(self):
        for kind, profile in (("", "jarvis"), ("backup", ""), ("***", "jarvis")):
            with self.subTest(kind=kind, profile=profile):
                with self.assertRaises(ValueError):
                    build_export_filename(kind, profile, "snapshot.json")

    def test_filename_identity_components_are_sanitized(self):
        result = build_export_filename("archive", "Jarvis/../", "chat.json", "id/../../x")
        self.assertNotIn("/", result)
        self.assertNotIn("..", result)
        self.assertTrue(result.endswith(".json"))

    def test_maximum_valid_identity_remains_distinguishable(self):
        result = build_export_filename("archive", "p" * 32, "x.json", "s" * 64)
        self.assertIn("p" * 32, result)
        self.assertIn("s" * 64, result)
        self.assertLessEqual(len(result), 240)


if __name__ == "__main__":
    unittest.main()
