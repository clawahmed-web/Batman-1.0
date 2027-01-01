import asyncio
import sys
import types
import unittest
from unittest.mock import patch

from providers import tts_edge, registry


async def _collect(stream):
    return [chunk async for chunk in stream]


class EdgeVoiceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.cache = patch.object(tts_edge, "_voice_rows", None)
        self.cache.start()
        self.addCleanup(self.cache.stop)

    def test_alfred_default_is_british_english_male_voice(self):
        self.assertEqual(tts_edge.DEFAULT_VOICE, "en-GB-RyanNeural")
        self.assertIn("British English", tts_edge.PROVIDER["needs"][0].hint)

    def test_engine_accepts_a_per_utterance_voice_override(self):
        import inspect
        self.assertIn("voice", inspect.signature(tts_edge.EdgeTTS.speak).parameters)

    def test_engine_uses_british_default_when_no_voice_is_saved(self):
        engine = tts_edge.EdgeTTS({})
        self.assertEqual(engine.voice, "en-GB-RyanNeural")

    def test_british_default_tracks_live_catalogue_voice_id_changes(self):
        rows = [
            {"id": "ar-EG-SalmaNeural", "locale": "ar-EG",
             "gender": "Female", "name": "Salma"},
            {"id": "en-GB-LibbyNeural", "locale": "en-GB",
             "gender": "Female", "name": "Libby"},
            {"id": "en-GB-ThomasNeural", "locale": "en-GB",
             "gender": "Male", "name": "Thomas"},
        ]
        self.assertEqual(tts_edge.british_voice(rows), "en-GB-ThomasNeural")

    def test_british_default_prefers_ryan_when_still_published(self):
        rows = [{"id": "en-GB-RyanNeural", "locale": "en-GB",
                 "gender": "Male", "name": "Ryan"}]
        self.assertEqual(tts_edge.british_voice(rows), "en-GB-RyanNeural")

    def test_british_default_fails_clearly_when_catalogue_has_no_british_voice(self):
        with self.assertRaisesRegex(RuntimeError, "no British English voice"):
            tts_edge.british_voice([
                {"id": "ar-EG-SalmaNeural", "locale": "ar-EG",
                 "gender": "Female", "name": "Salma"},
            ])

    def test_speak_resolves_any_retired_saved_voice_to_live_british_voice(self):
        selected = []

        async def fake_sentence(text, voice, rate=""):
            selected.append(voice)
            return b"pcm"

        engine = tts_edge.EdgeTTS({"voice": "en-GB-OldVoiceNeural"})
        rows = [
            {"id": "en-GB-ThomasNeural", "locale": "en-GB",
             "gender": "Male", "name": "Thomas"},
        ]
        with patch.object(tts_edge, "catalog", return_value=rows), \
             patch.object(engine, "_sentence", side_effect=fake_sentence), \
             patch.object(tts_edge.audio, "chunk", return_value=[b"pcm-chunk"]):
            result = asyncio.run(_collect(engine.speak("Hello.", voice="en-GB-RyanNeural")))

        self.assertEqual(result, [b"pcm-chunk"])
        self.assertEqual(selected, ["en-GB-ThomasNeural"])
        self.assertEqual(engine.last_voice, "en-GB-ThomasNeural")

    def test_voice_metadata_keeps_locale_and_gender(self):
        row = tts_edge._normalise_voice({
            "ShortName": "en-GB-RyanNeural",
            "Locale": "en-GB",
            "Gender": "Male",
            "FriendlyName": "Ryan",
        })
        self.assertEqual(row["id"], "en-GB-RyanNeural")
        self.assertEqual(row["locale"], "en-GB")
        self.assertEqual(row["gender"], "Male")
        self.assertIn("en-GB", row["label"])

    def test_catalog_choices_are_real_cached_voice_ids(self):
        rows = [
            {"id": "en-GB-RyanNeural", "locale": "en-GB", "gender": "Male",
             "name": "Ryan", "label": "Ryan · en-GB · Male"},
            {"id": "ar-EG-SalmaNeural", "locale": "ar-EG", "gender": "Female",
             "name": "Salma", "label": "Salma · ar-EG · Female"},
        ]
        with patch.object(tts_edge, "_voice_rows", rows):
            self.assertEqual(
                set(tts_edge.choices_for("voice")),
                {("en-GB-RyanNeural", "Ryan · en-GB · Male"),
                 ("ar-EG-SalmaNeural", "Salma · ar-EG · Female")},
            )
            details = tts_edge.voice_details()
            self.assertEqual(len(details), 2)
            self.assertEqual({row["locale"] for row in details}, {"en-GB", "ar-EG"})

    def test_sentence_uses_current_edge_tts_communicate_signature(self):
        calls = {}

        class FakeCommunicate:
            def __init__(self, text, voice, *, rate, volume):
                calls.update(text=text, voice=voice, rate=rate, volume=volume)

            async def stream(self):
                yield {"type": "audio", "data": b"fake-mp3"}

        fake_module = types.SimpleNamespace(Communicate=FakeCommunicate)
        engine = tts_edge.EdgeTTS({"rate": "+5%", "volume": "-2%"})
        with patch.dict(sys.modules, {"edge_tts": fake_module}), \
             patch.object(tts_edge, "_decode_mp3", return_value=b"pcm-data"):
            result = asyncio.run(engine._sentence("Hello", "en-GB-LibbyNeural"))

        self.assertEqual(result, b"pcm-data")
        self.assertEqual(calls, {
            "text": "Hello", "voice": "en-GB-LibbyNeural",
            "rate": "+5%", "volume": "-2%",
        })

    def test_invalid_upstream_voice_rows_are_discarded(self):
        with self.assertRaises(ValueError):
            tts_edge._normalise_voice({"ShortName": "../bad", "Locale": "en-GB"})

    def test_provider_is_registered_as_no_key_online_service(self):
        self.assertEqual(tts_edge.PROVIDER["id"], "edge_tts")
        entry = tts_edge.PROVIDER["catalog"][0]
        self.assertFalse(entry["local"])
        self.assertTrue(entry["no_key"])
        self.assertEqual(set(tts_edge.PROVIDER["requires"]),
                         {"edge_tts", "av", "numpy"})
        self.assertIn("numpy", tts_edge.PROVIDER["install"])
        self.assertEqual(tts_edge.PROVIDER["needs"][0].default,
                         "en-GB-RyanNeural")
        self.assertEqual(registry.missing_fields("edge_tts", {}), [])


if __name__ == "__main__":
    unittest.main()
