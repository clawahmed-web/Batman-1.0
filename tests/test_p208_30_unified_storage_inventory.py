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

    def test_measures_database_file_and_sqlite_sidecars_without_mutating_them(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "task_history.sqlite3"
            wal = Path(str(database) + "-wal")
            shm = Path(str(database) + "-shm")
            database.write_bytes(b"database")
            wal.write_bytes(b"wal-data")
            shm.write_bytes(b"shm")
            before = (database.read_bytes(), wal.read_bytes(), shm.read_bytes())

            result = UnifiedStorageInventoryService([
                StorageRootSpec("task-history-db", "Task history database",
                                database, 100, kind="file"),
            ]).scan()

            root = result.roots[0]
            self.assertTrue(result.complete)
            self.assertEqual(root.status, "measured")
            self.assertEqual(root.measured_bytes, sum(map(len, before)))
            self.assertEqual(root.category_bytes, ((database.name, sum(map(len, before))),))
            self.assertEqual({entry.relative_path for entry in root.entries},
                             {database.name, wal.name, shm.name})
            self.assertEqual((database.read_bytes(), wal.read_bytes(), shm.read_bytes()), before)

    def test_missing_file_root_is_not_created_and_quota_warning_is_calculated(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "task_history.sqlite3"
            missing = UnifiedStorageInventoryService([
                StorageRootSpec("task-history-db", "Task history database",
                                database, 10, warning_ratio=0.5, kind="file"),
            ]).scan()
            self.assertTrue(missing.complete)
            self.assertEqual(missing.roots[0].status, "not_created")
            self.assertEqual(missing.roots[0].measured_bytes, 0)
            self.assertEqual(missing.roots[0].remaining_bytes, 10)
            self.assertFalse(missing.roots[0].warning)
            self.assertFalse(missing.roots[0].full)

            database.write_bytes(b"123456")
            measured = UnifiedStorageInventoryService([
                StorageRootSpec("task-history-db", "Task history database",
                                database, 10, warning_ratio=0.5, kind="file"),
            ]).scan().roots[0]
            self.assertTrue(measured.warning)
            self.assertFalse(measured.full)
            self.assertEqual(measured.remaining_bytes, 4)

    def test_file_root_rejects_symlinks_and_orphaned_sqlite_sidecars(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "real.sqlite3"
            target.write_bytes(b"data")
            link = base / "linked.sqlite3"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks are unavailable on this platform")
            result = UnifiedStorageInventoryService([
                StorageRootSpec("linked-db", "Linked database", link, kind="file"),
            ]).scan()
            self.assertEqual(result.roots[0].status, "unavailable")
            self.assertEqual(result.roots[0].error, "StorageScanError")

            orphan = base / "orphan.sqlite3"
            Path(str(orphan) + "-wal").write_bytes(b"orphan")
            result = UnifiedStorageInventoryService([
                StorageRootSpec("orphan-db", "Orphan database", orphan, kind="file"),
            ]).scan()
            self.assertEqual(result.roots[0].status, "unavailable")
            self.assertEqual(result.roots[0].error, "StorageScanError")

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
