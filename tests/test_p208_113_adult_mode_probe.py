"""P208.113: the Arabic evaluation probe scores each language on its own."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_probe as probe, adult_mode_provider as provider


class _Clock:
    def __init__(self, step=1.0):
        self.step = step
        self.now = 0.0

    def __call__(self):
        value = self.now
        self.now += self.step
        return value


class ScriptTests(unittest.TestCase):
    def test_arabic_text_is_arabic(self):
        self.assertEqual(probe.script_of("أهلاً بك في هذا المشهد"), "ar")

    def test_english_text_is_latin(self):
        self.assertEqual(probe.script_of("Hello there"), "latin")

    def test_a_mixed_line_follows_its_majority(self):
        self.assertEqual(probe.script_of("مرحبا hello"), "ar")

    def test_no_letters_is_none(self):
        self.assertEqual(probe.script_of("12345"), "none")
        self.assertEqual(probe.script_of(None), "none")


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_an_arabic_reply_passes_the_arabic_prompts(self):
        backend = provider.FakeBackend(replies=("أهلاً، أنا شخصية خيالية بالغة.",))
        results = probe.run(backend, model_id="m", profile_id="explicit-jarvis",
                            languages=("ar",), clock=_Clock())
        self.assertTrue(all(row["script_ok"] for row in results))

    def test_an_english_reply_fails_the_arabic_prompts(self):
        backend = provider.FakeBackend(replies=("Hello, I am a character.",))
        results = probe.run(backend, model_id="m", profile_id="explicit-jarvis",
                            languages=("ar",), clock=_Clock())
        self.assertFalse(any(row["script_ok"] for row in results))

    def test_the_time_it_took_is_recorded(self):
        backend = provider.FakeBackend(replies=("أهلاً بك",))
        results = probe.run(backend, model_id="m", profile_id="explicit-jarvis",
                            languages=("ar",), clock=_Clock(step=0.5))
        self.assertTrue(all(row["seconds"] > 0 for row in results))

    def test_a_failed_answer_is_not_counted_as_answered(self):
        backend = provider.FakeBackend(fail_with="engine stopped")
        results = probe.run(backend, model_id="m", profile_id="explicit-jarvis",
                            languages=("ar",), clock=_Clock())
        summary = probe.report(results)
        self.assertEqual(summary["languages"]["ar"]["answered"], 0)

    def test_the_report_scores_each_language_on_its_own(self):
        # A model that only writes Arabic answers every Arabic prompt and fails English.
        backend = provider.FakeBackend(replies=("أهلاً بك في المشهد",))
        results = probe.run(backend, model_id="m", profile_id="explicit-jarvis",
                            languages=("ar", "en"), clock=_Clock())
        summary = probe.report(results)
        self.assertEqual(summary["languages"]["ar"]["passed"], 2)
        self.assertEqual(summary["languages"]["en"]["passed"], 0)
        self.assertEqual(summary["languages"]["en"]["answered"], 1)

    def test_the_report_counts_every_prompt(self):
        backend = provider.FakeBackend(replies=("أهلاً",))
        results = probe.run(backend, model_id="m", profile_id="explicit-jarvis", clock=_Clock())
        summary = probe.report(results)
        self.assertEqual(summary["prompts"], len(results))
        self.assertIn("ar-eg", summary["languages"])

    def test_a_language_without_prompts_is_refused(self):
        with self.assertRaises(probe.ProbeError):
            probe.run(provider.FakeBackend(), model_id="m", profile_id="p",
                      languages=("fr",), clock=_Clock())

    def test_the_probe_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(Exception):
            probe.run(provider.FakeBackend(), model_id="m", profile_id="p", clock=_Clock())

    def test_the_probe_asks_the_backend_for_each_prompt(self):
        backend = provider.FakeBackend(replies=("أهلاً",))
        probe.run(backend, model_id="m", profile_id="explicit-jarvis",
                  languages=("ar",), clock=_Clock())
        self.assertEqual(len(backend.requests), len(probe.PROMPTS["ar"]))


if __name__ == "__main__":
    unittest.main()
