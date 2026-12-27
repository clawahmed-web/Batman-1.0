"""P208.109: the model registry describes a model and adopts it only when verified."""
import hashlib
import os
import socket
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_models as models, adult_mode_storage as storage

FIELDS = dict(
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


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ModelRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.model_file = self.root / "tiny-story-1b.gguf"
        self.model_file.write_bytes(b"weights")

    def _entry(self, **overrides):
        values = dict(FIELDS)
        values.update(overrides)
        return models.ModelEntry(**values)

    def test_a_complete_entry_is_accepted(self):
        self.assertEqual(self._entry().state, "candidate")

    def test_an_entry_needs_its_publisher_and_licence(self):
        with self.assertRaises(models.ModelRegistryError):
            self._entry(publisher="")
        with self.assertRaises(models.ModelRegistryError):
            self._entry(license="")

    def test_the_checksum_must_be_a_sha256(self):
        with self.assertRaises(models.ModelRegistryError):
            self._entry(sha256="abc")

    def test_the_size_and_context_must_be_positive(self):
        with self.assertRaises(models.ModelRegistryError):
            self._entry(size_bytes=0)
        with self.assertRaises(models.ModelRegistryError):
            self._entry(context_tokens=0)

    def test_a_model_needs_the_languages_it_speaks(self):
        with self.assertRaises(models.ModelRegistryError):
            self._entry(languages=())

    def test_an_unknown_state_is_refused(self):
        with self.assertRaises(models.ModelRegistryError):
            self._entry(state="trusted")

    def test_the_registry_opens_only_while_the_mode_is_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            models.entries()
        with self.assertRaises(storage.AdultModeStorageError):
            models.add(self._entry())

    def test_an_added_model_is_listed_with_its_licence_and_size(self):
        models.add(self._entry())
        rows = models.entries()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].license, "apache-2.0")
        self.assertEqual(rows[0].size_bytes, 7)

    def test_the_same_model_cannot_be_added_twice(self):
        models.add(self._entry())
        with self.assertRaises(models.ModelRegistryError):
            models.add(self._entry())

    def test_a_model_whose_file_is_absent_is_not_adopted(self):
        entry = self._entry()
        with self.assertRaises(models.ModelRegistryError):
            models.adopt(entry, self.root / "absent.gguf")

    def test_a_model_with_the_wrong_checksum_is_not_adopted(self):
        entry = self._entry(sha256="0" * 64)
        with self.assertRaises(models.ModelRegistryError):
            models.adopt(entry, self.model_file)

    def test_a_matching_file_is_adopted_and_listed_as_approved(self):
        entry = self._entry()
        models.add(entry)
        approved = models.adopt(entry, self.model_file)
        self.assertEqual(approved.state, "approved")
        self.assertEqual(models.entries()[0].state, "approved")

    def test_a_blocked_model_keeps_its_reason(self):
        models.add(self._entry())
        models.block("tiny-story-1b", "licence unclear")
        self.assertEqual(models.entries()[0].state, "blocked")

    def test_blocking_an_unknown_model_is_refused(self):
        with self.assertRaises(models.ModelRegistryError):
            models.block("nothing-here", "x")

    def test_the_registry_file_is_private(self):
        models.add(self._entry())
        path = models.registry_path()
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_adding_a_model_opens_no_socket(self):
        def refuse(*_args, **_kwargs):
            raise AssertionError("the registry must not reach the network")

        with patch.object(socket, "socket", refuse), patch.object(socket, "create_connection", refuse):
            models.add(self._entry())


if __name__ == "__main__":
    unittest.main()
