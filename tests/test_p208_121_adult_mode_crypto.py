"""P208.121: files are sealed at rest, and a changed file or a wrong key is refused."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_crypto as crypto, adult_mode_storage as storage


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class CryptoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.key = crypto.InMemoryKeySource()

    def test_sealed_data_opens_again(self):
        blob = crypto.seal(b"the harbour closed", source=self.key)
        self.assertEqual(crypto.open_sealed(blob, source=self.key), b"the harbour closed")

    def test_two_seals_of_the_same_text_differ(self):
        first = crypto.seal(b"same text", source=self.key)
        second = crypto.seal(b"same text", source=self.key)
        self.assertNotEqual(first, second)

    def test_a_changed_file_is_refused(self):
        blob = bytearray(crypto.seal(b"the harbour closed", source=self.key))
        blob[-1] ^= 0x01
        with self.assertRaises(crypto.CryptoError):
            crypto.open_sealed(bytes(blob), source=self.key)

    def test_another_key_cannot_open_it(self):
        blob = crypto.seal(b"the harbour closed", source=self.key)
        with self.assertRaises(crypto.CryptoError):
            crypto.open_sealed(blob, source=crypto.InMemoryKeySource())

    def test_the_context_must_match(self):
        blob = crypto.seal(b"scene", source=self.key, aad=b"world.json")
        with self.assertRaises(crypto.CryptoError):
            crypto.open_sealed(blob, source=self.key, aad=b"other.json")

    def test_a_short_blob_is_refused(self):
        with self.assertRaises(crypto.CryptoError):
            crypto.open_sealed(b"tiny", source=self.key)

    def test_nothing_is_sealed_when_there_is_nothing(self):
        with self.assertRaises(crypto.CryptoError):
            crypto.seal(b"", source=self.key)

    def test_a_key_source_must_give_32_bytes(self):
        class Short:
            def get(self):
                return b"short"

            def describe(self):
                return "short"

        with self.assertRaises(crypto.CryptoError):
            crypto.seal(b"data", source=Short())

    def test_the_system_key_source_refuses_on_a_machine_without_one(self):
        if os.name == "nt":
            self.skipTest("this machine has a system key store")
        with self.assertRaises(crypto.CryptoError):
            crypto.SystemKeySource().get()

    def test_sealing_a_file_keeps_the_original_beside_it(self):
        target = storage.root() / "story" / "worlds.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('{"worlds": []}', encoding="utf-8")
        crypto.seal_file(target, source=self.key)
        self.assertTrue(target.with_name(target.name + ".old").is_file())
        self.assertEqual(crypto.open_sealed(target.read_bytes(), source=self.key,
                                            aad=target.name.encode("utf-8")),
                         b'{"worlds": []}')

    def test_the_sealed_file_is_private(self):
        target = storage.root() / "story" / "worlds.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("{}", encoding="utf-8")
        crypto.seal_file(target, source=self.key)
        if os.name != "nt":
            self.assertEqual(oct(target.stat().st_mode & 0o777), oct(0o600))


if __name__ == "__main__":
    unittest.main()
