"""Installer patch 5: repair puts back its own files and nothing else."""
import json
import tempfile
import unittest
from pathlib import Path

from core import install_manifest, installer, installer_repair as repair


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8")
        (self.payload / "app" / "gui.py").write_text("VALUE = 1\n", encoding="utf-8")
        self.target = self.base / "installed"
        installer.install(self.payload, self.target, version="1.0")

    def test_a_healthy_install_is_reported_as_ok_with_nothing_to_do(self):
        inspected = repair.inspect(self.target)
        self.assertEqual(inspected["status"], "ok")
        self.assertEqual(repair.plan(inspected, self.payload), [])

    def test_a_missing_file_is_planned_for_restore(self):
        (self.target / "app" / "gui.py").unlink()
        inspected = repair.inspect(self.target)
        self.assertEqual(inspected["status"], "needs-repair")
        actions = repair.plan(inspected, self.payload)
        self.assertEqual([item["action"] for item in actions], [repair.RESTORE])
        self.assertEqual(actions[0]["path"], "app/gui.py")

    def test_a_damaged_file_is_put_back_and_verifies_again(self):
        (self.target / "app" / "main.py").write_text("broken\n", encoding="utf-8")
        result = repair.repair(self.target, self.payload)
        self.assertEqual(result["restored"], ["app/main.py"])
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"), "print('batman')\n")
        self.assertEqual(repair.inspect(self.target)["status"], "ok")

    def test_a_user_file_is_never_touched_and_shows_up_in_the_report(self):
        (self.target / "notes.txt").write_text("mine\n", encoding="utf-8")
        (self.target / "app" / "gui.py").unlink()
        result = repair.repair(self.target, self.payload)
        self.assertEqual((self.target / "notes.txt").read_text(encoding="utf-8"), "mine\n")
        self.assertIn("notes.txt", result["unowned"])
        self.assertNotIn("notes.txt", result["restored"])

    def test_nothing_is_ever_deleted(self):
        extra = self.target / "app" / "unknown.py"
        extra.write_text("x = 1\n", encoding="utf-8")
        repair.repair(self.target, self.payload)
        self.assertTrue(extra.is_file())

    def test_a_file_the_payload_cannot_supply_asks_for_the_bundle(self):
        (self.target / "app" / "gui.py").unlink()
        (self.payload / "app" / "gui.py").unlink()
        actions = repair.plan(repair.inspect(self.target), self.payload)
        self.assertEqual(actions[0]["action"], repair.NEED_BUNDLE)
        self.assertIn("bundle", actions[0]["what"])

    def test_a_payload_file_with_the_wrong_hash_is_not_used(self):
        (self.target / "app" / "gui.py").unlink()
        (self.payload / "app" / "gui.py").write_text("VALUE = 2\n", encoding="utf-8")
        actions = repair.plan(repair.inspect(self.target), self.payload)
        self.assertEqual(actions[0]["action"], repair.NEED_BUNDLE)

    def test_an_install_with_no_manifest_is_an_unfinished_install(self):
        empty = self.base / "half-installed"
        (empty / "app").mkdir(parents=True)
        (empty / "app" / "main.py").write_text("x\n", encoding="utf-8")
        inspected = repair.inspect(empty)
        self.assertEqual(inspected["status"], "no-manifest")
        actions = repair.plan(inspected, self.payload)
        self.assertEqual(actions[0]["action"], repair.NEED_BUNDLE)
        self.assertIn("no file will be deleted", actions[0]["what"])

    def test_a_hand_edited_manifest_is_not_used_to_repair(self):
        manifest_path = self.target / install_manifest.MANIFEST_NAME
        body = json.loads(manifest_path.read_text(encoding="utf-8"))
        body["files"][0]["sha256"] = "e" * 64
        manifest_path.write_text(json.dumps(body), encoding="utf-8")
        inspected = repair.inspect(self.target)
        self.assertEqual(inspected["status"], "bad-manifest")
        self.assertEqual(repair.plan(inspected, self.payload)[0]["action"], repair.NEED_BUNDLE)

    def test_a_file_from_another_version_is_reported_not_replaced(self):
        manifest_path = self.target / install_manifest.MANIFEST_NAME
        body = json.loads(manifest_path.read_text(encoding="utf-8"))
        for item in body["files"]:
            item["version"] = "0.9"
        body["digest"] = install_manifest.digest({k: v for k, v in body.items() if k != "digest"})
        manifest_path.write_text(json.dumps(body), encoding="utf-8")
        inspected = repair.inspect(self.target)
        inspected["report"] = install_manifest.verify(self.target, inspected["manifest"], version="1.0")
        actions = repair.plan(inspected, self.payload)
        self.assertTrue(all(item["action"] == repair.REPORT_ONLY for item in actions))
        self.assertIn("does not upgrade", actions[0]["what"])

    def test_the_report_is_written_to_disk(self):
        (self.target / "app" / "gui.py").unlink()
        result = repair.repair(self.target, self.payload)
        report = Path(result["report"])
        self.assertTrue(report.is_file())
        body = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(body["restored"], ["app/gui.py"])

    def test_repairing_a_folder_that_does_not_exist_is_an_error(self):
        with self.assertRaises(repair.RepairError):
            repair.inspect(self.base / "nowhere")


if __name__ == "__main__":
    unittest.main()
