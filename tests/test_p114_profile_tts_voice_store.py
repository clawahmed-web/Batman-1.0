import asyncio
import json
import threading
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import profile_tts_voice_store as store
from providers import engine_pipeline


class ProfileTTSVoiceStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "batman_profile_tts_voices.json"
        self.path_patch = patch.object(store, "_store_path", return_value=self.path)
        self.profile_patch = patch.object(
            store, "_validated_profiles",
            return_value={"alfred": object(), "edith": object(), "jarvis": object(), "scout": object()},
        )
        self.path_patch.start()
        self.profile_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.addCleanup(self.profile_patch.stop)
        self.addCleanup(self.temp.cleanup)

    def test_voice_overrides_are_isolated_by_assistant(self):
        store.save_profile_tts_voice("alfred", "en-GB-RyanNeural")
        store.save_profile_tts_voice("edith", "en-US-AnaNeural")
        self.assertEqual(store.get_profile_tts_voice("alfred"), "en-GB-RyanNeural")
        self.assertEqual(store.get_profile_tts_voice("edith"), "en-US-AnaNeural")
        self.assertEqual(store.get_profile_tts_voice("jarvis"), "")

    def test_custom_profile_can_keep_its_own_edge_voice(self):
        store.save_profile_tts_voice("scout", "en-AU-WilliamNeural")
        self.assertEqual(store.get_profile_tts_voice("scout"), "en-AU-WilliamNeural")
        self.assertEqual(store.get_profile_tts_voice("alfred"), "")

    def test_clear_returns_only_that_profile_to_provider_default(self):
        store.save_profile_tts_voice("alfred", "en-GB-RyanNeural")
        store.save_profile_tts_voice("edith", "en-US-AnaNeural")
        store.clear_profile_tts_voice("alfred")
        self.assertEqual(store.get_profile_tts_voice("alfred"), "")
        self.assertEqual(store.get_profile_tts_voice("edith"), "en-US-AnaNeural")

    def test_unknown_profile_and_provider_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown assistant"):
            store.save_profile_tts_voice("not-a-profile", "en-GB-RyanNeural")
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            store.save_profile_tts_voice("alfred", "en-GB-RyanNeural", "other_tts")

    def test_invalid_voice_id_is_rejected(self):
        for voice in ("", "../voice", "voice with spaces", "x" * 81):
            with self.subTest(voice=voice), self.assertRaises(ValueError):
                store.save_profile_tts_voice("alfred", voice)

    def test_corrupt_existing_file_is_preserved_on_write(self):
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "existing file was preserved"):
            store.save_profile_tts_voice("alfred", "en-GB-RyanNeural")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_unrecognised_stored_profile_is_rejected_without_overwrite(self):
        self.path.write_text(json.dumps({"intruder": {"edge_tts": "en-GB-RyanNeural"}}),
                             encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "existing file was preserved"):
            store.save_profile_tts_voice("alfred", "en-GB-RyanNeural")


class EdgeVoicePrefetchTests(unittest.TestCase):
    def test_all_waiting_settings_panels_receive_catalogue_ready(self):
        started = threading.Event()
        release = threading.Event()
        finished = threading.Event()
        notified = []

        async def slow_catalogue():
            started.set()
            await asyncio.to_thread(release.wait, 5)
            return [{"id": "en-GB-RyanNeural", "label": "Ryan · en-GB · Male"}]

        with (
            patch("providers.tts_edge._voice_rows", None),
            patch("providers.tts_edge._fetching", False),
            patch("providers.tts_edge._voice_callbacks", []),
            patch("providers.tts_edge._fetch_voice_rows", side_effect=slow_catalogue),
        ):
            from providers import tts_edge
            tts_edge.prefetch(lambda: notified.append("first"))
            self.assertTrue(started.wait(2))
            tts_edge.prefetch(lambda: notified.append("second"))

            def wait_for_callbacks():
                for _ in range(100):
                    if len(notified) == 2:
                        finished.set()
                        return
                    threading.Event().wait(0.02)

            watcher = threading.Thread(target=wait_for_callbacks, daemon=True)
            watcher.start()
            release.set()
            self.assertTrue(finished.wait(3))

        self.assertCountEqual(notified, ["first", "second"])

    def test_catalogue_failure_notifies_panels_and_resets_fetch_state(self):
        from providers import tts_edge

        notified = threading.Event()
        with (
            patch.object(tts_edge, "_voice_rows", None),
            patch.object(tts_edge, "_fetching", False),
            patch.object(tts_edge, "_voice_callbacks", []),
            patch.object(tts_edge, "_fetch_voice_rows", side_effect=RuntimeError("offline")),
        ):
            tts_edge.prefetch(notified.set)
            self.assertTrue(notified.wait(2))
            self.assertFalse(tts_edge._fetching)
            self.assertEqual(tts_edge._voice_callbacks, [])

    def test_catalogue_can_be_retried_after_an_offline_failure(self):
        from providers import tts_edge

        first_notified = threading.Event()
        second_notified = threading.Event()
        attempts = []

        async def flaky_catalogue():
            attempts.append("attempt")
            if len(attempts) == 1:
                raise RuntimeError("offline")
            return [{
                "id": "en-GB-RyanNeural",
                "locale": "en-GB",
                "gender": "Male",
                "name": "Ryan",
                "label": "Ryan · en-GB · Male",
            }]

        with (
            patch.object(tts_edge, "_voice_rows", None),
            patch.object(tts_edge, "_fetching", False),
            patch.object(tts_edge, "_voice_callbacks", []),
            patch.object(tts_edge, "_fetch_voice_rows", side_effect=flaky_catalogue),
        ):
            tts_edge.prefetch(first_notified.set)
            self.assertTrue(first_notified.wait(2))
            tts_edge.prefetch(second_notified.set)
            self.assertTrue(second_notified.wait(2))
            self.assertEqual(len(attempts), 2)
            self.assertEqual(
                tts_edge.choices_for("voice"),
                (("en-GB-RyanNeural", "Ryan · en-GB · Male"),),
            )

    def test_cached_catalogue_notifies_new_panel_without_refetching(self):
        from providers import tts_edge

        notified = []
        rows = [{"id": "en-GB-RyanNeural", "label": "Ryan · en-GB · Male"}]
        with patch.object(tts_edge, "_voice_rows", rows), patch.object(
            tts_edge, "_fetch_voice_rows"
        ) as fetch:
            tts_edge.prefetch(lambda: notified.append("ready"))

        self.assertEqual(notified, ["ready"])
        fetch.assert_not_called()

    def test_one_ready_callback_failure_does_not_block_other_panels(self):
        from providers import tts_edge

        notified = []
        rows = [{"id": "en-GB-RyanNeural", "label": "Ryan · en-GB · Male"}]

        def fail():
            raise RuntimeError("panel was closed")

        with patch.object(tts_edge, "_voice_rows", rows):
            tts_edge.prefetch(fail)
            tts_edge.prefetch(lambda: notified.append("second"))

        self.assertEqual(notified, ["second"])


class PipelineVoiceRoutingTests(unittest.TestCase):
    def test_edge_tts_gets_active_profile_voice_override(self):
        from types import SimpleNamespace

        captured = {}

        class FakeEdgeTTS:
            async def speak(self, text, voice="", language=""):
                captured.update(text=text, voice=voice, language=language)
                yield b"pcm"

        FakeEdgeTTS.__module__ = "providers.tts_edge"
        engine = engine_pipeline.PipelineEngine(llm=object(), tts=FakeEdgeTTS())
        with (
            patch("core.runtime_identity.runtime_profile",
                  return_value=SimpleNamespace(id="edith")),
            patch("core.profile_tts_voice_store.get_profile_tts_voice",
                  return_value="ar-EG-SalmaNeural") as get_voice,
        ):
            asyncio.run(engine._speak("Hello Batman."))

        self.assertEqual(captured["voice"], "ar-EG-SalmaNeural")
        get_voice.assert_called_once_with("edith", "edge_tts")
        self.assertFalse(engine._queue.empty())

    def test_non_edge_provider_is_not_given_edge_voice_override(self):
        captured = {}

        class OtherTTS:
            async def speak(self, text):
                captured["text"] = text
                yield b"pcm"

        engine = engine_pipeline.PipelineEngine(llm=object(), tts=OtherTTS())
        with (
            patch("core.runtime_identity.runtime_profile") as profile,
            patch("core.profile_tts_voice_store.get_profile_tts_voice") as get_voice,
        ):
            asyncio.run(engine._speak("Hello Batman."))

        profile.assert_not_called()
        get_voice.assert_not_called()
        self.assertEqual(captured["text"], "Hello Batman.")

    def test_named_argument_introspection(self):
        class AcceptsVoice:
            async def speak(self, text, voice="", language=""):
                yield b"pcm"

        class NoVoice:
            async def speak(self, text):
                yield b"pcm"

        self.assertTrue(engine_pipeline._accepts_argument(AcceptsVoice(), "voice"))
        self.assertFalse(engine_pipeline._accepts_argument(NoVoice(), "voice"))


if __name__ == "__main__":
    unittest.main()
