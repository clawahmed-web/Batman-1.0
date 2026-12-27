"""P208.118: one story turn builds its prompt from the right layers, and keeps only real turns."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import (
    adult_mode,
    adult_mode_characters as characters,
    adult_mode_memory as memory,
    adult_mode_provider as provider,
    adult_mode_storage as storage,
    adult_mode_story as story,
    adult_mode_turns as turns,
    adult_mode_world as worlds,
)

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class TurnTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.world = worlds.World(id="salt-coast", name="The Salt Coast", profile_id=PROFILE,
                                  locations=("harbour", "lighthouse"),
                                  laws=("no one sails at night",),
                                  scene={"location": "harbour", "present": ("Mara",)})
        worlds.save(self.world)
        self.character = characters.Character(
            id="mara", name="Mara", age_years=31, role="cartographer", profile_id=PROFILE,
            traits=("patient",), motives=("find the lost coast",), speech_style="short, dry",
            knowledge_limits=("does not know the ending",), relations={"ilyas": "old friend"})
        characters.save(self.character)
        story.create(session_id="s-1", profile_id=PROFILE, world_id="salt-coast",
                     character_ids=("mara",), now=100.0)

    def _prompt(self, memories=()):
        return turns.build_prompt(story.load("s-1"), self.world, self.character, list(memories))

    def test_the_prompt_carries_the_character_identity(self):
        prompt = self._prompt()
        self.assertIn("Mara", prompt)
        self.assertIn("31 years old", prompt)
        self.assertIn("short, dry", prompt)

    def test_the_prompt_carries_the_worlds_laws_and_scene(self):
        prompt = self._prompt()
        self.assertIn("no one sails at night", prompt)
        self.assertIn("harbour", prompt)

    def test_the_prompt_carries_the_relations(self):
        self.assertIn("ilyas: old friend", self._prompt())

    def test_a_canon_fact_is_in_the_prompt(self):
        item = memory.MemoryItem(id="harbour-closed", layer="canon", text="the harbour closed",
                                 source="owner", profile_id=PROFILE, created_at=100.0)
        self.assertIn("the harbour closed", self._prompt([item]))

    def test_an_inference_is_left_out_of_the_prompt(self):
        item = memory.MemoryItem(id="maybe-guild", layer="inference", text="the guild lied",
                                 source="model", profile_id=PROFILE, created_at=100.0,
                                 confidence=0.3)
        self.assertNotIn("the guild lied", self._prompt([item]))

    def test_a_turn_keeps_the_users_words_and_the_reply(self):
        backend = provider.FakeBackend(replies=("Then we wait for the tide.",))
        result = turns.take_turn(backend, session_id="s-1", character_id="mara",
                                 user_text="We should leave now.", model_id="m")
        self.assertTrue(result["ok"])
        self.assertEqual(result["reply"], "Then we wait for the tide.")
        messages = story.load("s-1").messages
        self.assertEqual([item["text"] for item in messages],
                         ["We should leave now.", "Then we wait for the tide."])
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "character")

    def test_a_failed_turn_writes_nothing(self):
        backend = provider.FakeBackend(fail_with="engine stopped")
        result = turns.take_turn(backend, session_id="s-1", character_id="mara",
                                 user_text="Hello", model_id="m")
        self.assertFalse(result["ok"])
        self.assertEqual(story.load("s-1").messages, ())

    def test_the_turn_is_measured(self):
        backend = provider.FakeBackend(replies=("a reply",))
        turns.take_turn(backend, session_id="s-1", character_id="mara",
                        user_text="Hello", model_id="tiny-story-1b")
        from core import adult_mode_metrics as metrics
        self.assertEqual(metrics.rows()[-1].model_id, "tiny-story-1b")

    def test_a_character_outside_the_story_is_refused(self):
        with self.assertRaises(turns.TurnError):
            turns.take_turn(provider.FakeBackend(), session_id="s-1", character_id="ilyas",
                            user_text="Hello", model_id="m")

    def test_a_turn_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            turns.take_turn(provider.FakeBackend(), session_id="s-1", character_id="mara",
                            user_text="Hello", model_id="m")

    def test_the_backend_receives_the_prompt_with_the_users_words(self):
        backend = provider.FakeBackend(replies=("ok",))
        turns.take_turn(backend, session_id="s-1", character_id="mara",
                        user_text="We should leave now.", model_id="m")
        self.assertIn("We should leave now.", backend.requests[0].text)
        self.assertIn("Mara", backend.requests[0].text)


if __name__ == "__main__":
    unittest.main()
