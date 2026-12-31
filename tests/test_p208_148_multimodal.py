"""One workspace for text, images, audio and files - and nothing claimed that was not measured.

The failure a multi-modal workspace invites is invention: a description of an image nobody looked
at, a size that was guessed, a search result that says an image matched a word. The tests hold it
to what is actually known.
"""
import tempfile
import unittest
from pathlib import Path

from core import multimodal as workspace


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "space"
        self.space = workspace.Workspace(self.root)


class FilingTests(Base):
    def test_a_text_item_keeps_its_text(self):
        item = self.space.add("notes.txt", kind=workspace.TEXT, data=b"the harbour closed",
                              text="the harbour closed at midnight")
        self.assertEqual(item.kind, workspace.TEXT)
        self.assertIn("midnight", item.preview())

    def test_the_size_is_measured_not_guessed(self):
        item = self.space.add("a.bin", kind=workspace.FILE, data=b"1234567890")
        self.assertEqual(item.size_bytes, 10)

    def test_the_digest_is_of_the_bytes(self):
        one = self.space.add("a.txt", kind=workspace.TEXT, data=b"same", text="same")
        two = self.space.add("b.txt", kind=workspace.TEXT, data=b"same", text="same")
        self.assertEqual(one.digest, two.digest)

    def test_a_kind_it_does_not_handle_is_refused(self):
        with self.assertRaises(workspace.WorkspaceError):
            self.space.add("a.hologram", kind="hologram", data=b"x")

    def test_the_same_name_is_not_filed_twice(self):
        self.space.add("a.txt", kind=workspace.TEXT, data=b"x", text="x")
        with self.assertRaises(workspace.WorkspaceError):
            self.space.add("a.txt", kind=workspace.TEXT, data=b"y", text="y")

    def test_a_name_that_is_a_path_is_refused(self):
        with self.assertRaises(workspace.WorkspaceError):
            self.space.add("../escape.txt", kind=workspace.TEXT, data=b"x", text="x")

    def test_an_item_too_large_is_refused(self):
        with self.assertRaises(workspace.WorkspaceError):
            self.space.add("big.bin", kind=workspace.FILE,
                           data=b"0" * (workspace.MAX_BYTES + 1))


class PreviewTests(Base):
    def test_an_image_gets_no_invented_description(self):
        item = self.space.add("photo.png", kind=workspace.IMAGE, data=b"\x89PNG fake")
        preview = item.preview()
        self.assertIn("no preview", preview)
        self.assertIn("image", preview)

    def test_audio_gets_no_invented_transcript(self):
        item = self.space.add("voice.m4a", kind=workspace.AUDIO, data=b"fake audio")
        self.assertIn("no preview", item.preview())

    def test_a_text_item_with_no_text_says_so_rather_than_inventing(self):
        item = self.space.add("empty.txt", kind=workspace.TEXT, data=b"")
        self.assertIn("no preview", item.preview())

    def test_the_listing_shows_every_kind(self):
        self.space.add("a.txt", kind=workspace.TEXT, data=b"x", text="x")
        self.space.add("b.png", kind=workspace.IMAGE, data=b"y")
        self.assertEqual({row["kind"] for row in self.space.listing()},
                         {workspace.TEXT, workspace.IMAGE})


class SearchTests(Base):
    def test_a_search_says_where_it_matched(self):
        self.space.add("notes.txt", kind=workspace.TEXT, data=b"x",
                       text="he went to the harbour", note="about the trip")
        found = self.space.search("harbour")
        self.assertEqual(found[0]["matched"], ["text"])

    def test_a_search_in_a_name_is_reported_as_the_name(self):
        self.space.add("harbour.txt", kind=workspace.TEXT, data=b"x", text="nothing")
        self.assertEqual(self.space.search("harbour")[0]["matched"], ["name"])

    def test_an_image_is_not_said_to_contain_a_word(self):
        self.space.add("photo.png", kind=workspace.IMAGE, data=b"fake", note="the harbour")
        found = self.space.search("harbour")
        self.assertEqual(found[0]["matched"], ["note"])

    def test_a_search_that_finds_nothing_returns_nothing(self):
        self.space.add("a.txt", kind=workspace.TEXT, data=b"x", text="nothing here")
        self.assertEqual(self.space.search("harbour"), [])

    def test_an_empty_search_is_refused(self):
        with self.assertRaises(workspace.WorkspaceError):
            self.space.search("  ")

    def test_two_identical_files_are_reported_as_duplicates(self):
        self.space.add("a.txt", kind=workspace.TEXT, data=b"same", text="same")
        self.space.add("b.txt", kind=workspace.TEXT, data=b"same", text="same")
        self.assertEqual(len(self.space.duplicates()), 1)


class KeepingTests(Base):
    def test_a_removed_item_is_moved_into_old(self):
        self.space.add("a.txt", kind=workspace.TEXT, data=b"keep me", text="keep me")
        kept = self.space.remove("a.txt")
        self.assertTrue(kept.is_file())
        self.assertEqual(kept.read_bytes(), b"keep me")
        self.assertIn("old", str(kept))
        self.assertEqual(self.space.listing(), [])

    def test_removing_something_that_is_not_there_is_refused(self):
        with self.assertRaises(workspace.WorkspaceError):
            self.space.remove("nothing.txt")

    def test_the_workspace_fingerprint_changes_when_something_is_added(self):
        before = self.space.digest()
        self.space.add("a.txt", kind=workspace.TEXT, data=b"x", text="x")
        self.assertNotEqual(self.space.digest(), before)


if __name__ == "__main__":
    unittest.main()
