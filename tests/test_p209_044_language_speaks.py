"""A stored language is spoken, not just written down.

The store keeps one language per assistant. This is the half that makes it matter: an Edge voice
speaks one language each, so the language is honoured by choosing the voice, and the pipeline asks
for the assistant's own language before the one the microphone happened to hear. Nothing here
reaches the network - the catalogue and the synthesiser are both faked, which is the only way to
test this without an account, a connection and a voice package.
"""
from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

from providers import engine_pipeline, tts_edge

ROWS = [
    {"id": "ar-SA-HamedNeural", "locale": "ar-SA", "name": "Microsoft Hamed", "gender": "Male"},
    {"id": "ar-EG-SalmaNeural", "locale": "ar-EG", "name": "Microsoft Salma", "gender": "Female"},
    {"id": "en-GB-RyanNeural", "locale": "en-GB", "name": "Microsoft Ryan", "gender": "Male"},
    {"id": "en-US-AriaNeural", "locale": "en-US", "name": "Microsoft Aria", "gender": "Female"},
]


class TheVoiceForALanguageTests(unittest.TestCase):
    """Which voice a language gets, and what happens when the catalogue has none."""

    def test_the_languages_usual_region_wins(self):
        self.assertEqual(tts_edge.voice_for_language("ar", ROWS), "ar-EG-SalmaNeural")

    def test_a_full_tag_still_finds_the_language(self):
        self.assertEqual(tts_edge.voice_for_language("AR-eg", ROWS), "ar-EG-SalmaNeural")

    def test_english_is_british_by_default(self):
        self.assertEqual(tts_edge.voice_for_language("en", ROWS), "en-GB-RyanNeural")

    def test_any_region_serves_when_the_usual_one_is_missing(self):
        self.assertEqual(tts_edge.voice_for_language("en", ROWS[2:3]), "en-GB-RyanNeural")
        self.assertEqual(tts_edge.voice_for_language("ar", ROWS[:1]), "ar-SA-HamedNeural")

    def test_a_language_the_catalogue_cannot_speak_gets_no_voice(self):
        self.assertEqual(tts_edge.voice_for_language("fr", ROWS), "",
                         "an unavailable language must leave the default voice alone, not fail")

    def test_nonsense_is_not_a_language(self):
        self.assertEqual(tts_edge.voice_for_language("!!", ROWS), "")
        self.assertEqual(tts_edge.voice_for_language("", ROWS), "")

    def test_the_region_a_language_is_spoken_in_is_known_by_name(self):
        self.assertEqual(tts_edge.preferred_locale("ar"), "ar-eg")
        self.assertEqual(tts_edge.region_name("ar-eg"), "Egypt")
        self.assertEqual(tts_edge.region_name("en-GB"), "the United Kingdom")

    def test_an_unknown_region_keeps_its_tag_rather_than_inventing_a_place(self):
        self.assertEqual(tts_edge.region_name("xx-yy"), "XX-YY")

    def test_a_dialect_is_its_own_voice(self):
        self.assertEqual(tts_edge.voice_for_language("ar-EG", ROWS), "ar-EG-SalmaNeural")
        self.assertEqual(tts_edge.voice_for_language("ar-SA", ROWS), "ar-SA-HamedNeural")

    def test_a_dialect_the_catalogue_lacks_falls_back_to_the_language(self):
        self.assertEqual(tts_edge.voice_for_language("ar-MA", ROWS), "ar-EG-SalmaNeural")

    def test_the_regions_a_language_is_published_in_are_listed_usual_first(self):
        self.assertEqual(tts_edge.regions_for("ar", ROWS),
                         [("ar-eg", "Egypt"), ("ar-sa", "Saudi Arabia")])

    def test_a_language_with_no_published_region_lists_nothing(self):
        self.assertEqual(tts_edge.regions_for("fr", ROWS), [])

    def test_the_same_language_always_gets_the_same_voice(self):
        self.assertEqual(tts_edge.voice_for_language("ar", ROWS),
                         tts_edge.voice_for_language("ar", list(reversed(ROWS))))


class TheEdgeVoiceTests(unittest.TestCase):
    """The voice that actually speaks."""

    def spoken_with(self, language="", voice=""):
        """Run one utterance and return the voice id the synthesiser was handed."""
        provider = tts_edge.EdgeTTS({"voice": "en-GB-RyanNeural"})
        used = []

        async def fake_sentence(text, chosen, rate=""):
            used.append(chosen)
            return b"\x00\x00"

        async def run():
            async for _ in provider.speak("hello", voice=voice, language=language):
                pass

        with patch.object(tts_edge, "catalog", return_value=ROWS), \
                patch.object(tts_edge.EdgeTTS, "_sentence", staticmethod(fake_sentence)), \
                patch.object(tts_edge.audio, "chunk", lambda pcm: [pcm]):
            asyncio.run(run())
        return used[0] if used else ""

    def test_a_stored_language_is_the_voice_that_speaks(self):
        self.assertEqual(self.spoken_with(language="ar"), "ar-EG-SalmaNeural")

    def test_an_explicit_voice_beats_the_language(self):
        self.assertEqual(self.spoken_with(language="ar", voice="en-US-AriaNeural"),
                         "en-US-AriaNeural")

    def test_no_language_leaves_the_default_voice(self):
        self.assertEqual(self.spoken_with(), "en-GB-RyanNeural")

    def test_an_unavailable_language_does_not_silence_the_voice(self):
        self.assertEqual(self.spoken_with(language="fr"), "en-GB-RyanNeural")

    def test_the_last_voice_is_recorded_for_diagnostics(self):
        provider = tts_edge.EdgeTTS({"voice": "en-GB-RyanNeural"})

        async def fake_sentence(text, chosen, rate=""):
            return b"\x00\x00"

        async def run():
            async for _ in provider.speak("hello", language="ar"):
                pass

        with patch.object(tts_edge, "catalog", return_value=ROWS), \
                patch.object(tts_edge.EdgeTTS, "_sentence", staticmethod(fake_sentence)), \
                patch.object(tts_edge.audio, "chunk", lambda pcm: [pcm]):
            asyncio.run(run())
        self.assertEqual(provider.last_voice, "ar-EG-SalmaNeural")


class _Voice:
    """A voice that can and cannot be told a language."""

    def __init__(self, takes_language: bool):
        if takes_language:
            self.speak = self._speak_with_language
        else:
            self.speak = self._speak_plain

    def _speak_with_language(self, text, language=""):
        return iter(())

    def _speak_plain(self, text):
        return iter(())


class ThePipelineChoiceTests(unittest.TestCase):
    """Whose language is asked for: the assistant's, or the one that was heard."""

    def test_the_assistants_own_language_wins_over_what_was_heard(self):
        self.assertEqual(
            engine_pipeline._language_for_speech(_Voice(True), "en", "ar"), "ar")

    def test_with_nothing_stored_the_voice_follows_what_it_heard(self):
        self.assertEqual(
            engine_pipeline._language_for_speech(_Voice(True), "en", ""), "en")

    def test_nothing_is_asked_for_when_nothing_was_stored_or_heard(self):
        self.assertEqual(engine_pipeline._language_for_speech(_Voice(True), "", ""), "")

    def test_a_voice_that_cannot_take_a_language_is_never_handed_one(self):
        self.assertEqual(engine_pipeline._language_for_speech(_Voice(False), "en", "ar"), "")

    def test_an_edge_voice_accepts_a_language_now(self):
        self.assertTrue(engine_pipeline._accepts_language(tts_edge.EdgeTTS({})))
