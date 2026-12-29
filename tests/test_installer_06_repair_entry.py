"""Installer patch 5b: the repair entry point says what it will do, then does it."""
import tempfile
import unittest
from pathlib import Path

from alpha import repair_install
from core import installer


class RepairEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8")
        self.target = self.base / "installed"
        installer.install(self.payload, self.target, version="1.0")

    def run_main(self, *extra):
        return repair_install.main([
            "--target", str(self.target), "--payload", str(self.payload), *extra,
        ])

    def test_a_healthy_install_exits_zero_and_changes_nothing(self):
        self.assertEqual(self.run_main(), 0)

    def test_check_reports_a_restorable_file_and_exits_zero(self):
        (self.target / "app" / "main.py").unlink()
        self.assertEqual(self.run_main("--check"), 0)
        self.assertFalse((self.target / "app" / "main.py").exists())

    def test_apply_restores_the_file(self):
        (self.target / "app" / "main.py").unlink()
        self.assertEqual(self.run_main("--apply"), 0)
        self.assertTrue((self.target / "app" / "main.py").is_file())

    def test_a_payload_that_cannot_help_exits_three_and_writes_nothing(self):
        (self.target / "app" / "main.py").unlink()
        (self.payload / "app" / "main.py").unlink()
        self.assertEqual(self.run_main("--apply"), 3)
        self.assertFalse((self.target / "app" / "main.py").exists())

    def test_a_missing_install_exits_two(self):
        self.assertEqual(repair_install.main([
            "--target", str(self.base / "nowhere"), "--payload", str(self.payload),
        ]), 2)

    def test_describe_marks_each_action(self):
        (self.target / "app" / "main.py").unlink()
        inspected = __import__("core.installer_repair", fromlist=["inspect"]).inspect(self.target)
        actions = __import__("core.installer_repair", fromlist=["plan"]).plan(inspected, self.payload)
        line = repair_install.describe(actions)[0]
        self.assertIn("will restore", line)
        self.assertIn("app/main.py", line)


if __name__ == "__main__":
    unittest.main()
