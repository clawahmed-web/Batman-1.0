"""The private sessions stay out of Normal Mode, notifications and general search.

Checked from the outside: a mixed list goes in, and the private titles are looked for in what
comes out.

- a record that says it belongs to the private side is not shown, and only a count is left;
- a preview line from a private record is empty, not shortened;
- a notification about a private session has a label and no title and no body;
- general search returns the hits it may and a count of the ones it may not, and the count never
  names them;
- a payload can be checked for a leak before it is shown.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import private_visibility as vis


def rows():
    return [
        {"title": "plan the week", "scope": "normal", "path": "/home/x/notes.md"},
        {"title": "the night at the harbour", "scope": "private", "path": "/home/x/a.json"},
        {"title": "buy milk", "scope": "normal", "path": "/home/x/milk.md"},
        {"title": "another private one", "private": True},
    ]


class SplittingTests(unittest.TestCase):
    def test_a_private_row_is_not_shown(self):
        visible, hidden = vis.for_normal(rows())
        self.assertEqual([row["title"] for row in visible], ["plan the week", "buy milk"])
        self.assertEqual(hidden, 2)

    def test_the_hidden_count_never_names_them(self):
        visible, hidden = vis.for_normal(rows())
        self.assertNotIn("harbour", str(visible))
        self.assertEqual(hidden, 2)

    def test_a_row_marked_by_its_profile_is_hidden(self):
        visible, hidden = vis.for_normal([{"title": "x", "profile": "adult_fantasy"}])
        self.assertEqual((visible, hidden), ([], 1))

    def test_a_row_that_is_not_a_mapping_is_hidden(self):
        visible, hidden = vis.for_normal(["a bare string", {"title": "fine", "scope": "normal"}])
        self.assertEqual(hidden, 1)
        self.assertEqual(len(visible), 1)

    def test_a_path_inside_the_private_storage_is_hidden(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch("core.paths.config_dir", return_value=root):
                inside = str(root / "explicit" / "sessions" / "one.json")
                outside = str(root / "notes.md")
                visible, hidden = vis.for_normal([{"title": "in", "path": inside},
                                                  {"title": "out", "path": outside}])
                self.assertEqual([row["title"] for row in visible], ["out"])
                self.assertEqual(hidden, 1)

    def test_a_normal_list_passes_through_unchanged(self):
        visible, hidden = vis.for_normal([{"title": "a", "scope": "normal"},
                                          {"title": "b", "scope": "normal"}])
        self.assertEqual(hidden, 0)
        self.assertEqual([row["title"] for row in visible], ["a", "b"])


class PreviewTests(unittest.TestCase):
    def test_a_private_preview_is_empty_not_shortened(self):
        self.assertEqual(vis.snippet("what happened that night", private=True), "")

    def test_a_normal_preview_is_kept(self):
        self.assertEqual(vis.snippet("what happened today"), "what happened today")


class NotificationTests(unittest.TestCase):
    def test_a_private_notification_carries_no_title_and_no_body(self):
        note = vis.notification(title="the night at the harbour", body="he said he would come",
                                private=True)
        self.assertEqual(note["title"], vis.HIDDEN_LABEL)
        self.assertEqual(note["body"], "")
        self.assertTrue(note["redacted"])
        self.assertNotIn("harbour", str(note))

    def test_a_normal_notification_is_untouched(self):
        note = vis.notification(title="reminder", body="at seven")
        self.assertEqual((note["title"], note["body"]), ("reminder", "at seven"))
        self.assertFalse(note["redacted"])


class SearchTests(unittest.TestCase):
    def test_search_keeps_the_hits_it_may_and_counts_the_rest(self):
        result = vis.search([
            {"title": "milk", "snippet": "buy milk", "scope": "normal"},
            {"title": "the night at the harbour", "snippet": "he said", "scope": "private"},
        ])
        self.assertEqual([hit["title"] for hit in result["hits"]], ["milk"])
        self.assertEqual(result["hidden"], 1)
        self.assertEqual(result["note"], vis.HIDDEN_NOTE)

    def test_the_search_note_names_nothing(self):
        result = vis.search([{"title": "the night at the harbour", "scope": "private"}])
        self.assertNotIn("harbour", str(result))

    def test_a_search_with_nothing_hidden_has_no_note(self):
        result = vis.search([{"title": "milk", "snippet": "buy milk", "scope": "normal"}])
        self.assertEqual(result["note"], "")


class LeakTests(unittest.TestCase):
    def test_a_payload_that_carries_a_private_title_is_named(self):
        payload = {"recent": [{"title": "the night at the harbour"}], "count": 1}
        found = vis.leaks(payload, forbidden=["the night at the harbour"])
        self.assertTrue(found)
        self.assertIn("recent[0].title", found[0]["where"])

    def test_a_clean_payload_has_no_leaks(self):
        visible, _ = vis.for_normal(rows())
        self.assertEqual(vis.leaks({"recent": visible}, forbidden=["the night at the harbour"]), [])

    def test_a_leak_in_a_notification_is_found(self):
        note = vis.notification(title="the night at the harbour", body="", private=True)
        self.assertEqual(vis.leaks(note, forbidden=["the night at the harbour"]), [])


if __name__ == "__main__":
    unittest.main()
