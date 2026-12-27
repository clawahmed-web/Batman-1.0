"""P208.116: a story session is isolated, checkpointed, and a rewrite keeps the original."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import (
    adult_mode,
    adult_mode_characters as characters,
    adult_mode_storage as storage,
    adult_mode_story as story,
    adult_mode_world as worlds,
)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class StoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        worlds.save(worlds.World(id="salt-coast", name="The Salt Coast", profile_id="explicit-jarvis",
                                 locations=("harbour",), laws=("no night sailing",)))
        characters.save(characters.Character(
            id="mara", name="Mara", age_years=31, role="cartographer", profile_id="explicit-jarvis",
            traits=("patient",), motives=("leave",), speech_style="dry",
            knowledge_limits=("no ending",), relations={"ilyas": "friend"}))

    def _open(self, session_id="s-1", **overrides):
        values = dict(session_id=session_id, profile_id="explicit-jarvis",
                      world_id="salt-coast", character_ids=("mara",), now=100.0)
        values.update(overrides)
        return story.create(**values)

    def test_a_session_opens_for_its_world_and_characters(self):
        session = self._open()
        self.assertEqual(session.world_id, "salt-coast")
        self.assertEqual(session.created_at, 100.0)

    def test_a_session_needs_a_character(self):
        with self.assertRaises(story.StoryError):
            self._open(character_ids=())

    def test_a_session_cannot_use_another_profiles_world(self):
        with self.assertRaises(story.StoryError):
            self._open(profile_id="explicit-bruce")

    def test_an_archived_character_cannot_start_a_session(self):
        characters.archive("mara")
        with self.assertRaises(story.StoryError):
            self._open()

    def test_the_same_session_id_cannot_be_reused(self):
        self._open()
        with self.assertRaises(story.StoryError):
            self._open()

    def test_a_message_is_added_in_order(self):
        self._open()
        story.append("s-1", role="user", text="We leave at dawn.")
        session = story.append("s-1", role="character", text="Then I will pack.")
        self.assertEqual([item["text"] for item in session.messages],
                         ["We leave at dawn.", "Then I will pack."])

    def test_an_empty_message_is_refused(self):
        self._open()
        with self.assertRaises(story.StoryError):
            story.append("s-1", role="user", text="   ")

    def test_an_unknown_role_is_refused(self):
        self._open()
        with self.assertRaises(story.StoryError):
            story.append("s-1", role="system", text="hello")

    def test_a_checkpoint_records_where_the_story_is(self):
        self._open()
        story.append("s-1", role="user", text="one")
        session = story.checkpoint("s-1", "before the harbour")
        self.assertEqual(session.checkpoints[0]["at"], 1)
        self.assertEqual(session.checkpoints[0]["label"], "before the harbour")

    def test_a_rewrite_opens_a_branch_and_keeps_the_original(self):
        self._open()
        story.append("s-1", role="user", text="one")
        story.checkpoint("s-1", "start")
        story.append("s-1", role="character", text="two")
        branch = story.rewrite("s-1", checkpoint_label="start", new_session_id="s-1-b")
        self.assertEqual([item["text"] for item in branch.messages], ["one"])
        self.assertEqual(branch.parent, "s-1")
        original = story.load("s-1")
        self.assertEqual([item["text"] for item in original.messages], ["one", "two"])

    def test_a_rewrite_needs_a_real_checkpoint(self):
        self._open()
        with self.assertRaises(story.StoryError):
            story.rewrite("s-1", checkpoint_label="nothing", new_session_id="s-1-b")

    def test_sessions_are_listed_for_their_own_profile_only(self):
        self._open()
        self.assertEqual([row.id for row in story.sessions("explicit-jarvis")], ["s-1"])
        self.assertEqual(story.sessions("explicit-bruce"), [])

    def test_sessions_live_under_the_mode_root(self):
        self._open()
        self.assertTrue(storage.is_explicit_path(story.sessions_root() / "s-1.json"))

    def test_the_session_file_is_private(self):
        self._open()
        path = story.sessions_root() / "s-1.json"
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_a_session_needs_the_mode_unlocked(self):
        self._open()
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            story.load("s-1")


if __name__ == "__main__":
    unittest.main()
