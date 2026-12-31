"""P208.151: with the private mode open, a tool runs only through the agreement the person opened.

The gate is at the dispatcher, not on a screen, so a tool reached from anywhere passes it. A
normal session is untouched: the gate only exists while the mode is unlocked.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import action_loader, adult_mode, private_tools

PASSWORD = "correct horse battery"


def registry(calls):
    def handler(parameters=None, **kwargs):
        calls.append(parameters or {})
        return "done"

    record = action_loader.ActionRecord(name="file_read", description="read a file",
                                        handler=handler, valid=True)
    return action_loader.ActionRegistry({"file_read": record}, logger=lambda message: None)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.calls = []
        self.registry = registry(self.calls)

    def unlock(self):
        adult_mode.activate(PASSWORD, confirm_adult=True)

    def test_a_normal_session_runs_the_tool(self):
        self.assertEqual(self.registry.run("file_read", {}), "done")
        self.assertEqual(len(self.calls), 1)

    def test_with_the_mode_open_and_no_toolbox_it_is_refused(self):
        """A private session with nothing opened is refused.

        The ctx is what says which session this is. Without it the call is an ordinary one, and the
        gate leaves it alone even while the mode is open - the mode being unlocked is not the same
        fact as this session being private, and treating it as one refused every tool in the app.
        """
        self.unlock()
        answer = self.registry.run("file_read", {}, {"private_session": True})
        self.assertIn("refused", answer.lower())
        self.assertEqual(self.calls, [])

    def test_a_normal_session_is_untouched_while_the_mode_is_open(self):
        self.unlock()
        self.assertEqual(self.registry.run("file_read", {}), "done")
        self.assertEqual(len(self.calls), 1)

    def test_with_the_mode_open_and_nothing_opened_it_is_refused(self):
        self.unlock()
        answer = self.registry.run("file_read", {}, {"private_toolbox": private_tools.Toolbox("s1")})
        self.assertIn("refused", answer.lower())
        self.assertEqual(self.calls, [])

    def test_an_opened_tool_in_its_scope_runs(self):
        self.unlock()
        toolbox = private_tools.Toolbox("s1")
        toolbox.grant("file_read", purpose="read the notes", scope="exports", by="person")
        answer = self.registry.run("file_read", {}, {"private_toolbox": toolbox,
                                                     "private_scope": "exports"})
        self.assertEqual(answer, "done")
        self.assertEqual(len(self.calls), 1)

    def test_another_scope_is_refused(self):
        self.unlock()
        toolbox = private_tools.Toolbox("s1")
        toolbox.grant("file_read", purpose="read", scope="exports", by="person")
        answer = self.registry.run("file_read", {}, {"private_toolbox": toolbox,
                                                     "private_scope": "the whole disk"})
        self.assertIn("refused", answer.lower())
        self.assertEqual(self.calls, [])

    def test_the_agreement_is_spent_by_one_run(self):
        self.unlock()
        toolbox = private_tools.Toolbox("s1")
        toolbox.grant("file_read", purpose="read", scope="exports", by="person")
        context = {"private_toolbox": toolbox, "private_scope": "exports"}
        self.assertEqual(self.registry.run("file_read", {}, context), "done")
        self.assertIn("refused", self.registry.run("file_read", {}, context).lower())
        self.assertEqual(len(self.calls), 1)

    def test_the_attempt_is_in_the_audit(self):
        self.unlock()
        toolbox = private_tools.Toolbox("s1")
        self.registry.run("file_read", {}, {"private_toolbox": toolbox})
        self.assertTrue(toolbox.audit())


if __name__ == "__main__":
    unittest.main()
