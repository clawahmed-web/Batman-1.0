"""Self-development: the engine writes a patch on a branch, and the tests decide.

Stages three and four: apply, test, keep or throw away, and log it. The things that must
never happen are the ones these hold:

- it refuses to start on a tree with changes in it, because then it cannot undo;
- it writes only the files the plan named, and refuses a file that is not in the plan;
- it never touches the files that carry money, messages, accounts, secrets or deletion;
- it works on its own branch and never on the one it started from;
- a green run keeps the branch; a red run puts the tree back and throws the branch away;
- a run where no test ran is a failure, not a pass;
- every attempt is appended to the log, and the log is never rewritten.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from core import dev_apply as dev
from core import dev_engine as engine

PYPROJECT = """import unittest
"""

GOOD_TEST = """import unittest


class T(unittest.TestCase):
    def test_it_adds(self):
        self.assertEqual(1 + 1, 2)
"""

BAD_TEST = """import unittest


class T(unittest.TestCase):
    def test_it_adds(self):
        self.assertEqual(1 + 1, 3)
"""

EMPTY_TEST = """import unittest
"""


def git(repo, *args):
    done = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
    if done.returncode != 0:
        raise AssertionError((done.stdout or "") + (done.stderr or ""))
    return done.stdout


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        (self.repo / "tests").mkdir(parents=True)
        (self.repo / "app" / "core").mkdir(parents=True)
        (self.repo / "app" / "core" / "thing.py").write_text("X = 1\n", encoding="utf-8")
        (self.repo / "tests" / "test_thing.py").write_text(GOOD_TEST, encoding="utf-8")
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "engine@example.test")
        git(self.repo, "config", "user.name", "engine")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base")
        git(self.repo, "branch", "-M", "work")
        self.log = Path(self.temp.name) / "attempts.jsonl"
        self.command = ["python3", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"]

    def plan(self, files, branch="engine/tidy"):
        return engine.plan_patch("tidy the thing", branch, files)

    def changes(self, text="X = 2\n"):
        return {"app/core/thing.py": text}

    def write_test(self, text):
        (self.repo / "tests" / "test_thing.py").write_text(text, encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "change the test")


class GuardTests(Base):
    def test_it_refuses_to_start_on_a_tree_with_changes_in_it(self):
        (self.repo / "app" / "core" / "thing.py").write_text("X = 9\n", encoding="utf-8")
        with self.assertRaises(dev.ApplyError) as caught:
            dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]),
                               self.changes(), test_command=self.command, log_path=self.log)
        self.assertIn("clean tree", str(caught.exception))

    def test_it_refuses_a_file_the_plan_did_not_name(self):
        with self.assertRaises(dev.ApplyError) as caught:
            dev.apply_and_test(self.repo, self.plan(["app/core/other.py"]),
                               self.changes(), test_command=self.command, log_path=self.log)
        self.assertIn("not in the plan", str(caught.exception))

    def test_it_never_touches_a_file_that_carries_money_or_messages(self):
        for path in ("app/core/payments.py", "app/actions/send_message.py",
                     "app/core/secrets_store.py"):
            with self.assertRaises(dev.ApplyError) as caught:
                dev.apply_and_test(self.repo, self.plan([path]), {path: "X = 1\n"},
                                   test_command=self.command, log_path=self.log)
            self.assertIn("never touches", str(caught.exception))

    def test_it_never_works_on_the_branch_it_started_from(self):
        with self.assertRaises(dev.ApplyError) as caught:
            dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"], branch="work"),
                               self.changes(), test_command=self.command, log_path=self.log)
        self.assertIn("already on", str(caught.exception))

    def test_it_refuses_a_branch_name_that_is_taken(self):
        git(self.repo, "branch", "engine/tidy")
        with self.assertRaises(dev.ApplyError) as caught:
            dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]),
                               self.changes(), test_command=self.command, log_path=self.log)
        self.assertIn("already exists", str(caught.exception))

    def test_it_refuses_a_folder_that_is_not_a_repository(self):
        plain = Path(self.temp.name) / "plain"
        plain.mkdir()
        with self.assertRaises(dev.ApplyError):
            dev.apply_and_test(plain, self.plan(["app/core/thing.py"]), self.changes(),
                               test_command=self.command, log_path=self.log)


class OutcomeTests(Base):
    def test_a_green_patch_keeps_its_branch(self):
        attempt = dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]),
                                     self.changes(), test_command=self.command,
                                     log_path=self.log)
        self.assertEqual(attempt.outcome, dev.GREEN)
        self.assertGreaterEqual(attempt.tests_ran, 1)
        branches = git(self.repo, "branch", "--list")
        self.assertIn("engine/tidy", branches)
        # The work is on its branch, and the person is left on the branch they were on.
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").strip(), "work")
        self.assertIn("X = 2", git(self.repo, "show", "engine/tidy:app/core/thing.py"))
        self.assertEqual((self.repo / "app" / "core" / "thing.py").read_text(), "X = 1\n")

    def test_a_red_patch_puts_the_tree_back_and_throws_the_branch_away(self):
        self.write_test(BAD_TEST)
        attempt = dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]),
                                     self.changes(), test_command=self.command,
                                     log_path=self.log)
        self.assertEqual(attempt.outcome, dev.RED)
        self.assertTrue(attempt.failed_tests)
        self.assertIn("test_it_adds", " ".join(attempt.failed_tests))
        self.assertNotIn("engine/tidy", git(self.repo, "branch", "--list"))
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").strip(), "work")
        self.assertEqual((self.repo / "app" / "core" / "thing.py").read_text(), "X = 1\n")

    def test_a_run_where_no_test_ran_is_a_failure_not_a_pass(self):
        self.write_test(EMPTY_TEST)
        attempt = dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]),
                                     self.changes(), test_command=self.command,
                                     log_path=self.log)
        self.assertEqual(attempt.outcome, dev.RED)
        self.assertIn("no tests ran", attempt.note)

    def test_the_test_output_is_read_not_assumed(self):
        self.write_test(BAD_TEST)
        result = dev.run_tests(self.repo, self.command)
        self.assertFalse(result["ok"])
        self.assertGreaterEqual(result["tests_ran"], 1)

    def test_a_test_command_that_never_returns_is_a_failure(self):
        attempt = dev.apply_and_test(
            self.repo, self.plan(["app/core/thing.py"]), self.changes(),
            test_command=["python3", "-c", "import time; time.sleep(30)"],
            log_path=self.log, timeout=2)
        self.assertEqual(attempt.outcome, dev.RED)
        self.assertIn("did not finish", attempt.note)


class LogTests(Base):
    def test_every_attempt_is_appended_and_nothing_is_rewritten(self):
        dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]), self.changes(),
                           test_command=self.command, log_path=self.log, attempt_id="a1")
        first = self.log.read_text(encoding="utf-8")
        self.write_test(BAD_TEST)
        # The first branch is still there, which is right: a green branch is kept.
        dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"], branch="engine/second"),
                           self.changes(), test_command=self.command, log_path=self.log,
                           attempt_id="a2")
        second = self.log.read_text(encoding="utf-8")
        self.assertTrue(second.startswith(first))
        rows = dev.attempts(self.log)
        self.assertEqual([row["attempt"] for row in rows], ["a1", "a2"])
        self.assertEqual(dev.summary(self.log), {"attempts": 2, "green": 1, "red": 1})

    def test_the_log_says_what_it_tried_and_when(self):
        dev.apply_and_test(self.repo, self.plan(["app/core/thing.py"]), self.changes(),
                           test_command=self.command, log_path=self.log, attempt_id="a1")
        row = dev.attempts(self.log)[0]
        self.assertEqual(row["files"], ["app/core/thing.py"])
        self.assertEqual(row["title"], "tidy the thing")
        self.assertTrue(row["at"])

    def test_a_log_that_does_not_exist_yet_is_an_empty_history(self):
        self.assertEqual(dev.attempts(Path(self.temp.name) / "nothing.jsonl"), [])


if __name__ == "__main__":
    unittest.main()
