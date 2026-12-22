"""P208.8 export identity and collision-safety regressions."""
import unittest
from pathlib import Path


class StorageExportCollisionSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.dialog = (cls.root / "app/gui/storage_review_dialog.py").read_text(encoding="utf-8")

    def test_archive_export_identity_contains_profile_and_session(self):
        self.assertIn('self._items[key] = ("archive", archived.session.profile_id, archived.session.session_id, archived.path)', self.dialog)
        self.assertIn('if safe_session:', self.dialog)
        self.assertIn('identity += f"-{safe_session}"', self.dialog)

    def test_backup_exports_are_namespaced_by_kind_and_profile(self):
        self.assertIn('identity = f"batman-{safe_kind}-{safe_profile}"', self.dialog)
        self.assertIn('self._export_destination_name(', self.dialog)

    def test_filename_length_is_bounded_and_extension_preserved(self):
        self.assertIn('max_stem = max(1, 240 - len(prefix) - len(suffix))', self.dialog)
        self.assertIn('return prefix + stem + suffix', self.dialog)

    def test_export_reports_sha256_of_verified_copy(self):
        self.assertIn('result.sha256', self.dialog)
        self.assertIn('Copied and verified:', self.dialog)

    def test_duplicate_destinations_are_rejected_before_overwrite(self):
        self.assertIn('destinations = set()', self.dialog)
        self.assertIn('Two selected items resolve to the same export filename', self.dialog)
        self.assertIn('transfer.transfer(source, destination, operation="copy")', self.dialog)

    def test_export_never_uses_move_operation(self):
        self.assertIn('operation="copy"', self.dialog)
        self.assertNotIn('operation="move"', self.dialog)


if __name__ == "__main__":
    unittest.main()
