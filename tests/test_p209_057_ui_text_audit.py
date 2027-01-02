"""The gate that stops a new screen from reading as a different program.

A screen written with English sentences hard-coded in its widgets passes its own tests and only
shows itself when somebody opens it in an Arabic interface. These tests hold the audit to both
halves of that: it must catch the hard-coded words and the keys Arabic has no sentence for, and
every screen in the app must be registered with it - so a new screen cannot slip in unexamined.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import ui_text_audit as audit  # noqa: E402


class CatchingHardCodedWords(unittest.TestCase):
    def test_a_label_with_english_in_it_is_caught(self):
        found = audit.audit_source('from PyQt6.QtWidgets import QLabel\nQLabel("Hello there")\n')
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["text"], "Hello there")

    def test_a_button_with_english_in_it_is_caught(self):
        found = audit.audit_source('QPushButton("ADD THIS PERSON")\n')
        self.assertEqual([item["text"] for item in found], ["ADD THIS PERSON"])

    def test_a_window_title_in_english_is_caught(self):
        found = audit.audit_source('self.setWindowTitle("People on this machine")\n')
        self.assertEqual(len(found), 1)

    def test_a_placeholder_in_english_is_caught(self):
        found = audit.audit_source('field.setPlaceholderText("id, like mona")\n')
        self.assertEqual(len(found), 1)

    def test_a_sentence_from_the_table_is_not_caught(self):
        found = audit.audit_source('QLabel(t("people.title"))\n')
        self.assertEqual(found, [])

    def test_an_arabic_sentence_is_not_caught(self):
        found = audit.audit_source('QLabel("الأشخاص على الجهاز ده")\n')
        self.assertEqual(found, [])

    def test_a_value_that_is_not_a_sentence_is_not_caught(self):
        self.assertEqual(audit.audit_source('QLabel("12")\n'), [])

    def test_the_line_is_reported(self):
        found = audit.audit_source('\n\nQLabel("Hello there")\n')
        self.assertEqual(found[0]["line"], 3)


class CatchingKeysWithNoArabic(unittest.TestCase):
    def test_a_key_arabic_does_not_answer_is_caught(self):
        self.assertEqual(audit.missing_arabic('QLabel(t("nope.not.a.key"))\n'),
                         ["nope.not.a.key"])

    def test_a_key_arabic_answers_is_not_caught(self):
        self.assertEqual(audit.missing_arabic('QLabel(t("people.title"))\n'), [])

    def test_a_key_named_away_from_its_call_is_still_seen(self):
        source = 'TABLE = (("reason", "people.refused_wall"),)\nQLabel(t(TABLE[0][1]))\n'
        self.assertIn("people.refused_wall", audit.keys_referenced(source))

    def test_a_name_the_table_does_not_know_is_not_taken_for_a_key(self):
        # A string that is not a key in en.json is only read as a key when it is handed to `t`
        # directly; guessing by shape would flag file names like api_keys.json.
        self.assertEqual(audit.keys_referenced('X = ("nope.not.a.key", "api_keys.json")\n'), set())

    def test_a_key_the_table_does_not_know_is_caught(self):
        # t() returns the key itself, so a key nobody wrote shows "continuity.title" in the window.
        self.assertEqual(audit.missing_english('QLabel(t("no.such.key"))\n'), ["no.such.key"])

    def test_a_key_the_table_knows_is_not_caught(self):
        self.assertEqual(audit.missing_english('QLabel(t("people.title"))\n'), [])

    def test_the_keys_a_file_asks_for_are_read(self):
        used = audit.keys_used('QLabel(t("a.b"))\nQPushButton(t("c.d"))\n')
        self.assertEqual(used, {"a.b", "c.d"})


class ThePeopleScreenIsClean(unittest.TestCase):
    def setUp(self):
        self.row = audit.audit(ROOT / "app" / "gui" / "people_screen.py")

    def test_no_hard_coded_english(self):
        self.assertEqual(self.row["words"], [])

    def test_every_key_it_asks_for_has_arabic(self):
        self.assertEqual(self.row["keys_without_arabic"], [])

    def test_it_is_held_to_the_gate(self):
        self.assertIn("people_screen.py", audit.registry()["translated"])


class EveryScreenIsRegistered(unittest.TestCase):
    def test_no_screen_is_missing_from_the_registry(self):
        listed = audit.registry()
        known = set(listed["translated"]) | set(listed["pending"])
        missing = sorted(path.name for path in audit.screen_files() if path.name not in known)
        self.assertEqual(missing, [],
                         f"these screens are not in checks/ui_text_registry.json: {missing}")

    def test_every_translated_screen_is_actually_clean(self):
        problems = []
        for name in audit.registry()["translated"]:
            row = audit.audit(ROOT / "app" / "gui" / name)
            if row["words"]:
                problems.append(f"{name}: {len(row['words'])} hard-coded")
            if row["keys_without_arabic"]:
                problems.append(f"{name}: {row['keys_without_arabic']}")
        self.assertEqual(problems, [])

    def test_a_screen_nobody_registered_fails_the_run(self):
        import tempfile

        with tempfile.TemporaryDirectory() as place:
            loose = Path(place) / "brand_new_screen.py"
            loose.write_text('QLabel("Hello there")\n', encoding="utf-8")
            rows, failures = audit.run([loose])
        self.assertEqual(rows[0]["file"], "brand_new_screen.py")
        self.assertEqual(len(failures), 1)
        self.assertIn("not in checks/ui_text_registry.json", failures[0])

    def test_a_gated_screen_with_english_fails_the_run(self):
        import tempfile

        with tempfile.TemporaryDirectory() as place:
            loose = Path(place) / "people_screen.py"
            loose.write_text('QLabel("Hello there")\n', encoding="utf-8")
            rows, failures = audit.run([loose])
        self.assertTrue(failures)
        self.assertIn("hard-coded English", failures[0])


class TheArabicTableAnswersTheScreen(unittest.TestCase):
    def test_every_people_key_in_english_has_arabic(self):
        english = json.loads((ROOT / "app" / "locales" / "en.json").read_text(encoding="utf-8"))
        arabic = json.loads((ROOT / "app" / "locales" / "ar.json").read_text(encoding="utf-8"))
        keys = [key for key in english if key.startswith("people.")]
        self.assertTrue(keys)
        missing = [key for key in keys if not arabic.get(key)]
        self.assertEqual(missing, [])

    def test_the_arabic_is_arabic(self):
        import re

        arabic = json.loads((ROOT / "app" / "locales" / "ar.json").read_text(encoding="utf-8"))
        wrong = [key for key, value in arabic.items() if key.startswith("people.")
                 and not re.search(r"[\u0600-\u06ff]", value)]
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()
