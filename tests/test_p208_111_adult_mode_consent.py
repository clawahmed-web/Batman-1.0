"""P208.111: a model runs only after the user agreed to what they were shown."""
import hashlib
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_consent as consent, adult_mode_models as models, adult_mode_storage as storage


def _entry(**overrides):
    values = dict(
        id="tiny-story-1b",
        publisher="example",
        revision="r1",
        file_name="tiny-story-1b.gguf",
        quantization="Q4_K_M",
        size_bytes=7,
        sha256=hashlib.sha256(b"weights").hexdigest(),
        architecture="llama",
        tokenizer="sentencepiece",
        chat_template="chatml",
        languages=("ar", "en"),
        context_tokens=8192,
        license="apache-2.0",
    )
    values.update(overrides)
    return models.ModelEntry(**values)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ConsentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_nothing_is_agreed_before_the_user_says_so(self):
        self.assertFalse(consent.accepted(_entry()))
        with self.assertRaises(consent.ConsentError):
            consent.require(_entry(), profile_id="explicit-jarvis")

    def test_the_record_keeps_what_the_user_was_shown(self):
        record = consent.record(_entry(), profile_id="explicit-jarvis", now=100.0)
        self.assertEqual(record.license, "apache-2.0")
        self.assertEqual(record.size_bytes, 7)
        self.assertIn("example", record.name)
        self.assertEqual(record.accepted_at, 100.0)

    def test_after_agreeing_the_model_passes_the_gate(self):
        consent.record(_entry(), profile_id="explicit-jarvis")
        self.assertTrue(consent.accepted(_entry()))
        consent.require(_entry(), profile_id="explicit-jarvis")

    def test_a_changed_file_needs_a_fresh_agreement(self):
        consent.record(_entry(), profile_id="explicit-jarvis")
        changed = _entry(sha256=hashlib.sha256(b"other").hexdigest())
        self.assertFalse(consent.accepted(changed))
        with self.assertRaises(consent.ConsentError):
            consent.require(changed, profile_id="explicit-jarvis")

    def test_another_profile_cannot_use_the_agreement(self):
        consent.record(_entry(), profile_id="explicit-jarvis")
        with self.assertRaises(consent.ConsentError):
            consent.require(_entry(), profile_id="explicit-bruce")

    def test_refusing_records_nothing(self):
        with self.assertRaises(consent.ConsentError):
            consent.record(_entry(), profile_id="explicit-jarvis", accepted=False)
        self.assertFalse(consent.accepted(_entry()))

    def test_withdrawing_drops_the_agreement(self):
        consent.record(_entry(), profile_id="explicit-jarvis")
        self.assertEqual(consent.withdraw("tiny-story-1b"), 1)
        self.assertFalse(consent.accepted(_entry()))

    def test_the_record_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            consent.record(_entry(), profile_id="explicit-jarvis")
        with self.assertRaises(storage.AdultModeStorageError):
            consent.accepted(_entry())

    def test_a_model_without_a_licence_cannot_be_agreed_to(self):
        with self.assertRaises(models.ModelRegistryError):
            _entry(license="")

    def test_the_record_file_is_private(self):
        consent.record(_entry(), profile_id="explicit-jarvis")
        path = consent.consent_path()
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_agreeing_downloads_nothing(self):
        with patch("core.adult_mode_engine.Supervisor.start") as start:
            consent.record(_entry(), profile_id="explicit-jarvis")
        start.assert_not_called()
        self.assertEqual([p.name for p in self.root.rglob("*.gguf")], [])


if __name__ == "__main__":
    unittest.main()
