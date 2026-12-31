"""Nothing that must not be written gets written: prompts, conversations, memory, secrets.

The rule is checked from the outside - the file is written, then read back and searched - not
just by looking at what the cleaner returned.

- a field whose name says it holds prompt or conversation or memory text is not written at all,
  only counted, so the log still says a prompt was there and never what it said;
- a secret is found by its shape - a bearer header, a key in a URL, a password in a query, a
  private key block, a provider token - and replaced by what kind it was;
- the cleaning goes through nested values and is idempotent;
- a crash report says what broke and where, never the values it was carrying;
- a log can be read back and audited for leaks.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import log_guard as guard

PROMPT = "اكتب لي رسالة طويلة عن اللي حصل في الشغل النهاردة"


class ShapeTests(unittest.TestCase):
    def test_a_record_says_what_happened(self):
        with self.assertRaises(guard.LogGuardError):
            guard.Record(level="info", event="  ", fields={}, at="now")

    def test_a_level_that_does_not_exist_is_refused(self):
        with self.assertRaises(guard.LogGuardError):
            guard.Record(level="chatty", event="x", fields={}, at="now")


class PromptAndConversationTests(unittest.TestCase):
    def test_the_prompt_is_not_written_only_counted(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "app.log"
            logger = guard.Logger(log)
            logger.write("turn", prompt=PROMPT)
            written = log.read_text(encoding="utf-8")
            self.assertNotIn("رسالة", written)
            self.assertIn("<hidden:prompt", written)
            self.assertIn(str(len(PROMPT)), written)

    def test_a_conversation_and_a_memory_are_not_written(self):
        logger = guard.Logger()
        record = logger.write("recall", conversation="he said he hates mornings",
                              memory="his mother's name is Mona")
        self.assertNotIn("mornings", record.line())
        self.assertNotIn("Mona", record.line())

    def test_a_prompt_inside_a_nested_value_is_hidden_too(self):
        logger = guard.Logger()
        record = logger.write("turn", turn={"prompt": PROMPT, "count": 2})
        self.assertNotIn("رسالة", record.line())
        self.assertIn("count", record.line())

    def test_a_prompt_inside_a_list_is_hidden_too(self):
        logger = guard.Logger()
        record = logger.write("turn", messages=[{"prompt": PROMPT}])
        self.assertNotIn("رسالة", record.line())


class SecretTests(unittest.TestCase):
    def test_a_bearer_header_is_removed(self):
        cleaned = guard.clean_text("Authorization: Bearer abcdef1234567890XYZ")
        self.assertNotIn("abcdef1234567890XYZ", cleaned)
        self.assertIn("<redacted:bearer>", cleaned)

    def test_a_key_in_a_url_is_removed(self):
        cleaned = guard.clean_text("GET https://api.example.com/v1?api_key=SUPERSECRET123")
        self.assertNotIn("SUPERSECRET123", cleaned)

    def test_a_password_inside_a_url_is_removed(self):
        cleaned = guard.clean_text("db://admin:hunter2@localhost/app")
        self.assertNotIn("hunter2", cleaned)
        self.assertIn("<redacted:url-password>", cleaned)

    def test_a_private_key_block_is_removed(self):
        block = ("-----BEGIN RSA PRIVATE KEY-----\nMIIEow\nAAAA\n"
                 "-----END RSA PRIVATE KEY-----")
        cleaned = guard.clean_text(f"could not load {block} today")
        self.assertNotIn("MIIEow", cleaned)
        self.assertIn("<redacted:private-key>", cleaned)

    def test_a_provider_token_is_removed(self):
        for token in ("sk-abcdefghijklmnopqrstuvwx", "ghp_abcdefghijklmnopqrstuvwx1234",
                      "AKIAABCDEFGHIJKLMNOP", "xoxb-1234567890-abcdefghij"):
            self.assertNotIn(token, guard.clean_text(f"using {token}"))

    def test_a_secret_field_is_never_written_even_when_it_looks_harmless(self):
        logger = guard.Logger()
        record = logger.write("login", password="hunter2", token="abc", api_key="k-123")
        for value in ("hunter2", "abc", "k-123"):
            self.assertNotIn(f'"{value}"', record.line())

    def test_a_harmless_field_is_kept(self):
        logger = guard.Logger()
        record = logger.write("update", status="ok", duration_ms=12, count=3)
        row = json.loads(record.line())
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["duration_ms"], 12)

    def test_cleaning_twice_is_the_same_as_cleaning_once(self):
        once = guard.clean_text("Bearer abcdef1234567890 and sk-abcdefghijklmnopqrstuvwx")
        self.assertEqual(guard.clean_text(once), once)


class CrashTests(unittest.TestCase):
    def test_a_crash_report_says_what_broke_and_where(self):
        error = RuntimeError("failed while reading /home/x/secret.txt")
        record = guard.Logger().crash(error, where="reader.py:42")
        row = json.loads(record.line())
        self.assertEqual(row["error_type"], "RuntimeError")
        self.assertEqual(row["where"], "reader.py:42")

    def test_a_crash_report_does_not_carry_the_prompt(self):
        def explode():
            raise ValueError(f"cannot answer: {PROMPT}")
        try:
            explode()
        except ValueError as error:
            record = guard.Logger().crash(error)
        self.assertNotIn("رسالة", record.line())

    def test_a_crash_report_does_not_carry_a_secret_from_the_message(self):
        try:
            raise OSError("auth failed with Bearer abcdef1234567890XYZ")
        except OSError as error:
            record = guard.Logger().crash(error, include_message=True)
        self.assertNotIn("abcdef1234567890XYZ", record.line())
        self.assertIn("<redacted:bearer>", record.line())

    def test_the_message_is_not_written_unless_the_caller_asks(self):
        try:
            raise ValueError(PROMPT)
        except ValueError as error:
            row = json.loads(guard.Logger().crash(error).line())
        self.assertIn("<hidden:message", row["reason"])
        self.assertEqual(len(row["digest"]), 12)

    def test_the_chain_of_causes_is_named_by_type_only(self):
        try:
            try:
                raise KeyError("inner")
            except KeyError as inner:
                raise RuntimeError("outer") from inner
        except RuntimeError as error:
            row = json.loads(guard.Logger().crash(error).line())
        self.assertEqual(row["chain"], ["RuntimeError", "KeyError"])


class AnalyticsTests(unittest.TestCase):
    def test_an_analytics_event_carries_no_content(self):
        record = guard.Logger().analytics("message_sent", message=PROMPT, count=1)
        row = json.loads(record.line())
        self.assertNotIn("رسالة", record.line())
        self.assertEqual(row["count"], 1)


class VerifyTests(unittest.TestCase):
    def test_a_clean_log_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "app.log"
            logger = guard.Logger(log)
            logger.write("turn", prompt=PROMPT)
            logger.write("update", status="ok")
            self.assertEqual(guard.verify(log), [])

    def test_a_leak_that_was_written_by_hand_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "app.log"
            log.write_text(json.dumps({"event": "turn", "prompt": PROMPT}, ensure_ascii=False)
                           + "\n", encoding="utf-8")
            problems = guard.verify(log)
            self.assertTrue(problems)
            self.assertIn("prompt", problems[0]["why"])

    def test_a_secret_that_was_written_by_hand_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "app.log"
            log.write_text(json.dumps({"event": "call", "where": "Bearer abcdef1234567890XYZ"})
                           + "\n", encoding="utf-8")
            self.assertTrue(guard.verify(log))

    def test_verify_says_so_when_there_is_no_log(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(guard.LogGuardError):
                guard.verify(Path(folder) / "missing.log")


if __name__ == "__main__":
    unittest.main()
