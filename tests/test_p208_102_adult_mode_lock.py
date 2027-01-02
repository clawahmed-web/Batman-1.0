"""P208.102: the Adult Fantasy Mode cover and the lock guard."""
import pathlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QWidget

from core import adult_mode
from gui.adult_mode_lock import AdultModeCover, AdultModeLockGuard


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeLockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.window = QWidget()
        self.addCleanup(self.window.deleteLater)
        self.cover = AdultModeCover(self.window)
        self.addCleanup(self.cover.deleteLater)
        self.guard = AdultModeLockGuard(self.window, self.cover)
        self.guard.attach()

    def test_guard_does_nothing_while_the_mode_is_off(self):
        self.window.hide()
        self.assertEqual(adult_mode.status()["state"], "off")
        self.assertTrue(self.cover.isHidden())

    def test_hiding_the_window_locks_an_unlocked_mode_and_shows_the_cover(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.assertTrue(adult_mode.is_unlocked())
        self.window.show()
        self.window.hide()
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertFalse(self.cover.isHidden())

    def test_the_cover_unlocks_with_the_mode_password(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.guard.lock_now()
        self.assertFalse(self.cover.isHidden())
        self.cover._password.setText("correct horse battery")
        self.assertTrue(self.cover.try_unlock())
        self.assertTrue(self.cover.isHidden())
        self.assertTrue(adult_mode.is_unlocked())

    def test_a_wrong_password_keeps_the_cover_up(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.guard.lock_now()
        self.cover._password.setText("wrong password")
        self.assertFalse(self.cover.try_unlock())
        self.assertFalse(self.cover.isHidden())
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertIn("not correct", self.cover._message.text())

    def test_the_cover_swallows_keys_so_nothing_behind_it_reacts(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QKeyEvent

        event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier)
        self.cover.keyPressEvent(event)
        self.assertTrue(event.isAccepted())

    def test_locking_twice_is_harmless(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.guard.lock_now()
        self.guard.lock_now()
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertFalse(self.cover.isHidden())

    def test_the_lock_never_uses_the_inputlock_licence_path(self):
        source = pathlib.Path(__file__).resolve().parents[1] / "app/gui/adult_mode_lock.py"
        text = source.read_text(encoding="utf-8")
        self.assertNotIn("import inputlock", text)
        self.assertNotIn("from core.inputlock", text)
        self.assertNotIn("unlock_with_licence", text)

    def test_deactivated_mode_is_not_locked_or_covered(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.deactivate("correct horse battery")
        self.window.hide()
        self.assertEqual(adult_mode.status()["state"], "off")
        self.assertTrue(self.cover.isHidden())


if __name__ == "__main__":
    unittest.main()
