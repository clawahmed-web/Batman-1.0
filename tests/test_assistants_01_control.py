"""Assistants: stop, retry, copy settings, and settle a conflict by name.

The matrix asks for these four per assistant. The ways they go wrong are quiet ones: a
stop that claims to have stopped something already finished, a retry that redoes a turn
that worked, a settings copy that overwrites a choice nobody agreed to.

- stopping a running turn stops it; stopping a finished one says it was already over;
- stopping twice is safe and never restarts anything;
- a retry is only for a failed or stopped turn, and it counts the attempts;
- copying settings never invents a key and never deletes one;
- a differing key stops the copy and is named, and is settled one key at a time;
- copying onto itself, or from an assistant that does not exist, is refused.
"""
import unittest

from core import assistant_control as ac


def state():
    return {"runs": {
        "t1": {"assistant": "alfred", "state": ac.RUNNING, "attempt": 1},
        "t2": {"assistant": "alfred", "state": ac.DONE, "attempt": 1},
        "t3": {"assistant": "alfred", "state": ac.FAILED, "attempt": 2,
               "last_error": "the model went away"},
        "t4": {"assistant": "jarvis", "state": ac.RUNNING, "attempt": 1},
    }}


class StopTests(unittest.TestCase):
    def test_stopping_a_running_turn_stops_it(self):
        s = state()
        result = ac.stop(s, "alfred", "t1")
        self.assertTrue(result["stopped"])
        self.assertEqual(s["runs"]["t1"]["state"], ac.STOPPED)

    def test_stopping_a_finished_turn_says_it_was_already_over(self):
        s = state()
        result = ac.stop(s, "alfred", "t2")
        self.assertFalse(result["stopped"])
        self.assertEqual(result["state"], ac.DONE)
        self.assertEqual(s["runs"]["t2"]["state"], ac.DONE)

    def test_stopping_twice_is_safe(self):
        s = state()
        ac.stop(s, "alfred", "t1")
        again = ac.stop(s, "alfred", "t1")
        self.assertFalse(again["stopped"])
        self.assertEqual(s["runs"]["t1"]["state"], ac.STOPPED)

    def test_a_turn_belonging_to_another_assistant_is_not_touchable(self):
        with self.assertRaises(ac.ControlError):
            ac.stop(state(), "alfred", "t4")


class RetryTests(unittest.TestCase):
    def test_a_failed_turn_can_be_retried_and_the_attempt_is_counted(self):
        s = state()
        result = ac.retry(s, "alfred", "t3")
        self.assertEqual(result["attempt"], 3)
        self.assertEqual(s["runs"]["t3"]["state"], ac.RUNNING)
        self.assertIsNone(s["runs"]["t3"]["last_error"])

    def test_a_stopped_turn_can_be_retried(self):
        s = state()
        ac.stop(s, "alfred", "t1")
        ac.retry(s, "alfred", "t1")
        self.assertEqual(s["runs"]["t1"]["state"], ac.RUNNING)
        self.assertEqual(s["runs"]["t1"]["attempt"], 2)

    def test_a_turn_that_worked_is_not_retried(self):
        with self.assertRaises(ac.ControlError) as caught:
            ac.retry(state(), "alfred", "t2")
        self.assertIn("would redo work", str(caught.exception))

    def test_a_running_turn_is_not_retried(self):
        with self.assertRaises(ac.ControlError) as caught:
            ac.retry(state(), "alfred", "t1")
        self.assertIn("still running", str(caught.exception))

    def test_status_counts_what_the_assistant_is_doing(self):
        self.assertEqual(ac.status(state(), "alfred"),
                         {ac.RUNNING: 1, ac.DONE: 1, ac.FAILED: 1, ac.STOPPED: 0, "total": 3})


class SettingsTests(unittest.TestCase):
    def settings(self):
        return {
            "alfred": {"voice": "british", "language": "ar", "theme": "dark"},
            "jarvis": {"voice": "neutral", "theme": "dark", "speed": 1.2},
        }

    def test_copying_adds_the_keys_the_target_did_not_have(self):
        s = self.settings()
        result = ac.copy_settings(s, "alfred", "jarvis", keys=["language"])
        self.assertEqual(result["copied"], ["language"])
        self.assertEqual(s["jarvis"]["language"], "ar")

    def test_copying_never_deletes_what_the_target_alone_had(self):
        s = self.settings()
        result = ac.copy_settings(s, "alfred", "jarvis", keys=["language"])
        self.assertEqual(s["jarvis"]["speed"], 1.2)
        self.assertIn("speed", result["kept"])

    def test_a_differing_key_stops_the_copy_and_is_named(self):
        s = self.settings()
        with self.assertRaises(ac.ControlError) as caught:
            ac.copy_settings(s, "alfred", "jarvis")
        self.assertIn("voice", str(caught.exception))
        self.assertEqual(s["jarvis"]["voice"], "neutral", "nothing may change on a refusal")

    def test_the_same_value_on_both_sides_is_not_a_conflict(self):
        self.assertEqual(ac.conflicts(self.settings(), "alfred", "jarvis"), ["voice"])

    def test_a_conflict_is_settled_one_key_at_a_time_by_name(self):
        s = self.settings()
        ac.resolve_conflict(s, "alfred", "jarvis", "voice", "source")
        self.assertEqual(s["jarvis"]["voice"], "british")
        self.assertEqual(s["jarvis"]["speed"], 1.2)

    def test_keeping_the_target_side_leaves_the_value_as_it_was(self):
        s = self.settings()
        result = ac.resolve_conflict(s, "alfred", "jarvis", "voice", "target")
        self.assertEqual(result["value"], "neutral")
        self.assertEqual(s["jarvis"]["voice"], "neutral")

    def test_a_conflict_can_only_be_settled_by_picking_a_side(self):
        with self.assertRaises(ac.ControlError):
            ac.resolve_conflict(self.settings(), "alfred", "jarvis", "voice", "whatever")

    def test_a_key_that_is_not_a_conflict_cannot_be_settled(self):
        with self.assertRaises(ac.ControlError) as caught:
            ac.resolve_conflict(self.settings(), "alfred", "jarvis", "speed", "source")
        self.assertIn("not a conflict", str(caught.exception))

    def test_overwrite_is_allowed_only_when_it_is_asked_for(self):
        s = self.settings()
        result = ac.copy_settings(s, "alfred", "jarvis", keys=["voice"], overwrite=True)
        self.assertEqual(result["copied"], ["voice"])
        self.assertEqual(s["jarvis"]["voice"], "british")

    def test_copying_from_a_missing_key_is_refused(self):
        with self.assertRaises(ac.ControlError) as caught:
            ac.copy_settings(self.settings(), "alfred", "jarvis", keys=["nothing"])
        self.assertIn("does not have", str(caught.exception))

    def test_copying_onto_itself_is_refused(self):
        with self.assertRaises(ac.ControlError):
            ac.copy_settings(self.settings(), "alfred", "alfred")

    def test_copying_from_an_assistant_that_does_not_exist_is_refused(self):
        with self.assertRaises(ac.ControlError):
            ac.copy_settings(self.settings(), "edith", "jarvis")


if __name__ == "__main__":
    unittest.main()
