"""P208.153: a search answer becomes pages, split where the text splits."""
import unittest

from core import search_pages


class PageTests(unittest.TestCase):
    def test_an_empty_answer_makes_no_pages(self):
        self.assertEqual(search_pages.pages_for("ahmed zewail", "   "), [])

    def test_the_query_is_the_title_of_the_first_page(self):
        pages = search_pages.pages_for("أحمد زويل", "عالم كيمياء مصري")
        self.assertEqual(pages[0]["title"], "أحمد زويل")

    def test_a_missing_query_still_gives_a_title(self):
        self.assertEqual(search_pages.pages_for("", "text")[0]["title"], "Results")

    def test_short_text_is_one_page(self):
        pages = search_pages.pages_for("q", "one block of text")
        self.assertEqual(len(pages), 1)
        self.assertIn("one block", pages[0]["text"])

    def test_long_text_is_split_where_it_already_splits(self):
        text = "\n\n".join(["a" * 400, "b" * 400, "c" * 400])
        pages = search_pages.pages_for("q", text, max_chars=500)
        self.assertGreater(len(pages), 1)
        for page in pages:
            self.assertLessEqual(len(page["text"]), 500 + 10)

    def test_the_second_page_says_it_is_the_second(self):
        text = "\n\n".join(["a" * 400, "b" * 400])
        pages = search_pages.pages_for("q", text, max_chars=500)
        self.assertIn("2", pages[1]["title"])

    def test_every_page_has_the_keys_the_screen_wants(self):
        for page in search_pages.pages_for("q", "text"):
            self.assertEqual(set(page), {"title", "text", "image"})

    def test_a_maximum_that_is_too_small_is_refused(self):
        with self.assertRaises(search_pages.SearchPagesError):
            search_pages.pages_for("q", "text", max_chars=10)


if __name__ == "__main__":
    unittest.main()
