"""P208.125: a repair plans only safe steps, and never deletes anything."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_repair as repair, adult_mode_storage as storage


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class RepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_a_fresh_install_is_missing_folders(self):
        found = repair.inspect()
        self.assertIn("story", found.missing_folders)
        self.assertFalse(found.healthy)

    def test_the_plan_asks_to_create_the_missing_folders(self):
        actions = repair.plan(repair.inspect())
        self.assertTrue(any(item["id"] == "create-folder" and item["target"] == "story"
                            for item in actions))

    def test_applying_the_plan_creates_the_folders(self):
        repair.apply(repair.plan(repair.inspect()))
        self.assertTrue((storage.root() / "story").is_dir())

    def test_an_unreadable_file_with_a_copy_is_restored(self):
        registry = storage.root() / "story" / "worlds.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text('{"worlds": []}', encoding="utf-8")
        registry.with_name("worlds.json.old").write_text('{"worlds": []}', encoding="utf-8")
        registry.write_text("not json", encoding="utf-8")
        found = repair.inspect()
        self.assertIn("story/worlds.json", found.restorable)
        result = repair.apply(repair.plan(found))
        self.assertTrue(any(item["id"] == "restore-from-backup" for item in result["done"]))
        self.assertEqual(json.loads(registry.read_text(encoding="utf-8")), {"worlds": []})

    def test_a_restore_sets_the_broken_file_aside_instead_of_deleting_it(self):
        registry = storage.root() / "story" / "worlds.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text('{"worlds": []}', encoding="utf-8")
        registry.with_name("worlds.json.old").write_text('{"worlds": []}', encoding="utf-8")
        registry.write_text("not json", encoding="utf-8")
        repair.apply(repair.plan(repair.inspect()), now=100.0)
        aside = list(registry.parent.glob("worlds.json.broken-*"))
        self.assertEqual(len(aside), 1)
        self.assertEqual(aside[0].read_text(encoding="utf-8"), "not json")

    def test_an_unreadable_file_without_a_copy_is_left_for_the_owner(self):
        registry = storage.root() / "story" / "worlds.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text("not json", encoding="utf-8")
        actions = repair.plan(repair.inspect())
        self.assertTrue(any(item["id"] == "needs-attention" for item in actions))
        result = repair.apply(actions)
        self.assertTrue(any(item["id"] == "needs-attention" for item in result["refused"]))
        self.assertEqual(registry.read_text(encoding="utf-8"), "not json")

    def test_a_repair_never_removes_a_file(self):
        registry = storage.root() / "story" / "worlds.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text('{"worlds": []}', encoding="utf-8")
        before = {path for path in storage.root().rglob("*") if path.is_file()}
        repair.apply(repair.plan(repair.inspect()), now=100.0)
        after = {path for path in storage.root().rglob("*") if path.is_file()}
        self.assertTrue(before <= after)

    def test_the_report_reads_as_a_sentence(self):
        text = repair.report({"done": [{"target": "story"}], "refused": []})
        self.assertIn("finished", text)
        text = repair.report({"done": [], "refused": [{"target": "story/worlds.json"}]})
        self.assertIn("story/worlds.json", text)

    def test_repairing_needs_the_mode_unlocked(self):
        actions = repair.plan(repair.inspect())
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            repair.apply(actions)

    def test_a_healthy_install_has_nothing_to_do(self):
        repair.apply(repair.plan(repair.inspect()))
        found = repair.inspect()
        self.assertTrue(found.healthy)
        self.assertEqual(repair.plan(found), [])


if __name__ == "__main__":
    unittest.main()
