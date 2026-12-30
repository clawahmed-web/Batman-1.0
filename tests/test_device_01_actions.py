"""The machine: what may be done on it, what has to be agreed, and what never exists.

The loop has to end on a real computer, so this is the layer that stands between a model's
plan and the person's machine:

- an action is one of a short list of kinds, and a kind that was never defined is refused;
- an action says what, where and why before it is allowed;
- a download says its name, size, source and checksum first, and without them it is refused;
- money, messages, accounts and deletion are not permissions to grant - they are words that
  make the action impossible;
- reading runs after one agreement for the session; changing needs its own agreement, and
  only for the exact action that was agreed;
- with no executor nothing runs, and the same decisions come back as a dry run;
- everything is written to the log, including what was refused.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import device_action as device


def action(kind="read_log", what="the last 50 lines of the app log", where="logs/app.log",
           why="to see why the voice failed", detail=None):
    return device.Action(kind=kind, what=what, where=where, why=why, detail=detail or {})


class KindTests(unittest.TestCase):
    def test_a_kind_that_was_never_defined_is_refused(self):
        with self.assertRaises(device.DeviceError) as caught:
            action(kind="format_disk")
        self.assertIn("not a kind", str(caught.exception))

    def test_an_action_has_to_say_what_where_and_why(self):
        for field in ("what", "where", "why"):
            values = {"kind": "read_log", "what": "x", "where": "y", "why": "z"}
            values[field] = "  "
            with self.assertRaises(device.DeviceError):
                device.Action(**values)

    def test_money_messages_accounts_and_deletion_do_not_exist_here(self):
        for what in ("send_message to Sara", "delete the folder", "transfer money",
                     "change the account password"):
            with self.assertRaises(device.DeviceError) as caught:
                action(kind="run_command", what=what, where="somewhere", why="because")
            self.assertIn("not something this app does", str(caught.exception))

    def test_a_download_says_its_name_size_source_and_checksum_first(self):
        with self.assertRaises(device.DeviceError) as caught:
            action(kind="download", what="an installer", where="Downloads")
        self.assertIn("before it starts", str(caught.exception))

    def test_a_download_with_all_of_that_is_allowed(self):
        made = action(kind="download", what="an installer", where="Downloads",
                      detail={"name": "app.exe", "size": 1200,
                              "source": "https://example.test/app.exe",
                              "sha256": "a" * 64})
        self.assertEqual(made.detail["name"], "app.exe")


class AgreementTests(unittest.TestCase):
    def test_reading_needs_one_agreement_for_the_session(self):
        machine = device.Machine()
        allowed, reason = machine.allowed(action())
        self.assertFalse(allowed)
        self.assertIn("not agreed", reason)
        machine.agree_to_session()
        self.assertTrue(machine.allowed(action())[0])

    def test_changing_needs_its_own_agreement_each_time(self):
        machine = device.Machine()
        machine.agree_to_session()
        command = action(kind="run_command", what="run the test suite",
                         where="the project folder", why="to see if the fix works")
        self.assertFalse(machine.allowed(command)[0])
        machine.agree(command)
        self.assertTrue(machine.allowed(command)[0])

    def test_agreeing_to_one_action_does_not_agree_to_another(self):
        machine = device.Machine()
        first = action(kind="run_command", what="run the tests", where="repo", why="check")
        second = action(kind="run_command", what="install the update", where="repo", why="update")
        machine.agree(first)
        self.assertFalse(machine.allowed(second)[0])

    def test_reading_is_not_agreed_to_by_agreeing_to_a_change(self):
        machine = device.Machine()
        machine.agree(action(kind="run_command", what="run the tests", where="repo", why="check"))
        self.assertFalse(machine.allowed(action())[0])


class DoingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / "device.jsonl"

    def test_with_no_executor_nothing_runs_and_the_decision_comes_back(self):
        machine = device.Machine(log_path=self.log)
        machine.agree_to_session()
        entry = machine.do(action(), dry_run=False)
        self.assertFalse(entry["ran"])
        self.assertIn("would", entry)
        self.assertIn("read_log", entry["would"])

    def test_an_action_that_was_not_agreed_does_not_run_even_with_an_executor(self):
        ran = []
        machine = device.Machine(log_path=self.log, executor=lambda item: ran.append(item) or "ok")
        entry = machine.do(action(kind="run_command", what="run the tests",
                                  where="repo", why="check"), dry_run=False)
        self.assertFalse(entry["ran"])
        self.assertEqual(ran, [])

    def test_an_agreed_action_runs_and_its_result_is_recorded(self):
        machine = device.Machine(log_path=self.log, executor=lambda item: "the log says: no mic")
        machine.agree_to_session()
        entry = machine.do(action(), dry_run=False)
        self.assertTrue(entry["ran"])
        self.assertIn("no mic", entry["result"])

    def test_an_executor_that_fails_is_recorded_as_an_error_not_a_crash(self):
        def boom(item):
            raise OSError("the file is not there")

        machine = device.Machine(log_path=self.log, executor=boom)
        machine.agree_to_session()
        entry = machine.do(action(), dry_run=False)
        self.assertFalse(entry["ran"])
        self.assertIn("not there", entry["error"])

    def test_everything_is_written_to_the_log_including_what_was_refused(self):
        machine = device.Machine(log_path=self.log)
        machine.do(action())  # refused: no session agreement
        machine.agree_to_session()
        machine.do(action())
        rows = device.history(self.log)
        self.assertEqual(len(rows), 2)
        self.assertFalse(rows[0]["allowed"])
        self.assertTrue(rows[1]["allowed"])
        self.assertTrue(rows[1]["at"])

    def test_the_log_is_append_only(self):
        machine = device.Machine(log_path=self.log)
        machine.agree_to_session()
        machine.do(action())
        first = self.log.read_text(encoding="utf-8")
        machine.do(action())
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith(first))

    def test_the_question_a_person_is_asked_says_what_where_and_why(self):
        said = device.describe(action())
        self.assertIn("read_log", said)
        self.assertIn("logs/app.log", said)
        self.assertIn("because", said)


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / "device.jsonl"

    def test_agreeing_on_the_screen_allows_that_action_and_is_recorded(self):
        machine = device.Machine(log_path=self.log)
        command = action(kind="run_command", what="run the tests", where="repo", why="check")
        record = machine.decide(command, "approve")
        self.assertEqual(record["decision"], "approve")
        self.assertTrue(machine.allowed(command)[0])
        self.assertEqual(device.history(self.log)[0]["decision"], "approve")

    def test_refusing_leaves_the_action_impossible(self):
        machine = device.Machine(log_path=self.log)
        command = action(kind="run_command", what="run the tests", where="repo", why="check")
        machine.decide(command, "reject")
        self.assertFalse(machine.allowed(command)[0])

    def test_stopping_marks_the_whole_loop_stopped(self):
        machine = device.Machine(log_path=self.log)
        command = action(kind="run_command", what="run the tests", where="repo", why="check")
        machine.decide(command, "stop")
        self.assertTrue(machine.stopped)
        self.assertFalse(machine.allowed(command)[0])

    def test_an_answer_that_is_not_one_of_the_three_is_refused(self):
        with self.assertRaises(device.DeviceError):
            device.Machine().decide(action(), "yes please")


if __name__ == "__main__":
    unittest.main()
