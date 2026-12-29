"""Installer patch 12: back up an install, check the backup, put it back.

An update keeps the files it replaces. That is not a rollback: a version is more
than the files the next one happened to overwrite. This test holds the rules of the
backup module:

- a backup is a copy of everything the install owns, with a record of every file's
  size and SHA-256, and it is never written over another backup;
- a restore checks the backup first and refuses one that is missing a file or whose
  bytes changed, without touching the install;
- a restore keeps the state it replaces under old/<version>/pre-restore;
- a folder with no finished install cannot be backed up.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import install_backup, install_manifest, installer


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app" / "gui").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman 1.0')\n", encoding="utf-8", newline="\n")
        (self.payload / "app" / "gui" / "window.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
        self.target = self.base / "installed"
        installer.install(self.payload, self.target, version="1.0")
        self.write_target("app/config/batman_profiles.json", '{"theme": "night"}\n')
        self.write_target("app/keys/api.json", '{"openai": "sk-test"}\n')

    def write_target(self, relative, text):
        path = self.target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def backup(self, **kwargs):
        return install_backup.create(self.target, self.base / "snapshot", **kwargs)

    def test_a_backup_covers_the_payload_the_manifest_and_the_user_files(self):
        result = self.backup()
        body = json.loads(Path(result["snapshot"]).read_text(encoding="utf-8"))
        paths = [entry["path"] for entry in body["files"]]
        self.assertIn("app/main.py", paths)
        self.assertIn("app/gui/window.py", paths)
        self.assertIn(install_manifest.MANIFEST_NAME, paths)
        self.assertIn("app/config/batman_profiles.json", paths)
        self.assertIn("app/keys/api.json", paths)
        self.assertEqual(body["version"], "1.0")
        self.assertEqual(result["files"], len(paths))
        for entry in body["files"]:
            self.assertTrue((self.base / "snapshot" / entry["path"]).is_file())

    def test_a_second_backup_in_the_same_place_is_refused(self):
        self.backup()
        with self.assertRaises(install_backup.BackupError) as raised:
            self.backup()
        self.assertIn("already", str(raised.exception))

    def test_a_folder_with_no_install_cannot_be_backed_up(self):
        with self.assertRaises(install_backup.BackupError):
            install_backup.create(self.base / "empty", self.base / "snap2")

    def test_a_fresh_backup_verifies(self):
        self.backup()
        check = install_backup.verify(self.base / "snapshot")
        self.assertTrue(check["ok"], check)
        self.assertEqual(check["missing"], [])
        self.assertEqual(check["changed"], [])

    def test_a_missing_file_makes_the_backup_unusable(self):
        self.backup()
        (self.base / "snapshot" / "app" / "gui" / "window.py").unlink()
        check = install_backup.verify(self.base / "snapshot")
        self.assertFalse(check["ok"])
        self.assertEqual(check["missing"], ["app/gui/window.py"])

    def test_changed_bytes_make_the_backup_unusable(self):
        self.backup()
        (self.base / "snapshot" / "app" / "main.py").write_text("print('tampered')\n", encoding="utf-8")
        check = install_backup.verify(self.base / "snapshot")
        self.assertFalse(check["ok"])
        self.assertEqual(check["changed"], ["app/main.py"])

    def test_a_restore_puts_back_a_deleted_file_and_keeps_what_it_replaced(self):
        self.backup()
        (self.target / "app" / "main.py").unlink()
        self.write_target("app/gui/window.py", "x = 2  # changed after the backup\n")
        result = install_backup.restore(self.base / "snapshot", self.target)
        self.assertEqual(result["version"], "1.0")
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"),
                         "print('batman 1.0')\n")
        self.assertEqual((self.target / "app" / "gui" / "window.py").read_text(encoding="utf-8"), "x = 1\n")
        kept = Path(result["pre_restore"]) / "app" / "gui" / "window.py"
        self.assertTrue(kept.is_file())
        self.assertEqual(kept.read_text(encoding="utf-8"), "x = 2  # changed after the backup\n")

    def test_a_damaged_backup_is_refused_and_nothing_changes(self):
        self.backup()
        (self.base / "snapshot" / "app" / "main.py").write_text("print('tampered')\n", encoding="utf-8")
        before = (self.target / "app" / "main.py").read_text(encoding="utf-8")
        with self.assertRaises(install_backup.BackupError) as raised:
            install_backup.restore(self.base / "snapshot", self.target)
        self.assertIn("Nothing was touched", str(raised.exception))
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"), before)

    def test_user_files_come_back_too(self):
        self.backup()
        (self.target / "app" / "keys" / "api.json").write_text('{"openai": "rotated"}\n', encoding="utf-8")
        install_backup.restore(self.base / "snapshot", self.target)
        self.assertEqual((self.target / "app" / "keys" / "api.json").read_text(encoding="utf-8"),
                         '{"openai": "sk-test"}\n')


class UpdateTakesABackupTests(unittest.TestCase):
    """An update must be able to put the previous version back, not just its diff."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        self.write_payload("app/main.py", "print('batman 1.0')\n")
        self.target = self.base / "installed"
        installer.install(self.payload, self.target, version="1.0")
        (self.target / "app" / "keys").mkdir(parents=True)
        (self.target / "app" / "keys" / "api.json").write_text('{"k": "v"}\n', encoding="utf-8")

    def write_payload(self, relative, text):
        path = self.payload / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def test_the_update_keeps_a_full_backup_of_what_it_replaced(self):
        from core import installer_update as update
        self.write_payload("app/main.py", "print('batman 1.1')\n")
        result = update.update(self.target, self.payload, version="1.1")
        self.assertIsNotNone(result["backup"])
        check = install_backup.verify(result["backup"])
        self.assertTrue(check["ok"], check)
        self.assertEqual(check["version"], "1.0")
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"),
                         "print('batman 1.1')\n")

    def test_the_backup_puts_the_previous_version_back(self):
        from core import installer_update as update
        self.write_payload("app/main.py", "print('batman 1.1')\n")
        result = update.update(self.target, self.payload, version="1.1")
        install_backup.restore(result["backup"], self.target)
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"),
                         "print('batman 1.0')\n")
        self.assertEqual(update.installed_version(self.target), "1.0")
        self.assertEqual((self.target / "app" / "keys" / "api.json").read_text(encoding="utf-8"),
                         '{"k": "v"}\n')


class BackupCommandTests(unittest.TestCase):
    """The command line says what it did, and its exit code says how it went."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        payload = self.base / "payload"
        (payload / "app").mkdir(parents=True)
        (payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        self.target = self.base / "installed"
        installer.install(payload, self.target, version="1.0")
        self.snapshot = self.base / "snap"
        from alpha import restore_backup
        self.command = restore_backup

    def run_main(self, *arguments):
        return self.command.main(list(arguments))

    def test_a_backup_check_and_restore_all_report_zero(self):
        self.assertEqual(self.run_main("--target", str(self.target), "--backup", "--backup-to",
                                       str(self.snapshot)), 0)
        self.assertEqual(self.run_main("--target", str(self.target), "--snapshot", str(self.snapshot)), 0)
        (self.target / "app" / "main.py").unlink()
        self.assertEqual(self.run_main("--target", str(self.target), "--snapshot", str(self.snapshot),
                                       "--restore"), 0)
        self.assertTrue((self.target / "app" / "main.py").is_file())

    def test_a_damaged_snapshot_exits_three_and_says_what_is_wrong(self):
        self.run_main("--target", str(self.target), "--backup", "--backup-to", str(self.snapshot))
        (self.snapshot / "app" / "main.py").write_text("tampered\n", encoding="utf-8")
        self.assertEqual(self.run_main("--target", str(self.target), "--snapshot", str(self.snapshot)), 3)
        self.assertEqual(self.run_main("--target", str(self.target), "--snapshot", str(self.snapshot),
                                       "--restore"), 3)

    def test_a_missing_snapshot_argument_exits_three(self):
        self.assertEqual(self.run_main("--target", str(self.target)), 3)


if __name__ == "__main__":
    unittest.main()
