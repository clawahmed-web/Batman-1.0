"""P208.6 verified selected storage-item transfer regressions."""
import tempfile
import unittest
from pathlib import Path

from core.storage_item_transfer import (
    StorageItemTransferError,
    StorageItemTransferService,
)
from core.storage_quota import StorageQuotaManager, StorageQuotaError


class StorageItemTransferTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source_root = self.base / "managed"
        self.source_root.mkdir()
        self.destination_root = self.base / "external-drive"
        self.destination_root.mkdir()
        self.source = self.source_root / "selected.json"
        self.source.write_bytes(b"conversation snapshot\n" * 200)
        self.service = StorageItemTransferService((self.source_root,))

    def test_copy_verifies_destination_and_retains_original(self):
        target = self.destination_root / "export.json"
        result = self.service.transfer(self.source, target, operation="copy")
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes(), self.source.read_bytes())
        self.assertTrue(self.source.exists())
        self.assertTrue(result.source_retained)
        self.assertEqual(result.bytes_copied, self.source.stat().st_size)
        self.assertEqual(len(result.sha256), 64)

    def test_move_removes_source_only_after_verified_publication(self):
        target = self.destination_root / "moved.json"
        result = self.service.transfer(self.source, target, operation="move")
        self.assertTrue(target.is_file())
        self.assertFalse(self.source.exists())
        self.assertFalse(result.source_retained)
        self.assertEqual(target.read_bytes(), b"conversation snapshot\n" * 200)

    def test_existing_destination_is_never_overwritten(self):
        target = self.destination_root / "keep.json"
        target.write_bytes(b"do not replace")
        with self.assertRaises(StorageItemTransferError):
            self.service.transfer(self.source, target, operation="move")
        self.assertEqual(target.read_bytes(), b"do not replace")
        self.assertTrue(self.source.exists())

    def test_relative_and_parent_traversal_destinations_are_rejected(self):
        with self.assertRaises(ValueError):
            self.service.transfer(self.source, "relative.json")
        with self.assertRaises(ValueError):
            self.service.transfer(self.source, self.destination_root / ".." / "escape.json")
        self.assertTrue(self.source.exists())

    def test_source_outside_selected_managed_roots_is_rejected(self):
        outside = self.base / "private.txt"
        outside.write_text("private", encoding="utf-8")
        with self.assertRaisesRegex(StorageItemTransferError, "outside"):
            self.service.transfer(outside, self.destination_root / "copy.txt")
        self.assertTrue(outside.exists())

    def test_symbolic_link_source_is_rejected_without_following_target(self):
        link = self.source_root / "linked.json"
        try:
            link.symlink_to(self.source)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        with self.assertRaises(StorageItemTransferError):
            self.service.transfer(link, self.destination_root / "copy.json")
        self.assertTrue(self.source.exists())
        self.assertFalse((self.destination_root / "copy.json").exists())

    def test_symbolic_link_destination_parent_is_rejected(self):
        linked_parent = self.base / "linked-drive"
        try:
            linked_parent.symlink_to(self.destination_root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is not available")
        with self.assertRaises(StorageItemTransferError):
            self.service.transfer(self.source, linked_parent / "copy.json")
        self.assertTrue(self.source.exists())

    def test_quota_reservation_blocks_transfer_without_mutating_source(self):
        quota = StorageQuotaManager(self.destination_root, 10)
        service = StorageItemTransferService((self.source_root,), quota_manager=quota)
        with self.assertRaises(StorageQuotaError):
            service.transfer(self.source, self.destination_root / "too-large.json")
        self.assertTrue(self.source.exists())
        self.assertEqual(list(self.destination_root.iterdir()), [])

    def test_destination_must_be_inside_supplied_quota_root(self):
        quota = StorageQuotaManager(self.destination_root, 1024 * 1024)
        service = StorageItemTransferService((self.source_root,), quota_manager=quota)
        with self.assertRaisesRegex(StorageItemTransferError, "outside"):
            service.transfer(self.source, self.base / "outside.json")
        self.assertTrue(self.source.exists())

    def test_invalid_operation_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.transfer(self.source, self.destination_root / "copy.json", operation="delete")
        self.assertTrue(self.source.exists())

    def test_failed_publication_keeps_source_and_cleans_staging(self):
        import unittest.mock
        target = self.destination_root / "copy.json"
        with unittest.mock.patch("core.storage_item_transfer.os.link", side_effect=OSError("unsupported")):
            with self.assertRaisesRegex(StorageItemTransferError, "publish"):
                self.service.transfer(self.source, target, operation="move")
        self.assertTrue(self.source.exists())
        self.assertFalse(target.exists())
        self.assertEqual(list(self.destination_root.iterdir()), [])

    def test_source_mutation_during_copy_is_rejected(self):
        import unittest.mock
        original = self.source.read_bytes()
        real_copy = __import__("shutil").copyfileobj

        def mutate_after_copy(source, destination, length=0):
            real_copy(source, destination, length)
            self.source.write_bytes(original + b"changed")

        target = self.destination_root / "copy.json"
        with unittest.mock.patch("core.storage_item_transfer.shutil.copyfileobj", side_effect=mutate_after_copy):
            with self.assertRaisesRegex(StorageItemTransferError, "changed during transfer"):
                self.service.transfer(self.source, target, operation="move")
        self.assertTrue(self.source.exists())
        self.assertFalse(target.exists())

    def test_source_mutation_after_publication_reports_verified_copy_and_retains_source(self):
        import unittest.mock
        original = self.source.read_bytes()
        real_digest = self.service._digest
        calls = 0

        def mutate_before_final_source_check(path):
            nonlocal calls
            calls += 1
            if calls == 3:
                self.source.write_bytes(original + b"changed after publication")
            return real_digest(path)

        target = self.destination_root / "published-copy.json"
        with unittest.mock.patch.object(
            self.service, "_digest", side_effect=mutate_before_final_source_check
        ):
            result = self.service.transfer(self.source, target, operation="move")

        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes(), original)
        self.assertTrue(self.source.is_file())
        self.assertNotEqual(self.source.read_bytes(), original)
        self.assertTrue(result.source_retained)
        self.assertEqual(result.sha256, real_digest(target))
        self.assertEqual(calls, 3)

    def test_invalid_managed_root_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            StorageItemTransferService(())
        regular_file = self.base / "not-a-folder"
        regular_file.write_text("x", encoding="utf-8")
        with self.assertRaises(ValueError):
            StorageItemTransferService((regular_file,))


if __name__ == "__main__":
    unittest.main()
