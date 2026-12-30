"""The loop: problem, proposal, agreement, branch, tests, and the word it ends on.

The order is the whole safety property, so these hold the order:

- a model that is not sure ends the loop before anything is written or agreed;
- without the agreement the machine action needs, the loop stops and asks;
- a dry run goes to the last step and changes nothing - no branch, no file;
- a real run applies on its own branch and keeps it when the tests pass;
- a real run whose tests fail puts the tree back and throws the branch away;
- every ending is written to the log with the steps that led to it.
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from core import dev_loop, device_action

GOOD = """import unittest


class T(unittest.TestCase):
    def test_it_adds(self):
        self.assertEqual(1 + 1, 2)
"""

FILE = """def greet(name):
    return "hello " + name
"""


def git(repo, *args):
    done = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
    if done.returncode != 0:
        raise AssertionError((done.stdout or "") + (done.stderr or ""))
    return done.stdout


def answer(confidence=0.9, changes=None):
    return json.dumps({
        "confident": True, "confidence": confidence,
        "reason": "the greeting ignores an empty name",
        "changes": changes or [{"path": "app/core/greeting.py",
                                "find": 'return "hello " + name',
                                "replace": 'return "hello " + (name or "you")'}],
    })


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        (self.repo / "tests").mkdir(parents=True)
        (self.repo / "app" / "core").mkdir(parents=True)
        (self.repo / "app" / "core" / "greeting.py").write_text(FILE, encoding="utf-8")
        (self.repo / "tests" / "test_greeting.py").write_text(GOOD, encoding="utf-8")
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "engine@example.test")
        git(self.repo, "config", "user.name", "engine")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base")
        git(self.repo, "branch", "-M", "work")
        self.log = Path(self.temp.name) / "loop.jsonl"
        self.device_log = Path(self.temp.name) / "device.jsonl"
        self.command = ["python3", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"]
        self.files = {"app/core/greeting.py": FILE}

    def run_loop(self, ask, machine, dry_run=True, branch="engine/greeting"):
        return dev_loop.run_loop("empty names break the greeting", files=self.files, ask=ask,
                                 branch=branch, machine=machine, repo=self.repo,
                                 test_command=self.command, log_path=self.log,
                                 dry_run=dry_run)

    def agreed(self):
        machine = device_action.Machine(log_path=self.device_log)
        machine.agree_to_session()
        return machine


class OrderTests(Base):
    def test_a_model_that_is_not_sure_ends_the_loop_before_anything_happens(self):
        unsure = json.dumps({"confident": False, "confidence": 0.2,
                             "reason": "the fix needs a decision", "changes": []})
        result = self.run_loop(lambda prompt: unsure, self.agreed(), dry_run=False)
        self.assertEqual(result["outcome"], dev_loop.NOT_SURE)
        self.assertIn("needs a decision", result["reason"])
        self.assertNotIn("engine/greeting", git(self.repo, "branch", "--list"))
        self.assertEqual((self.repo / "app" / "core" / "greeting.py").read_text(), FILE)

    def test_without_the_agreement_the_loop_stops_and_asks(self):
        result = self.run_loop(lambda prompt: answer(), device_action.Machine(), dry_run=False)
        self.assertEqual(result["outcome"], dev_loop.NEEDS_AGREEMENT)
        self.assertIn("run_tests", result["question"])
        self.assertNotIn("engine/greeting", git(self.repo, "branch", "--list"))

    def test_a_dry_run_goes_to_the_end_and_changes_nothing(self):
        result = self.run_loop(lambda prompt: answer(), self.agreed(), dry_run=True)
        self.assertEqual(result["outcome"], dev_loop.GREEN)
        self.assertTrue(result["dry_run"])
        self.assertNotIn("engine/greeting", git(self.repo, "branch", "--list"))
        self.assertEqual((self.repo / "app" / "core" / "greeting.py").read_text(), FILE)
        self.assertIn("would write", json.dumps(result["steps"], ensure_ascii=False))


class RealRunTests(Base):
    def test_a_green_run_keeps_its_branch(self):
        result = self.run_loop(lambda prompt: answer(), self.agreed(), dry_run=False)
        self.assertEqual(result["outcome"], dev_loop.GREEN)
        self.assertIn("engine/greeting", git(self.repo, "branch", "--list"))
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").strip(), "work")

    def test_a_red_run_puts_the_tree_back(self):
        failing = """import unittest


class T(unittest.TestCase):
    def test_it_adds(self):
        self.assertEqual(1 + 1, 3)
"""
        (self.repo / "tests" / "test_greeting.py").write_text(failing, encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "a failing test")
        result = self.run_loop(lambda prompt: answer(), self.agreed(), dry_run=False)
        self.assertEqual(result["outcome"], dev_loop.RED)
        self.assertNotIn("engine/greeting", git(self.repo, "branch", "--list"))
        self.assertEqual((self.repo / "app" / "core" / "greeting.py").read_text(), FILE)


class LogTests(Base):
    def test_every_ending_is_written_with_the_steps_that_led_to_it(self):
        self.run_loop(lambda prompt: answer(), self.agreed(), dry_run=True)
        rows = dev_loop.history(self.log)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["outcome"], dev_loop.GREEN)
        names = [item["step"] for item in rows[0]["steps"]]
        self.assertEqual(names[0], "propose")
        self.assertIn("agree", names)

    def test_the_log_is_append_only(self):
        self.run_loop(lambda prompt: answer(), self.agreed(), dry_run=True)
        first = self.log.read_text(encoding="utf-8")
        self.run_loop(lambda prompt: answer(), self.agreed(), dry_run=True, branch="engine/two")
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith(first))
        self.assertEqual(len(dev_loop.history(self.log)), 2)

    def test_a_not_sure_ending_is_logged_too(self):
        unsure = json.dumps({"confident": False, "confidence": 0.1, "reason": "no",
                             "changes": []})
        self.run_loop(lambda prompt: unsure, self.agreed())
        rows = dev_loop.history(self.log)
        self.assertEqual(rows[0]["outcome"], dev_loop.NOT_SURE)


class StopTests(Base):
    def test_a_stopped_loop_does_nothing_at_all(self):
        machine = self.agreed()
        machine.stopped = True
        result = self.run_loop(lambda prompt: answer(), machine, dry_run=False)
        self.assertEqual(result["outcome"], dev_loop.STOPPED)
        self.assertNotIn("engine/greeting", git(self.repo, "branch", "--list"))


if __name__ == "__main__":
    unittest.main()
