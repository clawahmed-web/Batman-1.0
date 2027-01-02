"""Installer patch 12b: the window can back up and put a copy back.

The backup module is only useful if the person in front of the installer can reach it.
The window gets two more buttons and the same discipline as the others: nothing
happens silently, and a refusal is shown in words that say what to do next.

- BACK UP THIS COPY is offered only when there is a finished install, and it says
  where the snapshot went and how big it is;
- RESTORE THE LAST BACKUP is offered only when a backup exists, and it says what it
  restored and where the state it replaced was kept;
- the snapshot a restore takes of the state it replaces is never offered as "the last
  backup", so a restore cannot undo the previous restore by accident.
"""
import tempfile
import unittest
from pathlib import Path

from core import install_backup

try:
    from PyQt6.QtWidgets import QApplication
except Exception:  # pragma: no cover - Qt is not installed here
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class WindowBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman 1.0')\n", encoding="utf-8", newline="\n")
        self.target = self.base / "installed"
        from gui import installer_window
        self.window_module = installer_window

    def make(self, **kwargs):
        return self.window_module.InstallerWindow(self.payload, self.target, **kwargs)

    def installed(self):
        window = self.make()
        self.assertTrue(window.install()["ok"], window._status.text())
        return window

    def test_back_up_is_offered_only_when_there_is_a_copy(self):
        window = self.make()
        self.assertFalse(window._backup_button.isEnabled())
        self.assertFalse(window._restore_button.isEnabled())
        window.install()
        self.assertTrue(window._backup_button.isEnabled())

    def test_backing_up_says_where_it_went_and_turns_restore_on(self):
        window = self.installed()
        result = window.back_up()
        self.assertTrue(result["ok"], window._status.text())
        self.assertIn("Backed up", window._status.text())
        self.assertTrue((Path(result["destination"]) / install_backup.SNAPSHOT_NAME).is_file())
        self.assertTrue(window._restore_button.isEnabled())
        self.assertIn("Backed up version 1.0", window.summary())

    def test_restoring_brings_a_deleted_file_back_and_says_what_it_kept(self):
        window = self.installed()
        window.back_up()
        (self.target / "app" / "main.py").unlink()
        result = window.restore_backup()
        self.assertTrue(result["ok"], window._status.text())
        self.assertTrue((self.target / "app" / "main.py").is_file())
        # The snapshot holds the payload file and the install manifest, so both come back.
        self.assertIn("Restored 2 file(s) of version 1.0", window._status.text())
        self.assertIn("kept in", window._status.text())
        self.assertIn("Restored version 1.0", window.summary())

    def test_restore_without_a_backup_says_what_to_press(self):
        window = self.installed()
        result = window.restore_backup()
        self.assertFalse(result["ok"])
        self.assertIn("BACK UP THIS COPY", window._status.text())

    def test_the_snapshot_a_restore_takes_is_not_offered_as_the_last_backup(self):
        window = self.installed()
        window.back_up()
        first = window.latest_backup()
        (self.target / "app" / "main.py").unlink()
        window.restore_backup()
        self.assertEqual(window.latest_backup(), first)


if __name__ == "__main__":
    unittest.main()
