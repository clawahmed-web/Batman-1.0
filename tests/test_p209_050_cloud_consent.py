"""A cloud model is asked about once, per model, and stays off until somebody says yes.

Ahmed keeps the banking apps away from the assistant, so sending something off this machine without
asking is not a technical fault - it is a broken promise. These tests hold the six rules the parent
set: explicit and off by default, per model, naming exactly what leaves, refusing as easy as
agreeing, stored with its date and withdrawable, and no promise when it cannot be kept.

The store is a file in a config folder of the test's own, so no test reads or writes the real one.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import model_consent as consent
from core import paths

GEMINI = consent.CloudModel("gemini-2.5-flash", "Google",
                            ("the words you type", "the pictures you attach"))
LOCAL = consent.CloudModel("qwen2.5:7b", "Ollama", ("nothing - it runs on this machine",))


class IsolatedConfig(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}).start()
        (self.root / "Batman" / "config").mkdir(parents=True, exist_ok=True)


class WhatLeavesTests(unittest.TestCase):
    def test_a_cloud_model_has_to_say_what_it_sends(self):
        with self.assertRaises(consent.ModelConsentError):
            consent.CloudModel("m", "Google", ())

    def test_the_words_are_named_not_called_data(self):
        said = GEMINI.describe()
        self.assertIn("the words you type", said)
        self.assertIn("the pictures you attach", said)
        self.assertNotIn("data", said.lower())


class OffUntilSomebodySaysYesTests(IsolatedConfig):
    def test_nothing_is_sent_before_the_person_answers(self):
        self.assertFalse(consent.may_send(GEMINI, profile_id="alfred"))
        self.assertIsNone(consent.cloud_consent(GEMINI, profile_id="alfred"))

    def test_a_yes_lets_that_model_send(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=True)
        self.assertTrue(consent.may_send(GEMINI, profile_id="alfred"))

    def test_a_no_is_remembered_and_not_asked_again(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=False)
        self.assertFalse(consent.may_send(GEMINI, profile_id="alfred"))
        self.assertTrue(consent.refusal_remembered(GEMINI, profile_id="alfred"))

    def test_a_no_does_not_make_the_app_ask_twice(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=False)
        self.assertTrue(consent.refusal_remembered(GEMINI, profile_id="alfred"))

    def test_a_yes_to_one_model_is_not_a_yes_to_another(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=True)
        other = consent.CloudModel("gpt-4o", "OpenAI", ("the words you type",))
        self.assertFalse(consent.may_send(other, profile_id="alfred"))

    def test_a_yes_to_a_local_model_is_not_a_yes_to_the_cloud(self):
        consent.record_cloud_consent(LOCAL, profile_id="alfred", accepted=True)
        self.assertFalse(consent.may_send(GEMINI, profile_id="alfred"))

    def test_one_assistants_yes_is_not_anothers(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=True)
        self.assertFalse(consent.may_send(GEMINI, profile_id="jarvis"))


class TheAgreementIsStoredWithItsDateTests(IsolatedConfig):
    def test_the_date_it_was_given_is_kept(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=True, now=1_767_225_600.0)
        row = consent.cloud_consent(GEMINI, profile_id="alfred")
        self.assertEqual(row["at"], 1_767_225_600.0)
        self.assertTrue(row["accepted"])

    def test_what_leaves_is_kept_with_the_answer(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=True)
        row = consent.cloud_consent(GEMINI, profile_id="alfred")
        self.assertIn("the words you type", row["leaves_device"])

    def test_withdrawing_it_means_the_next_send_needs_a_new_answer(self):
        consent.record_cloud_consent(GEMINI, profile_id="alfred", accepted=True)
        self.assertTrue(consent.withdraw_cloud_consent(GEMINI, profile_id="alfred"))
        self.assertFalse(consent.may_send(GEMINI, profile_id="alfred"))
        self.assertFalse(consent.withdraw_cloud_consent(GEMINI, profile_id="alfred"))

    def test_a_file_that_cannot_be_read_counts_as_no_answer(self):
        (paths.config_dir() / consent.CLOUD_FILE).write_text("{not json", encoding="utf-8")
        self.assertFalse(consent.may_send(GEMINI, profile_id="alfred"))

    def test_an_answer_belongs_to_a_person(self):
        with self.assertRaises(consent.ModelConsentError):
            consent.record_cloud_consent(GEMINI, profile_id="", accepted=True)


class NoPromiseThatCannotBeKeptTests(unittest.TestCase):
    def test_without_a_key_it_says_so(self):
        ok, why = consent.can_ask(GEMINI, online=True, has_key=False)
        self.assertFalse(ok)
        self.assertIn("no key", why)

    def test_without_a_connection_it_says_so(self):
        ok, why = consent.can_ask(GEMINI, online=False, has_key=True)
        self.assertFalse(ok)
        self.assertIn("not connected", why)

    def test_with_both_it_can_be_asked(self):
        self.assertEqual(consent.can_ask(GEMINI, online=True, has_key=True), (True, ""))
