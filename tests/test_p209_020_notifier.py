"""Notices go through the policy: shown now, or held until quiet hours end, and never dropped.

core.notification_policy decided whether a notice may be shown and nothing delivered it, so quiet
hours were a rule with no effect. This suite holds the delivery, and the three things it must not
do: drop a held notice, invent a channel, or read the wall clock by itself.
"""
from __future__ import annotations

import importlib.util
import unittest
from datetime import datetime

from core import desktop_notify
from core import notification_policy as policy
from core.notifier import Notifier

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; notifier-01 installs it")

#: 14:00 - outside the default quiet window.
AFTERNOON = datetime(2027, 1, 1, 14, 0)
#: 23:30 - inside the default quiet window.
NIGHT = datetime(2027, 1, 1, 23, 30)


class DeliveryTests(unittest.TestCase):
    """The queue, the clock and the sinks, with a clock the test owns."""

    def notifier(self, now=AFTERNOON, sinks=None):
        self.sent = []
        clock = {"now": now}
        notifier = Notifier(sinks if sinks is not None else
                            {"in_app": self.sent.append}, now=lambda: clock["now"])
        return notifier, clock

    def test_a_normal_notice_in_the_afternoon_is_shown_now(self):
        notifier, _clock = self.notifier()
        decision = notifier.notify("the backup finished")
        self.assertTrue(decision["deliver"])
        self.assertEqual(self.sent, ["the backup finished"])

    def test_a_normal_notice_at_night_is_held_and_says_until_when(self):
        notifier, _clock = self.notifier(NIGHT)
        decision = notifier.notify("the backup finished")
        self.assertFalse(decision["deliver"])
        self.assertEqual(self.sent, [])
        self.assertEqual(len(notifier.held()), 1)
        self.assertIn("held", decision["reason"])

    def test_urgent_goes_through_at_night(self):
        notifier, _clock = self.notifier(NIGHT)
        notifier.notify("the disk is full", priority=policy.URGENT)
        self.assertEqual(self.sent, ["the disk is full"])

    def test_a_held_notice_goes_out_when_its_time_comes_and_is_not_dropped(self):
        notifier, clock = self.notifier(NIGHT)
        notifier.notify("the backup finished")
        self.assertEqual(notifier.release(), [])
        clock["now"] = datetime(2027, 1, 2, 7, 1)
        sent = notifier.release()
        self.assertEqual(len(sent), 1)
        self.assertEqual(self.sent, ["the backup finished"])
        self.assertEqual(notifier.held(), [])

    def test_a_channel_with_no_sink_is_named_instead_of_silently_skipped(self):
        sent = []
        notifier, _clock = self.notifier(sinks={"in_app": sent.append})
        decision = notifier.notify("the phone is connected", priority=policy.URGENT)
        self.assertIn("in_app", decision["delivered_on"])
        self.assertIn("desktop", decision["missing"])

    def test_a_sink_that_raises_does_not_stop_the_others(self):
        def broken(_text):
            raise RuntimeError("the log is gone")

        sent = []
        notifier, _clock = self.notifier(sinks={"desktop": broken, "in_app": sent.append})
        decision = notifier.notify("something happened", priority=policy.URGENT)
        self.assertEqual(sent, ["something happened"])
        self.assertIn("desktop", [row["channel"] for row in decision["failed"]])
        self.assertNotIn("desktop", decision["missing"])
        self.assertIn("the log is gone", decision["failed"][0]["reason"])

    def test_an_unknown_priority_is_refused_rather_than_delivered(self):
        notifier, _clock = self.notifier()
        with self.assertRaises(policy.NotificationPolicyError):
            notifier.notify("x", priority="shouty")

    def test_the_held_list_is_a_copy(self):
        notifier, _clock = self.notifier(NIGHT)
        notifier.notify("held one")
        notifier.held().clear()
        self.assertEqual(len(notifier.held()), 1)


class DesktopSinkTests(unittest.TestCase):
    """The desktop channel answers for itself, and never claims a notice it did not show."""

    def test_an_empty_notice_is_not_shown_and_says_why(self):
        result = desktop_notify.show("   ")
        self.assertFalse(result["shown"])
        self.assertIn("nothing", result["reason"])

    def test_availability_comes_back_with_either_a_backend_or_a_reason(self):
        ok, detail = desktop_notify.available()
        self.assertIsInstance(ok, bool)
        self.assertTrue(detail)

    def test_a_machine_with_no_backend_reports_failure_rather_than_pretending(self):
        import unittest.mock as mock

        with mock.patch.object(desktop_notify, "_BACKENDS", ()):
            result = desktop_notify.show("the backup finished")
            self.assertFalse(result["shown"])
            self.assertIn("no backend", result["reason"])
            self.assertFalse(desktop_notify.available()[0])

    def test_a_backend_that_works_says_which_one_it_was(self):
        import unittest.mock as mock

        sent = []
        with mock.patch.object(desktop_notify, "_BACKENDS",
                               (("test", lambda: (lambda title, text: sent.append((title, text)))),)):
            result = desktop_notify.show("the backup finished")
            self.assertTrue(result["shown"])
            self.assertEqual(result["backend"], "test")
            self.assertEqual(sent, [(desktop_notify.APP_TITLE, "the backup finished")])

    def test_a_backend_that_raises_falls_through_to_the_next_one(self):
        import unittest.mock as mock

        def broken():
            raise ImportError("no plyer here")

        sent = []
        with mock.patch.object(desktop_notify, "_BACKENDS",
                               (("broken", broken),
                                ("good", lambda: (lambda title, text: sent.append(text))))):
            result = desktop_notify.show("a notice")
            self.assertTrue(result["shown"])
            self.assertEqual(result["backend"], "good")


@NEEDS_QT
class WiringTests(unittest.TestCase):
    """The window owns a notifier, and the clock that releases it."""

    def test_the_window_delivers_notices_through_the_policy(self):
        from gui import window

        self.assertTrue(callable(getattr(window.MainWindow, "notify_system", None)))

    def test_the_clock_tick_releases_what_was_held(self):
        import inspect

        from gui import window

        source = inspect.getsource(window.MainWindow._tick_clock)
        self.assertIn("release", source)


if __name__ == "__main__":
    unittest.main()
