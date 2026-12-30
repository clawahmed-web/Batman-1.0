"""Driving mode: less to read, less to touch, and nothing that changes put through.

The matrix asks for a driving mode on Windows. What makes it safe is what it refuses and
what it puts off:

- a task that needs typing is refused while driving, with the reason;
- a task that changes something is not refused - it waits, and comes back when the person
  stops;
- everything else still works, so driving mode is not a lock;
- only high-priority notices are shown while driving; the rest wait;
- the screen it describes has targets you can hit without looking, short lists, and at
  most two choices;
- nothing turns on or off by itself.
"""
import unittest

from core import drive_mode as dm


def driving():
    mode = dm.DriveMode()
    mode.engage()
    return mode


class EngageTests(unittest.TestCase):
    def test_driving_mode_is_off_until_the_person_says_so(self):
        mode = dm.DriveMode()
        self.assertFalse(mode.driving)
        self.assertEqual(mode.state, dm.OFF)

    def test_engaging_twice_does_not_restart_anything(self):
        mode = dm.DriveMode()
        self.assertTrue(mode.engage()["changed"])
        self.assertFalse(mode.engage()["changed"])

    def test_stopping_hands_back_what_was_put_off(self):
        mode = driving()
        mode.submit("send_message", "tell Sara I am on my way")
        back = mode.disengage()
        self.assertFalse(mode.driving)
        self.assertEqual([item["task"] for item in back["deferred"]], ["send_message"])

    def test_stopping_when_it_was_not_on_changes_nothing(self):
        back = dm.DriveMode().disengage()
        self.assertFalse(back["changed"])
        self.assertEqual(back["deferred"], [])


class AllowTests(unittest.TestCase):
    def test_everything_is_allowed_when_not_driving(self):
        mode = dm.DriveMode()
        for task in ("type_text", "delete_files", "weather_report"):
            self.assertTrue(mode.allow(task)[0])

    def test_typing_is_refused_while_driving_and_says_why(self):
        mode = driving()
        allowed, reason = mode.allow("type_text")
        self.assertFalse(allowed)
        self.assertIn("driving", reason)

    def test_a_task_that_changes_something_waits_instead_of_running(self):
        mode = driving()
        result = mode.submit("delete_files", "the old export")
        self.assertFalse(result["ran"])
        self.assertTrue(result["deferred"])
        self.assertEqual(len(mode.deferred), 1)

    def test_a_task_that_changes_nothing_still_runs(self):
        mode = driving()
        result = mode.submit("weather_report")
        self.assertTrue(result["ran"])
        self.assertEqual(mode.deferred, [])

    def test_a_refused_task_is_not_also_put_off(self):
        mode = driving()
        result = mode.submit("type_text", "a long message")
        self.assertFalse(result["ran"])
        self.assertFalse(result["deferred"])
        self.assertEqual(mode.deferred, [])


class NotificationTests(unittest.TestCase):
    def test_only_the_notices_that_matter_are_shown_while_driving(self):
        mode = driving()
        self.assertFalse(mode.notify("a newsletter")["shown"])
        self.assertTrue(mode.notify("low tyre pressure", priority="high")["shown"])

    def test_held_notices_come_back_when_the_person_stops(self):
        mode = driving()
        mode.notify("a newsletter")
        back = mode.disengage()
        self.assertEqual([item["title"] for item in back["notifications"]], ["a newsletter"])

    def test_notices_are_shown_as_usual_when_not_driving(self):
        self.assertTrue(dm.DriveMode().notify("anything")["shown"])


class ScreenTests(unittest.TestCase):
    def test_the_screen_gets_bigger_targets_and_shorter_lists(self):
        normal = dm.DriveMode().screen()
        while_driving = driving().screen()
        self.assertGreater(while_driving["min_target_px"], normal["min_target_px"])
        self.assertLess(while_driving["max_list_items"], normal["max_list_items"])
        self.assertLessEqual(while_driving["max_question_choices"], 2)

    def test_a_long_question_is_cut_down_to_two_choices(self):
        mode = driving()
        self.assertEqual(len(mode.question(["yes", "no", "later", "ask me again"])), 2)

    def test_a_question_is_left_alone_when_not_driving(self):
        self.assertEqual(dm.DriveMode().question(["a", "b", "c", "d"]), ["a", "b", "c", "d"])

    def test_the_screen_says_how_much_is_waiting(self):
        mode = driving()
        mode.submit("send_message", "one")
        mode.submit("send_email", "two")
        self.assertEqual(mode.screen()["waiting"], 2)


if __name__ == "__main__":
    unittest.main()
