"""P208.101: the Adult Fantasy Mode entry screen."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication

from core import adult_mode
from gui.adult_mode_dialog import AdultModeDialog


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _dialog(self):
        dialog = AdultModeDialog()
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_first_screen_asks_for_the_age_confirmation_and_a_password(self):
        dialog = self._dialog()
        self.assertTrue(dialog._age_box.isVisibleTo(dialog))
        self.assertFalse(dialog._confirm.isHidden())
        self.assertIn("18", dialog._intro.text())
        self.assertIn("never starts on its own", dialog._intro.text())

    def test_activation_refuses_without_the_age_confirmation(self):
        dialog = self._dialog()
        dialog._password.setText("correct horse battery")
        dialog._confirm.setText("correct horse battery")
        dialog._submit()
        self.assertEqual(adult_mode.status()["state"], "off")
        self.assertIn("18", dialog._message.text())

    def test_mismatched_passwords_do_not_activate(self):
        dialog = self._dialog()
        dialog._age_box.setChecked(True)
        dialog._password.setText("correct horse battery")
        dialog._confirm.setText("something else entirely")
        dialog._submit()
        self.assertEqual(adult_mode.status()["state"], "off")
        self.assertIn("not identical", dialog._message.text())

    def test_activation_shows_the_recovery_key_once_and_needs_acknowledgement(self):
        dialog = self._dialog()
        dialog._age_box.setChecked(True)
        dialog._password.setText("correct horse battery")
        dialog._confirm.setText("correct horse battery")
        dialog._submit()

        self.assertEqual(adult_mode.status()["state"], "unlocked")
        key = dialog.recovery_key()
        self.assertTrue(key)
        self.assertIn(key, dialog._key_label.text())
        self.assertTrue(dialog._key_saved.isVisibleTo(dialog))
        self.assertFalse(dialog._cancel.isEnabled())

        # Closing without the acknowledgement is refused, with a modal warning.
        with patch("gui.adult_mode_dialog.QMessageBox.warning") as warning:
            dialog.reject()
        warning.assert_called_once()
        self.assertFalse(dialog.key_acknowledged())

        dialog._key_saved.setChecked(True)
        dialog._submit()
        self.assertTrue(dialog.key_acknowledged())

    def test_second_open_asks_for_the_password_only(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        dialog = self._dialog()
        self.assertFalse(dialog._age_box.isVisibleTo(dialog))
        self.assertTrue(dialog._confirm.isHidden())
        self.assertIn("locked", dialog._intro.text().lower())

    def test_wrong_password_reports_and_stays_locked(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        dialog = self._dialog()
        dialog._password.setText("wrong password")
        dialog._submit()
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertIn("not correct", dialog._message.text())

    def test_correct_password_unlocks(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        dialog = self._dialog()
        dialog._password.setText("correct horse battery")
        dialog._submit()
        self.assertTrue(adult_mode.is_unlocked())

    def test_the_dialog_never_writes_the_password_anywhere(self):
        dialog = self._dialog()
        dialog._age_box.setChecked(True)
        dialog._password.setText("correct horse battery")
        dialog._confirm.setText("correct horse battery")
        dialog._submit()
        for path in self.root.glob("*"):
            self.assertNotIn(b"correct horse battery", path.read_bytes(), path.name)

    def test_activation_requires_a_real_password(self):
        dialog = self._dialog()
        dialog._age_box.setChecked(True)
        dialog._password.setText("")
        dialog._confirm.setText("")
        dialog._submit()
        self.assertEqual(adult_mode.status()["state"], "off")


if __name__ == "__main__":
    unittest.main()
