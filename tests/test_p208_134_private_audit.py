"""The trail of the private mode: what happened, never what was inside it.

Checked here:

- activation, locking and unlock attempts are recorded with a time and a count;
- a wrong password is recorded as a wrong password, never as what was typed;
- nothing from inside the session, no prompt and no secret, can get into the trail;
- repeated failures turn into a lockout with a time left on it, and the lockout is checked
  before the password is looked at;
- the trail can be read back and audited.
"""
import tempfile
import unittest
from pathlib import Path

from core import private_audit as audit_log


class Clock:
    def __init__(self, at=1_800_000_000.0):
        self.at = at

    def __call__(self):
        return self.at


class RecordTests(unittest.TestCase):
    def test_an_event_that_is_not_of_the_private_mode_is_refused(self):
        with self.assertRaises(audit_log.AuditError):
            audit_log.Audit().record("opened_a_file")

    def test_activation_and_locking_are_recorded(self):
        trail = audit_log.Audit()
        self.assertEqual(trail.record(audit_log.ACTIVATED)["event"], "activated")
        self.assertEqual(trail.record(audit_log.LOCKED)["event"], "locked")

    def test_a_line_has_a_time(self):
        trail = audit_log.Audit(clock=Clock())
        self.assertIn("at", trail.record(audit_log.LOCKED))

    def test_the_password_is_not_recorded_even_when_it_is_passed_in(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            trail = audit_log.Audit(path, clock=Clock())
            trail.unlock_failed(password="hunter2", reason="wrong")
            written = path.read_text(encoding="utf-8")
            self.assertNotIn("hunter2", written)
            self.assertIn("unlock_failed", written)

    def test_the_prompt_and_the_session_content_are_not_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            trail = audit_log.Audit(path, clock=Clock())
            trail.record(audit_log.SESSION_OPENED, prompt="اكتب لي حاجة", memory="اسمها منى")
            written = path.read_text(encoding="utf-8")
            self.assertNotIn("اكتب", written)
            self.assertNotIn("منى", written)

    def test_a_field_outside_the_trail_is_dropped(self):
        row = audit_log.Audit(clock=Clock()).record(audit_log.LOCKED, notes="secret stuff")
        self.assertNotIn("notes", row)

    def test_the_trail_is_readable_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            trail = audit_log.Audit(path, clock=Clock())
            trail.record(audit_log.ACTIVATED)
            trail.record(audit_log.LOCKED)
            self.assertEqual([row["event"] for row in audit_log.read(path)],
                             ["activated", "locked"])


class AttemptTests(unittest.TestCase):
    def test_a_correct_password_is_recorded_as_success(self):
        clock = Clock()
        trail = audit_log.Audit(clock=clock)
        self.assertEqual(trail.attempt_unlock(correct=True)["event"], "unlock_ok")

    def test_a_wrong_password_is_counted(self):
        clock = Clock()
        trail = audit_log.Audit(clock=clock)
        self.assertEqual(trail.unlock_failed()["count"], 1)
        clock.at += 5
        self.assertEqual(trail.unlock_failed()["count"], 2)

    def test_five_failures_in_a_row_become_a_lockout(self):
        clock = Clock()
        trail = audit_log.Audit(clock=clock)
        for _ in range(4):
            trail.unlock_failed()
            clock.at += 1
        self.assertEqual(trail.locked_out(), 0)
        row = trail.unlock_failed()
        self.assertEqual(row["event"], audit_log.UNLOCK_BLOCKED)
        self.assertGreater(trail.locked_out(), 0)

    def test_old_failures_fall_out_of_the_window(self):
        clock = Clock()
        trail = audit_log.Audit(clock=clock)
        for _ in range(4):
            trail.unlock_failed()
        clock.at += audit_log.WINDOW_SECONDS + 1
        self.assertEqual(trail.unlock_failed()["count"], 1)

    def test_the_lockout_is_checked_before_the_password(self):
        clock = Clock()
        trail = audit_log.Audit(clock=clock)
        for _ in range(5):
            trail.unlock_failed()
            clock.at += 1
        row = trail.attempt_unlock(correct=True)
        self.assertEqual(row["event"], audit_log.UNLOCK_BLOCKED)

    def test_the_lockout_lifts_by_itself(self):
        clock = Clock()
        trail = audit_log.Audit(clock=clock)
        for _ in range(5):
            trail.unlock_failed()
        clock.at += audit_log.LOCKOUT_SECONDS + 1
        self.assertEqual(trail.locked_out(), 0)
        self.assertEqual(trail.attempt_unlock(correct=True)["event"], "unlock_ok")


class ReadBackTests(unittest.TestCase):
    def test_the_interface_gets_the_last_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            trail = audit_log.Audit(path, clock=Clock())
            for event in (audit_log.ACTIVATED, audit_log.LOCKED, audit_log.UNLOCK_OK):
                trail.record(event)
            self.assertEqual([row["event"] for row in audit_log.tail(path, 2)],
                             ["locked", "unlock_ok"])

    def test_a_clean_trail_verifies(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            trail = audit_log.Audit(path, clock=Clock())
            trail.record(audit_log.ACTIVATED)
            trail.unlock_failed(reason="wrong password")
            self.assertEqual(audit_log.verify(path), [])

    def test_a_line_written_by_hand_with_a_secret_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            path.write_text('{"event": "unlock_ok", "at": "now", "where": "Bearer abcdef1234567890XYZ"}\n',
                            encoding="utf-8")
            self.assertTrue(audit_log.verify(path))

    def test_a_line_written_by_hand_with_a_field_outside_the_trail_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.log"
            path.write_text('{"event": "locked", "at": "now", "prompt": "x"}\n', encoding="utf-8")
            self.assertTrue(audit_log.verify(path))


if __name__ == "__main__":
    unittest.main()
