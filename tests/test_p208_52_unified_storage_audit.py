"""P208.52: overlap-checked aggregate storage review and honest completeness.

Configured quota inheritance remains visible rather than silently becoming usage-only; UI assertions target only the audit method.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from core.storage_review_audit import (
    build_storage_review_roots,
    format_storage_review_roots,
    format_storage_review_total,
    scan_storage_review_inventory,
)
from core.unified_storage_inventory import StorageRootSpec


class UnifiedStorageReviewAuditTests(unittest.TestCase):
    def _settings(self, root):
        return SimpleNamespace(
            conversation_root=root / "conversations",
            conversation_quota_bytes=1000,
            archive_root=root / "archive",
            archive_quota_bytes=2000,
            backup_root=root / "backups",
            backup_quota_bytes=3000,
            warning_ratio=0.85,
        )

    def _extra_roots(self, root):
        return {
            "task_roots": (
                StorageRootSpec("task-workspace", "Task workspace", root / "tasks"),
                StorageRootSpec("task-reports", "Task reports", root / "reports"),
                StorageRootSpec("task-history", "Task history", root / "task_history.sqlite3", kind="file"),
            ),
            "profile_roots": (
                StorageRootSpec("assistant-config", "Profiles, Personas and avatars", root / "config"),
            ),
            "memory_roots": (
                StorageRootSpec("assistant-memory", "Assistant memory", root / "memory" / "profiles"),
                StorageRootSpec("legacy-memory", "Legacy memory", root / "memory" / "long_term.json", kind="file"),
            ),
        }

    def test_aggregates_all_non_overlapping_categories_in_one_complete_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = self._settings(root)
            extras = self._extra_roots(root)
            (root / "conversations").mkdir()
            (root / "conversations" / "session.json").write_bytes(b"c" * 10)
            (root / "archive").mkdir()
            (root / "archive" / "deleted.json").write_bytes(b"a" * 20)
            (root / "backups").mkdir()
            (root / "backups" / "recovery.json").write_bytes(b"b" * 30)
            (root / "tasks").mkdir()
            (root / "tasks" / "task.json").write_bytes(b"t" * 40)
            (root / "reports").mkdir()
            (root / "reports" / "report.md").write_bytes(b"r" * 50)
            (root / "config").mkdir()
            (root / "config" / "batman_profiles.json").write_bytes(b"p" * 60)
            (root / "memory" / "profiles" / "jarvis").mkdir(parents=True)
            (root / "memory" / "profiles" / "jarvis" / "long_term.json").write_bytes(b"m" * 70)
            (root / "memory").mkdir(exist_ok=True)
            (root / "memory" / "long_term.json").write_bytes(b"l" * 80)

            inventory = scan_storage_review_inventory(settings, **extras)
            self.assertTrue(inventory.complete)
            self.assertEqual(len(inventory.roots), 9)
            self.assertEqual(inventory.total_measured_bytes, sum((10, 20, 30, 40, 50, 60, 70, 80)))
            summary = format_storage_review_total(inventory)
            self.assertIn("TOTAL MEASURED STORAGE", summary)
            self.assertIn("3 with configured quota values", summary)
            self.assertIn("6 usage-only", summary)
            rows = format_storage_review_roots(inventory)
            self.assertTrue(any("usage-only · no quota configured" in row for row in rows))
            self.assertTrue(any("configured quota" in row for row in rows))

    def test_unavailable_root_produces_partial_total_not_false_complete_total(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = self._settings(root)
            extras = self._extra_roots(root)
            bad = root / "not-a-directory"
            bad.write_text("not a directory", encoding="utf-8")
            extras["task_roots"] = (
                StorageRootSpec("bad-task-root", "Broken task root", bad),
            )
            inventory = scan_storage_review_inventory(settings, **extras)
            self.assertFalse(inventory.complete)
            summary = format_storage_review_total(inventory)
            self.assertIn("PARTIAL STORAGE MEASUREMENT", summary)
            self.assertIn("Not a complete total", summary)
            self.assertIn("Broken task root", summary)
            self.assertNotIn("TOTAL MEASURED STORAGE:", summary)

    def test_overlapping_roots_fail_closed_before_global_sum(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = self._settings(root)
            settings.archive_root = settings.conversation_root / "archive"
            with self.assertRaises(ValueError):
                scan_storage_review_inventory(
                    settings,
                    task_roots=(),
                    profile_roots=(),
                    memory_roots=(),
                )

    def test_archive_and_backup_inherit_the_configured_conversation_quota(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = self._settings(root)
            settings.archive_quota_bytes = None
            settings.backup_quota_bytes = 0
            roots = build_storage_review_roots(
                settings, task_roots=(), profile_roots=(), memory_roots=()
            )
            self.assertEqual(
                [item.quota_bytes for item in roots],
                [1000, 1000, 1000],
            )
            self.assertIn("inherits Conversations quota", roots[1].label)
            self.assertIn("inherits Conversations quota", roots[2].label)

    def test_unconfigured_categories_are_not_invented_as_zero(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            settings = SimpleNamespace(
                conversation_root=root / "conversations",
                conversation_quota_bytes=None,
                archive_root=None,
                archive_quota_bytes=None,
                backup_root=None,
                backup_quota_bytes=None,
                warning_ratio=0.85,
            )
            roots = build_storage_review_roots(
                settings, task_roots=(), profile_roots=(), memory_roots=()
            )
            self.assertEqual(len(roots), 1)
            self.assertIsNone(roots[0].quota_bytes)

    def test_storage_review_dialog_uses_one_unified_audit(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "gui" / "storage_review_dialog.py"
        ).read_text(encoding="utf-8")
        self.assertIn("scan_storage_review_inventory(self._settings)", source)
        self.assertIn("format_storage_review_total(inventory)", source)
        usage_section = source.split("def _refresh_usage", 1)[1].split("def refresh", 1)[0]
        self.assertNotIn("StorageQuotaManager", usage_section)
        self.assertIn("No combined total is being reported.", source)


if __name__ == "__main__":
    unittest.main()
