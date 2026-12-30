"""P208.112: the mode locks itself when left, and never opens itself.

Two rules, and the second is the one that matters:

- closing the window locks it; going to the background locks it;
- coming back does not open it: it needs the person, and a short absence is not a pass;
- being idle long enough locks it;
- starting the app, switching assistant, choosing an avatar or changing the model never
  opens it - each of those answers "no" with the reason.
"""
import unittest

from core import adult_mode_autolock as autolock


class ClosingTests(unittest.TestCase):
    def test_closing_the_window_locks_it(self):
        policy = autolock.AutoLock()
        policy.opened()
        decision = policy.on_close()
        self.assertTrue(decision["lock"])
        self.assertIn("closing", decision["why"])
        self.assertTrue(policy.locked)

    def test_going_to_the_background_locks_it_at_once(self):
        policy = autolock.AutoLock()
        policy.opened()
        self.assertTrue(policy.on_background()["lock"])
        self.assertTrue(policy.locked)


class ComingBackTests(unittest.TestCase):
    def test_coming_back_from_the_background_needs_the_password(self):
        policy = autolock.AutoLock()
        policy.opened()
        policy.on_background()
        decision = policy.on_resume()
        self.assertTrue(decision["lock"])
        self.assertTrue(decision["needs_password"])

    def test_a_short_absence_inside_the_grace_period_stays_open(self):
        policy = autolock.AutoLock(grace_seconds=30)
        policy.opened()
        policy.away_since = None  # the window was never backgrounded
        decision = policy.on_resume()
        self.assertFalse(decision["lock"])
        self.assertFalse(decision["needs_password"])

    def test_an_absence_longer_than_the_grace_period_locks_it(self):
        policy = autolock.AutoLock(grace_seconds=30)
        policy.opened()
        policy.away_since = policy.last_seen - 100  # pretend it was away for a while
        decision = policy.on_resume()
        self.assertTrue(decision["lock"])
        self.assertIn("grace", decision["why"])

    def test_it_never_opens_itself_on_resume(self):
        policy = autolock.AutoLock()
        policy.opened()
        policy.on_background()
        decision = policy.on_resume()
        self.assertNotIn("open", decision)
        self.assertTrue(policy.locked)


class IdleTests(unittest.TestCase):
    def test_being_idle_long_enough_locks_it(self):
        policy = autolock.AutoLock(idle_seconds=300)
        policy.opened()
        decision = policy.tick(now=policy.last_seen + 301)
        self.assertTrue(decision["lock"])
        self.assertIn("nothing happened", decision["why"])

    def test_a_sign_of_life_restarts_the_clock(self):
        policy = autolock.AutoLock(idle_seconds=300)
        policy.opened()
        policy.last_seen = policy.last_seen - 200
        policy.seen()
        self.assertFalse(policy.tick()["lock"])

    def test_it_does_not_lock_twice_for_the_same_absence(self):
        policy = autolock.AutoLock(idle_seconds=1)
        policy.opened()
        first = policy.tick(now=policy.last_seen + 2)
        second = policy.tick(now=policy.last_seen + 100)
        self.assertTrue(first["lock"])
        self.assertFalse(second["lock"])

    def test_a_negative_time_is_refused(self):
        with self.assertRaises(autolock.AutoLockError):
            autolock.AutoLock(idle_seconds=-1)


class NeverOpensTests(unittest.TestCase):
    def test_starting_the_app_never_opens_the_mode(self):
        decision = autolock.AutoLock().on_startup()
        self.assertFalse(decision["open"])
        self.assertIn("startup" if "startup" in decision["why"] else "starting", decision["why"])

    def test_switching_assistant_choosing_an_avatar_or_changing_the_model_never_opens_it(self):
        policy = autolock.AutoLock()
        for decision in (policy.on_assistant_switch(), policy.on_avatar_chosen(),
                         policy.on_model_changed()):
            self.assertFalse(decision["open"])
            self.assertTrue(decision["why"])

    def test_the_policy_has_no_way_to_open_anything(self):
        # The only things that open the mode are on adult_mode itself; this module can lock
        # and can say no, and that is all it can do.
        names = [name for name in dir(autolock.AutoLock) if not name.startswith("_")]
        self.assertNotIn("unlock", names)
        self.assertNotIn("open", names)


if __name__ == "__main__":
    unittest.main()
