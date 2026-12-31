"""The person's character is recorded, and the rule that protects it is applied.

Ahmed's order of 31 Dec: record whose character it is first, then wire the rule. Both halves are here:
the story session keeps the answer, and taking a turn refuses to let the assistant write the person's
character.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_story as story, adult_mode_turns as turns

# The GUI half needs Qt; the runner that runs the whole tree has none, and every other GUI test there
# skips rather than fails. control-01-wired installs Qt and runs it for real.
HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; control-01-wired installs it")


class FakeBackend:
    """A local backend that would answer, so a refusal has to come from the rule, not a failure."""

    def __init__(self):
        from core.adult_mode_provider import ProviderDescriptor, ProviderResult

        self._result = ProviderResult
        self.descriptor = ProviderDescriptor(name="fake-local", local=True, requires_download=False)
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        return self._result(text="a reply", tokens=2, finish_reason="stop")


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        # Locking in cleanup is not tidiness: the mode's open state is global, and a test that
        # leaves it open changes what every later suite sees.
        self.addCleanup(adult_mode.lock)


class SessionRecordTests(Base):
    def test_the_session_keeps_which_character_is_the_persons(self):
        from core import adult_mode_characters as characters, adult_mode_world as world

        character = characters.Character(
            id="mira", name="Mira", age_years=31, role="the one he meets", profile_id="explicit-jarvis",
            traits=("careful",), motives=("to get home",), speech_style="short",
            knowledge_limits=("the harbour",), relations={})
        characters.save(character)
        world.save(world.World(id="salt-coast", name="Salt Coast", profile_id="explicit-jarvis",
                               locations=("harbour",), factions=(), laws=("no open flame",)))
        story.create(session_id="s-1", profile_id="explicit-jarvis", world_id="salt-coast",
                     character_ids=("mira",))
        updated = story.set_person_character("s-1", "mira")
        self.assertEqual(updated.person_character, "mira")
        self.assertEqual(story.load("s-1").person_character, "mira")

    def test_a_character_that_is_not_in_the_story_is_refused(self):
        from core import adult_mode_characters as characters, adult_mode_world as world

        characters.save(characters.Character(
            id="mira", name="Mira", age_years=31, role="r", profile_id="explicit-jarvis",
            traits=("careful",), motives=("m",), speech_style="short",
            knowledge_limits=("k",), relations={}))
        world.save(world.World(id="salt-coast", name="Salt Coast", profile_id="explicit-jarvis",
                               locations=("harbour",), factions=(), laws=("no open flame",)))
        story.create(session_id="s-1", profile_id="explicit-jarvis", world_id="salt-coast",
                     character_ids=("mira",))
        with self.assertRaises(story.StoryError):
            story.set_person_character("s-1", "someone-else")


class TurnRuleTests(Base):
    def build(self):
        from core import adult_mode_characters as characters, adult_mode_world as world

        characters.save(characters.Character(
            id="mira", name="Mira", age_years=31, role="r", profile_id="explicit-jarvis",
            traits=("careful",), motives=("m",), speech_style="short",
            knowledge_limits=("k",), relations={}))
        characters.save(characters.Character(
            id="sailor", name="Sailor", age_years=44, role="r", profile_id="explicit-jarvis",
            traits=("gruff",), motives=("m",), speech_style="short",
            knowledge_limits=("k",), relations={}))
        world.save(world.World(id="salt-coast", name="Salt Coast", profile_id="explicit-jarvis",
                               locations=("harbour",), factions=(), laws=("no open flame",)))
        story.create(session_id="s-1", profile_id="explicit-jarvis", world_id="salt-coast",
                     character_ids=("mira", "sailor"))
        story.set_person_character("s-1", "mira")

    def test_the_assistant_does_not_write_the_persons_character(self):
        self.build()
        backend = FakeBackend()
        result = turns.take_turn(backend, session_id="s-1", character_id="mira",
                                 user_text="I walk to the harbour", model_id="m")
        self.assertFalse(result["ok"])
        self.assertIn("your character", result["error"])
        self.assertEqual(backend.calls, 0)

    def test_another_character_is_still_written(self):
        self.build()
        backend = FakeBackend()
        result = turns.take_turn(backend, session_id="s-1", character_id="sailor",
                                 user_text="I walk to the harbour", model_id="m")
        # the backend is a stub; what matters is that the rule let the turn through to it
        self.assertEqual(backend.calls, 1)
        self.assertIn("ok", result)


@NEEDS_QT
class StudioChoiceTests(unittest.TestCase):
    """The screen offers the choice and records it; nothing is claimed on the person's behalf."""

    def test_the_studio_has_the_choice_and_defaults_to_playing_yourself(self):
        import inspect

        from gui import adult_mode_studio as studio_module

        source = inspect.getsource(studio_module.AdultModeStudio._build)
        self.assertIn("studio_play_as", source)
        self.assertIn("studio_play_self", source)
        ensure = inspect.getsource(studio_module.AdultModeStudio._ensure_session)
        self.assertIn("set_person_character", ensure)
        self.assertIn("if chosen:", ensure)


if __name__ == "__main__":
    unittest.main()
