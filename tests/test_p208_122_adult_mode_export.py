"""P208.122: a story can be taken out as a file, and exporting removes nothing."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import (
    adult_mode,
    adult_mode_characters as characters,
    adult_mode_export as export,
    adult_mode_storage as storage,
    adult_mode_story as story,
    adult_mode_world as worlds,
)

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        worlds.save(worlds.World(id="salt-coast", name="The Salt Coast", profile_id=PROFILE,
                                 locations=("harbour",), laws=("no night sailing",)))
        characters.save(characters.Character(
            id="mara", name="Mara", age_years=31, role="cartographer", profile_id=PROFILE,
            traits=("patient",), motives=("leave",), speech_style="dry",
            knowledge_limits=("no ending",), relations={}))
        story.create(session_id="s-1", profile_id=PROFILE, world_id="salt-coast",
                     character_ids=("mara",), now=100.0)

    def test_an_empty_session_is_not_exported(self):
        with self.assertRaises(export.ExportError):
            export.export("s-1")

    def test_the_export_holds_the_story_in_order(self):
        story.append("s-1", role="user", text="We leave at dawn.")
        story.append("s-1", role="character", text="Then I will pack.")
        path = export.export("s-1", now=100.0)
        body = path.read_text(encoding="utf-8")
        self.assertIn("The Salt Coast", body)
        self.assertIn("Mara", body)
        self.assertLess(body.index("We leave at dawn."), body.index("Then I will pack."))

    def test_the_export_lives_under_the_mode_root(self):
        story.append("s-1", role="user", text="hello")
        path = export.export("s-1", now=100.0)
        self.assertTrue(storage.is_explicit_path(path))
        self.assertEqual(path.parent, storage.exports_root())

    def test_the_export_file_is_private(self):
        story.append("s-1", role="user", text="hello")
        path = export.export("s-1", now=100.0)
        if os.name != "nt":
            self.assertEqual(oct(path.stat().st_mode & 0o777), oct(0o600))

    def test_exporting_leaves_the_session_alone(self):
        story.append("s-1", role="user", text="hello")
        before = story.load("s-1")
        export.export("s-1", now=100.0)
        after = story.load("s-1")
        self.assertEqual(before.messages, after.messages)

    def test_exports_are_listed(self):
        story.append("s-1", role="user", text="hello")
        path = export.export("s-1", now=100.0)
        self.assertEqual(export.exports(), [path])

    def test_an_unknown_session_is_refused(self):
        with self.assertRaises(story.StoryError):
            export.export("nope")

    def test_exporting_needs_the_mode_unlocked(self):
        story.append("s-1", role="user", text="hello")
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            export.export("s-1")

    def test_the_file_name_carries_no_path_parts(self):
        path = export.export_path("s-1", now=100.0)
        self.assertEqual(path.parent, storage.exports_root())
        self.assertTrue(path.name.startswith("s-1-"))

    def test_checkpoints_appear_in_the_export(self):
        story.append("s-1", role="user", text="hello")
        story.checkpoint("s-1", "before the harbour")
        body = export.export("s-1", now=100.0).read_text(encoding="utf-8")
        self.assertIn("before the harbour", body)


if __name__ == "__main__":
    unittest.main()
