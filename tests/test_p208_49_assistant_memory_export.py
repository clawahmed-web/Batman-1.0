"""P208.49: complete, local, no-overwrite assistant memory export."""
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from core.memory_export import MemoryExportError, export_memory_file
from memory import memory_manager


class AssistantMemoryExportTests(unittest.TestCase):
    def test_exports_complete_json_and_reports_sha256(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "memory.json"
            target = root / "backup.json"
            original = json.dumps({"identity": {"name": {"value": "A"}}, "sessions": [{"summary": "full"}]}, ensure_ascii=False).encode()
            source.write_bytes(original)
            result = export_memory_file(source, target)
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(result["bytes"], len(original))
            self.assertTrue(result["verified"])
            self.assertTrue(result["local_only"])
            self.assertEqual(json.loads(target.read_text()), json.loads(original))

    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / "memory.json", root / "backup.json"
            source.write_text('{"notes": {}}')
            target.write_text("user-owned")
            with self.assertRaises(FileExistsError):
                export_memory_file(source, target)
            self.assertEqual(target.read_text(), "user-owned")

    def test_corrupt_json_is_rejected_without_creating_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / "memory.json", root / "backup.json"
            source.write_text("{broken")
            with self.assertRaises(MemoryExportError):
                export_memory_file(source, target)
            self.assertFalse(target.exists())

    def test_non_object_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / "memory.json", root / "backup.json"
            source.write_text("[]")
            with self.assertRaises(MemoryExportError):
                export_memory_file(source, target)
            self.assertFalse(target.exists())

    def test_symlink_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            real, link, target = root / "real.json", root / "link.json", root / "backup.json"
            real.write_text("{}")
            try:
                link.symlink_to(real)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(MemoryExportError):
                export_memory_file(link, target)
            self.assertFalse(target.exists())

    def test_missing_destination_directory_is_not_created(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "memory.json"
            source.write_text("{}")
            target = root / "missing" / "backup.json"
            with self.assertRaises(MemoryExportError):
                export_memory_file(source, target)
            self.assertFalse(target.parent.exists())


    def test_readonly_profile_resolver_uses_legacy_without_migrating(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "memory"
            root.mkdir()
            legacy = root / "long_term.json"
            legacy.write_text('{"identity": {}}', encoding="utf-8")
            with patch("core.assistant_profiles.initialize_profiles", return_value={"jarvis": {}}), \
                 unittest.mock.patch.object(memory_manager, "_memory_root", return_value=root):
                resolved = memory_manager.memory_path_for_profile_readonly("jarvis")
            self.assertEqual(resolved, legacy)
            self.assertFalse((root / "profiles").exists())

    def test_readonly_profile_resolver_prefers_profile_scoped_store(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "memory"
            target = root / "profiles" / "jarvis" / "long_term.json"
            target.parent.mkdir(parents=True)
            target.write_text('{"notes": {}}', encoding="utf-8")
            (root / "long_term.json").write_text('{"identity": {}}', encoding="utf-8")
            with unittest.mock.patch("core.assistant_profiles.initialize_profiles", return_value={"jarvis": {}}), \
                 unittest.mock.patch.object(memory_manager, "_memory_root", return_value=root):
                resolved = memory_manager.memory_path_for_profile_readonly("jarvis")
            self.assertEqual(resolved, target)

    def test_readonly_profile_resolver_rejects_unknown_profile(self):
        with tempfile.TemporaryDirectory() as temp:
            with unittest.mock.patch("core.assistant_profiles.initialize_profiles", return_value={"jarvis": {}}), \
                 unittest.mock.patch.object(memory_manager, "_memory_root", return_value=Path(temp)):
                with self.assertRaises(ValueError):
                    memory_manager.memory_path_for_profile_readonly("unknown")


if __name__ == "__main__":
    unittest.main()
