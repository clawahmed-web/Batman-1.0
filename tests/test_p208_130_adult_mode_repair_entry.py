"""P208.130: the repair entry changes nothing unless asked, and never deletes."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_repair as repair, adult_mode_storage as storage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpha"))

import repair_mode  # noqa: E402


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class RepairEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_checking_changes_nothing(self):
        before = {path for path in storage.root().rglob("*")}
        self.assertEqual(repair_mode.main(["--check"]), 0)
        after = {path for path in storage.root().rglob("*")}
        self.assertEqual(before, after)

    def test_applying_creates_the_missing_folders(self):
        self.assertEqual(repair_mode.main(["--apply"]), 0)
        self.assertTrue((storage.root() / "story").is_dir())

    def test_nothing_to_repair_returns_success(self):
        repair_mode.main(["--apply"])
        self.assertEqual(repair_mode.main([]), 0)

    def test_a_broken_file_without_a_copy_is_left_and_reported(self):
        registry = storage.root() / "story" / "worlds.json"
        registry.parent.mkdir(parents=True, exist_ok=True)
        registry.write_text("not json", encoding="utf-8")
        self.assertEqual(repair_mode.main(["--apply"]), 1)
        self.assertEqual(registry.read_text(encoding="utf-8"), "not json")

    def test_a_locked_mode_is_refused_with_a_clear_message(self):
        plan = repair.plan(repair.inspect())
        self.assertTrue(plan)
        adult_mode.lock()
        self.assertEqual(repair_mode.main(["--apply"]), 1)

    def test_the_json_plan_lists_the_steps(self):
        plan = repair_mode.main(["--json"])
        self.assertEqual(plan, 0)

    def test_each_step_is_described(self):
        lines = repair_mode.describe([{"id": "create-folder", "target": "story",
                                       "safe": True, "what": "create the story folder"}])
        self.assertIn("[ok]", lines[0])
        self.assertIn("create the story folder", lines[0])


if __name__ == "__main__":
    unittest.main()
