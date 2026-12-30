"""Autonomy: suggest, ask, or just do it - and never the third for something that changes.

The matrix asks for three degrees. The one that has to be impossible to get wrong is
"do it without asking", so most of these hold the limits around it:

- everything starts at suggest and the assistant does not move itself up;
- a level is granted per task, not for everything at once;
- going automatic needs the person's agreement, every time;
- a task that changes, removes, sends or spends is never automatic, whoever asks;
- suggest proposes, ask waits for a yes, do-it runs and records that it did.
"""
import unittest

from core import autonomy as au


class LevelTests(unittest.TestCase):
    def test_everything_starts_at_suggest(self):
        self.assertEqual(au.Autonomy().level_for("weather_report"), au.SUGGEST)

    def test_a_level_is_granted_for_one_task_and_not_for_the_rest(self):
        rules = au.Autonomy()
        rules.set_level("weather_report", au.CONFIRM)
        self.assertEqual(rules.level_for("weather_report"), au.CONFIRM)
        self.assertEqual(rules.level_for("read_files"), au.SUGGEST)

    def test_going_automatic_needs_the_person_to_agree(self):
        with self.assertRaises(au.AutonomyError) as caught:
            au.Autonomy().set_level("weather_report", au.AUTO)
        self.assertIn("agree", str(caught.exception))

    def test_going_automatic_with_agreement_is_allowed_for_a_harmless_task(self):
        rules = au.Autonomy()
        rules.set_level("weather_report", au.AUTO, agreed_by_person=True)
        self.assertEqual(rules.level_for("weather_report"), au.AUTO)

    def test_a_task_that_changes_something_is_never_automatic(self):
        for task in ("delete_files", "send_message", "transfer_money"):
            with self.assertRaises(au.AutonomyError) as caught:
                au.Autonomy().set_level(task, au.AUTO, agreed_by_person=True)
            self.assertIn("never automatic", str(caught.exception))

    def test_a_level_that_does_not_exist_is_refused(self):
        with self.assertRaises(au.AutonomyError):
            au.Autonomy().set_level("weather_report", "whatever")

    def test_a_task_with_no_name_is_refused(self):
        with self.assertRaises(au.AutonomyError):
            au.Autonomy().level_for("   ")

    def test_the_tasks_at_a_level_can_be_listed(self):
        rules = au.Autonomy()
        rules.set_level("weather_report", au.AUTO, agreed_by_person=True)
        rules.set_level("read_files", au.CONFIRM)
        self.assertEqual(rules.tasks_at(au.AUTO), ["weather_report"])
        self.assertEqual(rules.tasks_at(au.CONFIRM), ["read_files"])


class DecideTests(unittest.TestCase):
    def test_suggest_proposes_and_does_not_run(self):
        decision = au.Autonomy().decide("weather_report")
        self.assertFalse(decision["run"])
        self.assertFalse(decision["ask"])

    def test_ask_waits_for_a_yes(self):
        rules = au.Autonomy()
        rules.set_level("read_files", au.CONFIRM)
        self.assertTrue(rules.decide("read_files")["ask"])
        self.assertFalse(rules.decide("read_files")["run"])
        self.assertTrue(rules.decide("read_files", approved=True)["run"])

    def test_do_it_runs_without_asking(self):
        rules = au.Autonomy()
        rules.set_level("weather_report", au.AUTO, agreed_by_person=True)
        decision = rules.decide("weather_report")
        self.assertTrue(decision["run"])
        self.assertFalse(decision["ask"])

    def test_every_decision_says_why(self):
        for task in ("weather_report", "delete_files"):
            self.assertTrue(au.Autonomy().decide(task)["why"].strip())


class RecordTests(unittest.TestCase):
    def test_what_ran_alone_is_written_down(self):
        rules = au.Autonomy()
        rules.set_level("weather_report", au.AUTO, agreed_by_person=True)
        entry = rules.record("weather_report", "the forecast at 8")
        self.assertEqual(entry["task"], "weather_report")
        self.assertEqual(len(rules.report()), 1)

    def test_a_task_not_allowed_to_run_alone_is_not_recorded_as_if_it_did(self):
        rules = au.Autonomy()
        rules.set_level("read_files", au.CONFIRM)
        with self.assertRaises(au.AutonomyError):
            rules.record("read_files")
        self.assertEqual(rules.report(), [])


if __name__ == "__main__":
    unittest.main()
