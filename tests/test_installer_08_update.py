"""Installer patch 7: the update path never goes back and never throws anything away."""
import json
import tempfile
import unittest
from pathlib import Path

from core import installer, installer_update as update


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.v1 = self.base / "payload-1.0"
        (self.v1 / "app").mkdir(parents=True)
        (self.v1 / "app" / "main.py").write_text("VERSION = '1.0'\n", encoding="utf-8")
        (self.v1 / "app" / "same.py").write_text("SAME = True\n", encoding="utf-8")
        self.v2 = self.base / "payload-1.1"
        (self.v2 / "app").mkdir(parents=True)
        (self.v2 / "app" / "main.py").write_text("VERSION = '1.1'\n", encoding="utf-8")
        (self.v2 / "app" / "same.py").write_text("SAME = True\n", encoding="utf-8")
        (self.v2 / "app" / "added.py").write_text("NEW = True\n", encoding="utf-8")
        self.target = self.base / "installed"
        installer.install(self.v1, self.target, version="1.0")

    def test_the_installed_version_is_read_from_the_manifest(self):
        self.assertEqual(update.installed_version(self.target), "1.0")

    def test_a_folder_with_no_install_is_refused(self):
        with self.assertRaises(update.UpdateError):
            update.plan(self.base / "nothing", self.v2, version="1.1")

    def test_an_update_going_backwards_is_refused(self):
        installer.install(self.v2, self.target, version="1.1", upgrade=True)
        with self.assertRaises(update.UpdateError) as caught:
            update.plan(self.target, self.v1, version="1.0")
        self.assertIn("cannot go back", str(caught.exception))

    def test_the_plan_separates_new_replaced_and_unchanged_files(self):
        plan = update.plan(self.target, self.v2, version="1.1")
        self.assertEqual(plan["new"], ["app/added.py"])
        self.assertEqual(plan["replaced"], ["app/main.py"])
        self.assertEqual(plan["unchanged"], ["app/same.py"])
        self.assertFalse(plan["noop"])

    def test_the_same_version_with_no_changes_is_a_noop(self):
        plan = update.plan(self.target, self.v1, version="1.0")
        self.assertTrue(plan["noop"])
        result = update.apply(plan, self.v1)
        self.assertEqual(result["files_written"], 0)
        self.assertIsNone(result["journal"])

    def test_an_update_replaces_the_file_and_keeps_the_old_one(self):
        result = update.update(self.target, self.v2, version="1.1")
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"), "VERSION = '1.1'\n")
        kept = self.target / "old" / "1.0" / "app" / "main.py"
        self.assertTrue(kept.is_file())
        self.assertEqual(kept.read_text(encoding="utf-8"), "VERSION = '1.0'\n")
        self.assertEqual(result["kept"], ["app/main.py"])

    def test_an_update_never_deletes_a_file(self):
        (self.target / "app" / "user-notes.txt").write_text("mine\n", encoding="utf-8")
        update.update(self.target, self.v2, version="1.1")
        self.assertTrue((self.target / "app" / "user-notes.txt").is_file())
        self.assertTrue((self.target / "app" / "same.py").is_file())

    def test_the_journal_records_the_update_as_finished(self):
        result = update.update(self.target, self.v2, version="1.1")
        body = json.loads(Path(result["journal"]).read_text(encoding="utf-8"))
        self.assertTrue(body["finished"])
        self.assertEqual(body["from_version"], "1.0")
        self.assertEqual(body["to_version"], "1.1")
        self.assertEqual(update.journal_state(self.target), "finished")

    def test_an_install_with_no_update_yet_has_no_journal(self):
        self.assertEqual(update.journal_state(self.target), "none")

    def test_a_half_written_journal_reads_as_unfinished(self):
        (self.target / update.JOURNAL_NAME).write_text("{not json", encoding="utf-8")
        self.assertEqual(update.journal_state(self.target), "unfinished")

    def test_after_an_update_the_install_still_verifies(self):
        update.update(self.target, self.v2, version="1.1")
        from core import install_manifest
        manifest = install_manifest.read(self.target / install_manifest.MANIFEST_NAME)
        report = install_manifest.verify(self.target, manifest)
        self.assertEqual(report["counts"][install_manifest.OK], len(report["entries"]))

    def test_versions_compare_numerically_not_as_text(self):
        self.assertGreater(update._version_key("1.10"), update._version_key("1.9"))
        self.assertLess(update._version_key("1.9"), update._version_key("2.0"))


if __name__ == "__main__":
    unittest.main()
