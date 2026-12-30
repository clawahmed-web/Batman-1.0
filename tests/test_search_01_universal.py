"""Universal search: one box over everything the person may see.

The matrix asks for a search across conversations, files and projects. The thing that has
to be true is that "everything" does not include the explicit mode's records:

- every result says where it came from;
- a search with no words is refused, not answered with everything;
- all the words have to be there, and a title match ranks higher;
- Arabic is matched without the marks and the alef/yaa forms deciding the answer;
- the mode's records never appear in an ordinary search, and appear only in its own scope
  while the mode is unlocked;
- finding nothing is said plainly.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode
from core import universal_search as search

RECORDS = [
    {"source": "chat", "id": "c1", "title": "خطة الأسبوع", "text": "نتكلم عن الميزانية والاجتماع"},
    {"source": "file", "id": "f1", "title": "budget.xlsx", "text": "the budget for the studio"},
    {"source": "project", "id": "p1", "title": "Batman", "text": "the budget of the project"},
    {"source": "explicit", "id": "x1", "title": "private scene", "text": "the budget of a scene"},
]


class SearchTests(unittest.TestCase):
    def test_a_search_with_no_words_is_refused(self):
        with self.assertRaises(search.SearchError):
            search.search(RECORDS, "   ")

    def test_every_result_says_where_it_came_from(self):
        result = search.search(RECORDS, "budget")
        self.assertTrue(result["results"])
        for hit in result["results"]:
            self.assertIn(hit["source"], ("chat", "file", "project"))

    def test_a_title_match_ranks_above_a_body_match(self):
        result = search.search(RECORDS, "budget")
        self.assertEqual(result["results"][0]["id"], "f1")

    def test_all_the_words_have_to_be_there(self):
        result = search.search(RECORDS, "budget studio")
        self.assertEqual([hit["id"] for hit in result["results"]], ["f1"])

    def test_arabic_is_found_without_its_marks_and_with_another_alef(self):
        result = search.search(RECORDS, "الاسبوع")
        self.assertEqual([hit["id"] for hit in result["results"]], ["c1"])
        self.assertIn("نتكلم", result["results"][0]["snippet"])

    def test_finding_nothing_is_said_plainly(self):
        result = search.search(RECORDS, "zebra")
        self.assertEqual(result["results"], [])
        self.assertEqual(result["note"], "nothing matched those words")

    def test_the_number_found_and_the_limit_are_both_reported(self):
        result = search.search(RECORDS, "budget", limit=1)
        self.assertEqual(len(result["results"]), 1)
        self.assertGreaterEqual(result["found"], 2)

    def test_a_scope_that_does_not_exist_is_refused(self):
        with self.assertRaises(search.SearchError):
            search.search(RECORDS, "budget", scope="everything")

    def test_a_record_without_a_source_is_refused(self):
        with self.assertRaises(search.SearchError):
            search.search([{"id": "1", "title": "x"}], "x")


class PrivateScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_modes_records_never_appear_in_an_ordinary_search(self):
        result = search.search(RECORDS, "budget")
        self.assertNotIn("x1", [hit["id"] for hit in result["results"]])
        self.assertEqual(result["kept_out"], 1)

    def test_a_record_marked_private_is_kept_out_even_with_a_normal_source(self):
        records = RECORDS + [{"source": "file", "id": "f9", "title": "notes",
                              "text": "budget", "private": True}]
        result = search.search(records, "budget")
        self.assertNotIn("f9", [hit["id"] for hit in result["results"]])

    def test_the_modes_scope_does_not_open_while_the_mode_is_locked(self):
        with self.assertRaises(search.storage.AdultModeStorageError):
            search.search(RECORDS, "budget", scope=search.PRIVATE)

    def test_the_modes_scope_finds_its_records_once_the_mode_is_unlocked(self):
        if not adult_mode.available():
            self.skipTest("argon2-cffi is not installed")
        adult_mode.activate("correct horse battery", confirm_adult=True)
        result = search.search(RECORDS, "budget", scope=search.PRIVATE)
        self.assertIn("x1", [hit["id"] for hit in result["results"]])


if __name__ == "__main__":
    unittest.main()
