"""Tools in a private session: off until the person opens exactly one, and it is one use.

What is worth checking, and is checked here:

- a private session opens with no tools at all, not a greyed-out list;
- only the person opens one, and the model asking to open its own is refused;
- the agreement is narrow: one tool, one scope, and a call for anything else is refused even
  while it is open;
- it is spent by being used and it expires on its own;
- every attempt, allowed or refused, shows up in the audit the interface reads;
- closing the session drops whatever was open;
- a normal session is not touched by any of it.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import private_tools as tools


def box(**kwargs):
    return tools.Toolbox(session="night-1", **kwargs)


class OffByDefaultTests(unittest.TestCase):
    def test_a_private_session_opens_with_no_tools(self):
        self.assertEqual(box().available(), ())

    def test_a_call_is_refused_and_says_tools_are_off(self):
        row = box().call("file_read", scope="exports")
        self.assertEqual(row["decision"], tools.REFUSED)
        self.assertEqual(row["code"], tools.TOOL_OFF)

    def test_the_mode_has_to_be_one_of_the_two(self):
        with self.assertRaises(tools.ToolError):
            box(mode="private-ish")

    def test_a_toolbox_belongs_to_a_session(self):
        with self.assertRaises(tools.ToolError):
            tools.Toolbox(session="  ")


class OpeningTests(unittest.TestCase):
    def test_the_person_opens_one_tool(self):
        session = box()
        session.grant("file_read", purpose="read the notes", scope="exports", by=tools.PERSON)
        self.assertEqual(session.available(), ("file_read",))

    def test_the_model_cannot_open_a_tool_for_itself(self):
        with self.assertRaises(tools.ToolError):
            box().grant("file_read", purpose="read", scope="exports", by=tools.ASSISTANT)

    def test_an_agreement_says_its_tool_purpose_and_scope(self):
        for field in ("tool", "purpose", "scope"):
            values = {"tool": "file_read", "purpose": "read", "scope": "exports"}
            values[field] = "  "
            with self.assertRaises(tools.ToolError):
                box().grant(**values, by=tools.PERSON)

    def test_an_agreement_lasts_a_little_while(self):
        for minutes in (0, 0 - 1, 31, 60):
            with self.assertRaises(tools.ToolError):
                box().grant("file_read", purpose="read", scope="exports", by=tools.PERSON,
                            minutes=minutes)

    def test_the_person_can_take_it_back(self):
        session = box()
        session.grant("file_read", purpose="read", scope="exports", by=tools.PERSON)
        self.assertTrue(session.revoke("file_read"))
        self.assertEqual(session.available(), ())
        self.assertFalse(session.revoke("file_read"))


class CallingTests(unittest.TestCase):
    def setUp(self):
        self.session = box()
        self.session.grant("file_read", purpose="read the notes", scope="exports",
                           by=tools.PERSON)

    def test_the_one_tool_in_the_one_scope_goes_through(self):
        row = self.session.call("file_read", scope="exports")
        self.assertEqual(row["decision"], tools.ALLOWED)

    def test_another_scope_is_refused(self):
        row = self.session.call("file_read", scope="the whole disk")
        self.assertEqual(row["code"], tools.WRONG_SCOPE)
        self.assertIn("exports", row["why"])

    def test_another_tool_is_refused(self):
        row = self.session.call("shell", scope="exports")
        self.assertEqual(row["code"], tools.TOOL_OFF)

    def test_the_agreement_is_spent_by_being_used(self):
        self.session.call("file_read", scope="exports")
        row = self.session.call("file_read", scope="exports")
        self.assertEqual(row["code"], tools.SPENT)

    def test_it_expires_on_its_own(self):
        # The clock is set before the agreement is opened: a test that opens it on the real
        # monotonic clock and then moves a fake one is comparing two different clocks, which is
        # why this passed on a machine whose uptime was short and failed on one whose was not.
        session = box(now=1_000.0)
        session.grant("file_read", purpose="read", scope="exports", by=tools.PERSON, minutes=1)
        session.now = 1_000.0 + 61
        self.assertEqual(session.available(), ())
        self.assertEqual(session.call("file_read", scope="exports")["code"], tools.EXPIRED)

    def test_closing_the_session_drops_what_was_open(self):
        self.session.close()
        self.assertEqual(self.session.available(), ())
        self.assertEqual(self.session.call("file_read", scope="exports")["code"], tools.CLOSED)

    def test_a_normal_session_is_not_touched(self):
        normal = box(mode=tools.NORMAL)
        self.assertEqual(normal.available(), ("*",))
        self.assertEqual(normal.call("shell", scope="anywhere")["decision"], tools.ALLOWED)


class AuditTests(unittest.TestCase):
    def test_every_attempt_is_in_the_audit_in_order(self):
        session = box()
        session.call("file_read", scope="exports")
        session.grant("file_read", purpose="read", scope="exports", by=tools.PERSON)
        session.call("file_read", scope="exports")
        decisions = [(row["kind"], row["decision"]) for row in session.audit()]
        self.assertEqual(decisions[0], ("call", tools.REFUSED))
        self.assertEqual(decisions[1], ("opened", tools.ALLOWED))
        self.assertEqual(decisions[2], ("call", tools.ALLOWED))

    def test_the_audit_says_who_asked(self):
        session = box()
        session.call("shell", scope="x")
        self.assertEqual(session.audit()[0]["by"], tools.ASSISTANT)

    def test_the_audit_is_written_to_a_file_the_interface_can_read(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "audit.log"
            session = box(log_path=log)
            session.call("shell", scope="x")
            session.grant("file_read", purpose="read", scope="exports", by=tools.PERSON)
            session.call("file_read", scope="exports")
            rows = tools.read_audit(log)
            self.assertEqual(len(rows), 3)
            for row in rows:
                json.loads(json.dumps(row))

    def test_the_audit_does_not_carry_what_the_tool_read(self):
        session = box()
        session.grant("file_read", purpose="read the notes", scope="exports", by=tools.PERSON)
        row = session.call("file_read", scope="exports")
        self.assertNotIn("content", row)
        self.assertNotIn("result", row)


if __name__ == "__main__":
    unittest.main()
