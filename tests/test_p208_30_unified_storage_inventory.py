"""P208.30: read-only aggregation of separately managed storage roots."""
import tempfile
import unittest
from pathlib import Path

from core.unified_storage_inventory import (
    StorageRootSpec,
    UnifiedStorageInventoryService,
)


class UnifiedStorageInventoryTests(unittest.TestCase):
    def test_aggregates_roots_and_top_level_categories_without_mutating_files(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            conversations = base / "conversations"
            archive = base / "archive"
            (conversations / "assistant-a").mkdir(parents=True)
            archive.mkdir()
            first = conversations / "assistant-a" / "session.json"
            second = archive / "deleted.json"
            first.write_bytes(b"conversation")
            second.write_bytes(b"archive-data")
            before = (first.read_bytes(), second.read_bytes())

            inventory = UnifiedStorageInventoryService([
                StorageRootSpec("conversations", "Conversations", conversations, 100),
                StorageRootSpec("archive", "Archive", archive),
            ]).scan()

            self.assertTrue(inventory.complete)
            self.assertEqual(inventory.total_measured_bytes, len(before[0]) + len(before[1]))
            self.assertEqual([root.status for root in inventory.roots], ["measured", "measured"])
            self.assertEqual(inventory.roots[0].category_bytes, (("assistant-a", len(before[0])),))
            self.assertEqual(inventory.roots[0].remaining_bytes, 100 - len(before[0]))
            self.assertIsNone(inventory.roots[1].quota_bytes)
            self.assertIsNone(inventory.roots[1].remaining_bytes)
            self.assertEqual((first.read_bytes(), second.read_bytes()), before)

    def test_missing_optional_root_is_reported_separately_from_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            missing = Path(temp) / "not-created"
            result = UnifiedStorageInventoryService([
                StorageRootSpec("archive", "Archive", missing, 500),
            ]).scan()

            self.assertTrue(result.complete)
            self.assertEqual(result.total_measured_bytes, 0)
            self.assertEqual(result.roots[0].status, "not_created")
            self.assertEqual(result.roots[0].measured_bytes, 0)
            self.assertEqual(result.roots[0].remaining_bytes, 500)

    def test_rejects_duplicate_ids_and_overlapping_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "library"
            child = root / "child"
            with self.assertRaises(ValueError):
                UnifiedStorageInventoryService([
                    StorageRootSpec("same", "One", root),
                    StorageRootSpec("same", "Two", child),
                ])
            with self.assertRaises(ValueError):
                UnifiedStorageInventoryService([
                    StorageRootSpec("parent", "Parent", root),
                    StorageRootSpec("child", "Child", child),
                ])

    def test_unsafe_root_is_unavailable_and_marks_inventory_incomplete(self):
        with tempfile.TemporaryDirectory() as temp:
            root_file = Path(temp) / "not-a-directory"
            root_file.write_text("file", encoding="utf-8")
            result = UnifiedStorageInventoryService([
                StorageRootSpec("broken", "Broken", root_file),
            ]).scan()

            self.assertFalse(result.complete)
            self.assertEqual(result.unavailable_root_ids, ("broken",))
            self.assertEqual(result.roots[0].status, "unavailable")
            self.assertIsNone(result.roots[0].measured_bytes)
            self.assertEqual(result.roots[0].error, "StorageScanError")


if __name__ == "__main__":
    unittest.main()
