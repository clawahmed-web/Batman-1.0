"""P208.47: assistant long-term memory inventory without migration side effects."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.assistant_memory_roots import (
    build_assistant_memory_roots,
    format_assistant_memory_inventory,
)
from core.task_storage_roots import build_desktop_task_storage_roots
from core.unified_storage_inventory import UnifiedStorageInventoryService


class AssistantMemoryStorageTests(unittest.TestCase):
    def test_registers_only_profile_memory_and_legacy_file(self):
        with tempfile.TemporaryDirectory() as temp:
            roots = build_assistant_memory_roots(memory_root=Path(temp) / "memory")
            self.assertEqual(
                [root.root_id for root in roots],
                ["assistant-long-term-memory", "legacy-shared-memory"],
            )
            self.assertEqual([root.kind for root in roots], ["directory", "file"])
            self.assertTrue(all(root.quota_bytes is None for root in roots))
            self.assertEqual(roots[0].path, (Path(temp) / "memory" / "profiles").absolute())
            self.assertEqual(roots[1].path, (Path(temp) / "memory" / "long_term.json").absolute())

    def test_measures_profile_memory_and_legacy_backup_without_creating_or_migrating(self):
        with tempfile.TemporaryDirectory() as temp:
            memory = Path(temp) / "memory"
            profile_file = memory / "profiles" / "jarvis" / "long_term.json"
            legacy_file = memory / "long_term.json"
            profile_file.parent.mkdir(parents=True)
            profile_file.write_bytes(b"profile-memory")
            legacy_file.write_bytes(b"legacy-memory")
            before = (profile_file.read_bytes(), legacy_file.read_bytes())

            inventory = UnifiedStorageInventoryService(
                build_assistant_memory_roots(memory_root=memory)
            ).scan()
            self.assertTrue(inventory.complete)
            self.assertEqual(inventory.total_measured_bytes, sum(map(len, before)))
            self.assertEqual([root.status for root in inventory.roots], ["measured", "measured"])
            self.assertEqual((profile_file.read_bytes(), legacy_file.read_bytes()), before)

    def test_memory_roots_do_not_overlap_desktop_task_roots(self):
        with tempfile.TemporaryDirectory() as temp:
            memory = Path(temp) / "memory"
            roots = build_assistant_memory_roots(memory_root=memory)
            tasks = build_desktop_task_storage_roots(
                tasks_root=memory / "tasks",
                reports_root=Path(temp) / "reports",
                history_database=memory / "task_history.sqlite3",
            )
            inventory = UnifiedStorageInventoryService((*roots, *tasks)).scan()
            self.assertTrue(inventory.complete)
            self.assertEqual(len(inventory.roots), 5)
            self.assertEqual(inventory.total_measured_bytes, 0)

    def test_missing_memory_stores_are_reported_without_side_effects(self):
        with tempfile.TemporaryDirectory() as temp:
            memory = Path(temp) / "memory"
            inventory = UnifiedStorageInventoryService(
                build_assistant_memory_roots(memory_root=memory)
            ).scan()
            self.assertTrue(inventory.complete)
            self.assertFalse(memory.exists())
            self.assertEqual(
                [root.status for root in inventory.roots],
                ["not_created", "not_created"],
            )

    def test_formatter_does_not_render_unavailable_as_zero(self):
        rows = format_assistant_memory_inventory(SimpleNamespace(
            complete=False,
            roots=(SimpleNamespace(
                label="Assistant long-term memory", status="unavailable",
                measured_bytes=None, entry_count=None,
            ),),
        ))
        self.assertIn("usage unavailable", rows[0])
        self.assertIn("inventory incomplete", rows[1])
        self.assertNotIn("0.00 MB", " ".join(rows))

    def test_storage_review_wires_memory_inventory(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "core" / "storage_review_audit.py"
        ).read_text(encoding="utf-8")
        self.assertIn("build_assistant_memory_roots()", source)
        self.assertIn("roots.extend(tuple(memory_roots)", source)
        self.assertIn("UnifiedStorageInventoryService(roots).scan()", source)


if __name__ == "__main__":
    unittest.main()
