"""Sensitive actions: the person types it out, and the model cannot do it for them.

The matrix asks for an explicit confirmation before export, delete, upload and transfer. What
makes it worth having:

- the action says what, where and why before anyone can agree;
- agreeing means typing the phrase exactly, not pressing a button;
- the app cannot agree on the person's behalf - the answer has to come from them;
- a permanent delete says so;
- the agreement is for that one action, it expires, and it is spent by being used;
- every decision, including a refusal, is written down.
"""
import tempfile
import unittest
from pathlib import Path

from core import sensitive_action as gate


def action(kind=gate.EXPORT, permanent=False):
    return gate.Sensitive(kind=kind, what="the story of the night", where="the exports folder",
                          why="to read it on the phone", permanent=permanent)


class ShapeTests(unittest.TestCase):
    def test_a_kind_that_is_not_sensitive_is_refused(self):
        with self.assertRaises(gate.SensitiveError):
            action(kind="read")

    def test_the_action_says_what_where_and_why(self):
        for field in ("what", "where", "why"):
            values = {"kind": gate.EXPORT, "what": "x", "where": "y", "why": "z"}
            values[field] = "  "
            with self.assertRaises(gate.SensitiveError):
                gate.Sensitive(**values)

    def test_a_permanent_delete_says_so_in_its_own_line(self):
        said = action(kind=gate.DELETE, permanent=True).describe()
        self.assertIn("نهائي", said)


class ConfirmingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / "confirm.jsonl"

    def test_the_person_typing_the_phrase_confirms_it(self):
        box = gate.Gate(self.log)
        confirmation = box.confirm(action(), phrase=gate.PHRASE, by_person=True)
        self.assertTrue(confirmation.token)
        self.assertTrue(confirmation.valid())

    def test_the_app_cannot_confirm_on_the_persons_behalf(self):
        with self.assertRaises(gate.SensitiveError) as caught:
            gate.Gate().confirm(action(), phrase=gate.PHRASE, by_person=False)
        self.assertIn("from the person", str(caught.exception))

    def test_a_phrase_that_was_not_typed_as_written_is_refused(self):
        with self.assertRaises(gate.SensitiveError):
            gate.Gate().confirm(action(), phrase="yes", by_person=True)

    def test_the_english_phrase_is_accepted_too(self):
        confirmation = gate.Gate().confirm(action(), phrase=gate.PHRASE_EN, by_person=True)
        self.assertTrue(confirmation.valid())

    def test_an_agreement_is_spent_by_being_used(self):
        box = gate.Gate()
        confirmation = box.confirm(action(), phrase=gate.PHRASE, by_person=True)
        box.spend(confirmation)
        with self.assertRaises(gate.SensitiveError) as caught:
            box.spend(confirmation)
        self.assertIn("already used", str(caught.exception))

    def test_an_agreement_expires(self):
        box = gate.Gate()
        confirmation = box.confirm(action(), phrase=gate.PHRASE, by_person=True)
        with self.assertRaises(gate.SensitiveError) as caught:
            box.spend(confirmation, now=confirmation.at + gate.TOKEN_SECONDS + 1)
        self.assertIn("expired", str(caught.exception))

    def test_what_is_spent_is_the_action_it_was_given_for(self):
        box = gate.Gate()
        made = action(kind=gate.UPLOAD)
        confirmation = box.confirm(made, phrase=gate.PHRASE, by_person=True)
        self.assertEqual(box.spend(confirmation).kind, gate.UPLOAD)


class LogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.log = Path(self.temp.name) / "confirm.jsonl"

    def test_every_decision_is_written_down(self):
        box = gate.Gate(self.log)
        box.confirm(action(), phrase=gate.PHRASE, by_person=True)
        box.refuse(action(kind=gate.TRANSFER), "not now")
        rows = gate.history(self.log)
        self.assertEqual([row["decision"] for row in rows], ["confirmed", "refused"])
        self.assertEqual(rows[1]["why"], "not now")

    def test_the_log_is_append_only(self):
        box = gate.Gate(self.log)
        box.confirm(action(), phrase=gate.PHRASE, by_person=True)
        first = self.log.read_text(encoding="utf-8")
        box.confirm(action(kind=gate.SHARE), phrase=gate.PHRASE, by_person=True)
        self.assertTrue(self.log.read_text(encoding="utf-8").startswith(first))

    def test_a_gate_with_no_log_still_works(self):
        confirmation = gate.Gate().confirm(action(), phrase=gate.PHRASE, by_person=True)
        self.assertTrue(confirmation.valid())


if __name__ == "__main__":
    unittest.main()
