"""Notifications: priority, quiet hours and channels, with nothing dropped.

The matrix asks for those three and there was no code for any of them. The failure
mode of a notification system is either waking someone at 3am or losing the message,
so this test holds both edges.

- four priorities, and anything else is refused rather than treated as normal;
- a quiet window that crosses midnight is read correctly, and one that cannot be read
  is refused;
- urgent goes through at any hour;
- high is held in quiet hours unless the user allowed it through;
- normal and low are held, and the answer says when they will be delivered;
- channels follow priority: urgent everywhere, low only in the app.
"""
import unittest
from datetime import datetime, timezone, timedelta

from core import notification_policy as policy

CAIRO = timezone(timedelta(hours=2))


def at(hour, minute=0, day=30):
    return datetime(2026, 12, day, hour, minute, tzinfo=CAIRO)


class WindowTests(unittest.TestCase):
    def test_a_window_that_crosses_midnight_is_read_correctly(self):
        self.assertTrue(policy.in_quiet_hours(at(23, 30)))
        self.assertTrue(policy.in_quiet_hours(at(2, 0)))
        self.assertTrue(policy.in_quiet_hours(at(6, 59)))
        self.assertFalse(policy.in_quiet_hours(at(7, 0)))
        self.assertFalse(policy.in_quiet_hours(at(12, 0)))

    def test_a_window_inside_one_day_is_read_correctly(self):
        self.assertTrue(policy.in_quiet_hours(at(13, 0), "12:00-14:00"))
        self.assertFalse(policy.in_quiet_hours(at(11, 59), "12:00-14:00"))

    def test_an_unreadable_window_is_refused(self):
        for bad in ("", "23:00", "23:00-", "bedtime", "25:00-07:00", "23:00-07:00-01:00"):
            with self.subTest(bad=bad):
                with self.assertRaises(policy.NotificationPolicyError):
                    policy.parse_quiet(bad)

    def test_the_window_end_is_the_next_one_after_now(self):
        self.assertEqual(policy.quiet_ends_at(at(23, 30)), at(7, 0, day=31))
        self.assertEqual(policy.quiet_ends_at(at(2, 0)), at(7, 0))


class DecisionTests(unittest.TestCase):
    def test_urgent_is_delivered_at_any_hour_and_on_every_channel(self):
        for hour in (2, 12, 23):
            with self.subTest(hour=hour):
                body = policy.decide(policy.URGENT, now=at(hour, 30))
                self.assertTrue(body["deliver"])
                self.assertEqual(body["channels"], ["in_app", "desktop", "phone"])
                self.assertIsNone(body["hold_until"])

    def test_high_is_held_in_quiet_hours_unless_allowed(self):
        held = policy.decide(policy.HIGH, now=at(2, 0))
        self.assertFalse(held["deliver"])
        self.assertEqual(held["hold_until"], at(7, 0))
        allowed = policy.decide(policy.HIGH, now=at(2, 0), allow_high_in_quiet=True)
        self.assertTrue(allowed["deliver"])
        self.assertEqual(allowed["channels"], ["in_app", "desktop"])

    def test_normal_and_low_are_held_and_say_when(self):
        for level in (policy.NORMAL, policy.LOW):
            with self.subTest(level=level):
                body = policy.decide(level, now=at(23, 30))
                self.assertFalse(body["deliver"])
                self.assertEqual(body["hold_until"], at(7, 0, day=31))
                self.assertIn("held, not dropped", body["reason"])

    def test_outside_quiet_hours_everything_goes(self):
        for level in policy.PRIORITIES:
            with self.subTest(level=level):
                body = policy.decide(level, now=at(12, 0))
                self.assertTrue(body["deliver"])

    def test_low_never_reaches_the_desktop_or_the_phone(self):
        body = policy.decide(policy.LOW, now=at(12, 0))
        self.assertEqual(body["channels"], ["in_app"])

    def test_an_unknown_priority_is_refused(self):
        with self.assertRaises(policy.NotificationPolicyError) as raised:
            policy.decide("emergency", now=at(12, 0))
        self.assertIn("emergency", str(raised.exception))

    def test_describe_says_now_or_held(self):
        self.assertIn("now on", policy.describe(policy.decide(policy.URGENT, now=at(3, 0))))
        self.assertIn("held until", policy.describe(policy.decide(policy.LOW, now=at(3, 0))))


if __name__ == "__main__":
    unittest.main()
