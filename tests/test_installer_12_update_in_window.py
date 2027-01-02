"""Installer patch 10: the window updates a copy without losing what it replaces.

The update path is its own module (``core.installer_update``) because its rules are
stricter than install: never backwards, every replaced file kept under
``old/<version>/``, a journal so Repair can see an unfinished update. This test keeps
the window honest about all of it:

- UPDATE is offered only when there is a finished copy in the folder;
- INSTALL says "press UPDATE" instead of failing with a developer message;
- an update to the same version changes nothing and says so;
- an update backwards is refused and changes nothing;
- an unfinished journal is shown, not hidden.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import installer_update as update

try:
    from PyQt6.QtWidgets import QApplication
except Exception:  # pragma: no cover - Qt is not installed here
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class UpdateInWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        self.write("app/main.py", "print('batman 1.0')\n")
        self.target = self.base / "installed"
        from gui import installer_window
        self.window_module = installer_window

    def write(self, relative, text):
        path = self.payload / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def make(self, **kwargs):
        return self.window_module.InstallerWindow(self.payload, self.target, **kwargs)

    def installed(self, version="1.0"):
        window = self.make(version=version)
        result = window.install()
        self.assertTrue(result["ok"], window._status.text())
        return window

    def test_update_is_offered_only_when_there_is_a_copy(self):
        window = self.make(version="1.1")
        self.assertFalse(window._update_button.isEnabled())
        window.install()
        self.assertTrue(window._update_button.isEnabled())

    def test_updating_an_empty_folder_changes_nothing_and_says_to_install(self):
        window = self.make(version="1.1")
        result = window.apply_update()
        self.assertFalse(result["ok"])
        self.assertIn("Press INSTALL", window._status.text())
        self.assertFalse(self.target.exists())

    def test_an_update_writes_the_new_file_and_keeps_the_replaced_one(self):
        self.installed("1.0")
        self.write("app/main.py", "print('batman 1.1')\n")
        self.write("app/extra.py", "x = 2\n")
        window = self.make(version="1.1")
        result = window.apply_update()
        self.assertTrue(result["ok"], window._status.text())
        self.assertEqual(result["version"], "1.1")
        self.assertEqual(result["kept"], ["app/main.py"])
        self.assertTrue((self.target / "app" / "extra.py").is_file())
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"),
                         "print('batman 1.1')\n")
        kept = self.target / "old" / "1.0" / "app" / "main.py"
        self.assertTrue(kept.is_file())
        self.assertEqual(kept.read_text(encoding="utf-8"), "print('batman 1.0')\n")
        self.assertEqual(update.journal_state(self.target), "finished")
        self.assertIn("Updated 1.0 to 1.1", window._status.text())
        self.assertIn("Updated to 1.1", window.summary())

    def test_updating_to_the_same_version_changes_nothing_and_says_so(self):
        self.installed("1.0")
        window = self.make(version="1.0")
        result = window.apply_update()
        self.assertTrue(result["ok"])
        self.assertTrue(result.get("noop"))
        self.assertEqual(result["files_written"], 0)
        self.assertIn("already version 1.0", window._status.text())
        self.assertFalse((self.target / "old").exists())

    def test_an_update_backwards_is_refused_and_changes_nothing(self):
        self.installed("2.0")
        window = self.make(version="1.0")
        result = window.apply_update()
        self.assertFalse(result["ok"])
        self.assertIn("cannot go back", window._status.text())
        self.assertEqual((self.target / "app" / "main.py").read_text(encoding="utf-8"),
                         "print('batman 1.0')\n")
        self.assertEqual(update.installed_version(self.target), "2.0")

    def test_install_over_another_version_points_at_update(self):
        self.installed("1.0")
        self.write("app/main.py", "print('batman 1.1')\n")
        window = self.make(version="1.1")
        result = window.install()
        self.assertFalse(result["ok"])
        self.assertIn("Press UPDATE", window._status.text())
        self.assertEqual(update.installed_version(self.target), "1.0")

    def test_a_version_difference_is_shown_before_anything_is_pressed(self):
        self.installed("1.0")
        window = self.make(version="1.1")
        self.assertIn("This folder holds version 1.0", window._status.text())

    def test_an_unfinished_journal_is_shown(self):
        self.installed("1.0")
        journal = self.target / update.JOURNAL_NAME
        journal.write_text(json.dumps({"from_version": "1.0", "to_version": "1.1",
                                       "finished": False}), encoding="utf-8")
        window = self.make(version="1.1")
        self.assertIn("did not finish", window._status.text())
        self.assertIn("REPAIR", window._status.text())


if __name__ == "__main__":
    unittest.main()
