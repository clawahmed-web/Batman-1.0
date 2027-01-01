"""A name is written the way it is said, and a name nobody wrote down is reported.

Ahmed heard "ألفريد" read as the Arabic word for "the unique one", and an Arabic voice handed
"ALFRED" spells it out. The writing belongs in one table, so the day he picks a different spelling
it changes in one line - and a name the table does not cover is passed through and reported rather
than read wrongly in silence.

English is untouched: an English voice says "Alfred" correctly already.
"""
from __future__ import annotations

import unittest

from core import name_pronunciation as names


class TheArabicWritingTests(unittest.TestCase):
    def test_every_assistant_has_a_writing(self):
        for profile_id in ("alfred", "jarvis", "edith", "friday", "ultron", "vision", "karen"):
            self.assertIn(profile_id, names.SPOKEN_ARABIC)
            self.assertTrue(names.SPOKEN_ARABIC[profile_id].strip())

    def test_the_writing_carries_the_marks_that_force_the_reading(self):
        """A name written without marks is read as an Arabic word - which is what went wrong."""
        for written in names.SPOKEN_ARABIC.values():
            self.assertTrue(any(mark in written for mark in "َُِْ"),
                            f"{written!r} has no vowel marks and will be guessed")

    def test_a_plain_arabic_name_is_rewritten(self):
        self.assertEqual(names.for_speech("أنا ألفريد، خادمك.", "ar"), "أنا أَلْفْرِد، خادمك.")

    def test_the_wrong_plain_spelling_is_rewritten_too(self):
        self.assertEqual(names.for_speech("أنا الفريد.", "ar-EG"), "أنا أَلْفْرِد.")

    def test_a_latin_name_in_an_arabic_sentence_is_rewritten(self):
        self.assertEqual(names.for_speech("أنا ALFRED، خادمك.", "ar"), "أنا أَلْفْرِد، خادمك.")
        self.assertEqual(names.for_speech("أنا Alfred.", "ar"), "أنا أَلْفْرِد.")

    def test_every_name_is_covered_in_a_sentence(self):
        written = names.for_speech(
            "ألفريد وجارفيس وإديث وفرايدي وألترون وفيجن وكارين.", "ar")
        for value in names.SPOKEN_ARABIC.values():
            self.assertIn(value, written)

    def test_english_is_left_alone(self):
        self.assertEqual(names.for_speech("I am Alfred, your butler.", "en-GB"),
                         "I am Alfred, your butler.")

    def test_an_arabic_sentence_with_no_names_is_unchanged(self):
        sentence = "أهلاً يا سيدي، البيت هادي والليل طويل."
        self.assertEqual(names.for_speech(sentence, "ar"), sentence)

    def test_empty_text_is_empty(self):
        self.assertEqual(names.for_speech("", "ar"), "")

    def test_arabic_is_recognised_by_its_code(self):
        for code in ("ar", "ar-EG", "AR_eg", "ar-SA"):
            self.assertTrue(names.is_arabic(code), code)
        for code in ("en", "en-GB", "", None, "fr"):
            self.assertFalse(names.is_arabic(code), code)


class TheUncoveredNamesTests(unittest.TestCase):
    def test_a_name_nobody_wrote_down_is_reported(self):
        self.assertEqual(names.uncovered("أنا ALFRED و BATMAN هنا.", "ar"), ["BATMAN"])

    def test_a_covered_name_is_not_reported(self):
        self.assertEqual(names.uncovered("أنا ALFRED هنا.", "ar"), [])

    def test_nothing_is_reported_outside_arabic(self):
        self.assertEqual(names.uncovered("I am ALFRED and BATMAN.", "en"), [])

    def test_each_name_is_reported_once_in_a_sentence(self):
        self.assertEqual(names.uncovered("BATMAN ثم BATMAN.", "ar"), ["BATMAN"])
