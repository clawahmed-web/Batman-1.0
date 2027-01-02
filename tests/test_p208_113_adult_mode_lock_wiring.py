"""P208.113: the guard uses the policy, so being idle locks the mode for real.

The policy decides; the guard acts. These hold the join between them:

- the guard asks the policy on its own timer, and locks when the policy says so;
- a sign of life on the window restarts the idle clock;
- a guard with no policy still locks on the window events, exactly as before.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QWidget

from core import adult_mode
from core import adult_mode_autolock as autolock
from gui.adult_mode_lock import AdultModeLockGuard

PASSWORD = "correct horse battery"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class GuardTests(unittest.TestCase):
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

    def unlocked(self):
        adult_mode.activate(PASSWORD, confirm_adult=True)

    def test_an_idle_policy_locks_the_mode_through_the_guard(self):
        self.unlocked()
        policy = autolock.AutoLock(idle_seconds=0)
        policy.opened()
        guard = AdultModeLockGuard(self.window, policy=policy)
        self.addCleanup(guard.detach)
        guard.attach()
        self.assertTrue(guard.check_idle())
        self.assertEqual(adult_mode.status()["state"], adult_mode.STATE_LOCKED)

    def test_a_sign_of_life_on_the_window_restarts_the_idle_clock(self):
        self.unlocked()
        policy = autolock.AutoLock(idle_seconds=300)
        policy.opened()
        policy.last_seen = policy.last_seen - 400
        guard = AdultModeLockGuard(self.window, policy=policy)
        self.addCleanup(guard.detach)
        guard.attach()
        guard.eventFilter(self.window, QEvent(QEvent.Type.MouseButtonPress))
        self.assertFalse(guard.check_idle())

    def test_a_guard_with_no_policy_still_locks_on_a_window_event(self):
        self.unlocked()
        guard = AdultModeLockGuard(self.window)
        self.addCleanup(guard.detach)
        guard.attach()
        guard.eventFilter(self.window, QEvent(QEvent.Type.Hide))
        self.assertEqual(adult_mode.status()["state"], adult_mode.STATE_LOCKED)

    def test_the_guard_never_opens_the_mode(self):
        self.unlocked()
        policy = autolock.AutoLock()
        guard = AdultModeLockGuard(self.window, policy=policy)
        self.addCleanup(guard.detach)
        guard.attach()
        guard.check_idle()
        names = [name for name in dir(guard) if not name.startswith("_")]
        self.assertNotIn("unlock", names)
        self.assertNotIn("open_mode", names)


if __name__ == "__main__":
    unittest.main()
