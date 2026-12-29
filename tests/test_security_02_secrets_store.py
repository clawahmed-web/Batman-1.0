"""Security Center: secrets kept encrypted, and the file gives nothing away.

The matrix asks for secure storage of secrets and for API keys never to sit in the
code. This test holds the vault's rules, and it tries the things that would make a
vault worthless: a different key, an edited file, a value written in clear, a log line
that carries the secret.

- names and values are sealed together, so the file does not even say which services
  have keys;
- the right key reads them back; the wrong key fails closed and writes nothing;
- an edited vault fails closed;
- nothing readable is left in the file: no name, no value, no key;
- the audit log gets the name and the length, never the value;
- mask shows the last four characters only, and an empty secret is refused.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import adult_mode_crypto as crypto, audit_log, secrets_store

# The vault seals with AES-256-GCM, so these tests need the encryption library. The
# main CI job runs the whole suite before it installs app/requirements.txt, so the
# library is genuinely absent there; the security-02 workflow installs it and runs
# these tests three times on both systems, which is where they must pass.
try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
    HAVE_CRYPTO = True
except Exception:  # pragma: no cover - depends on the environment
    HAVE_CRYPTO = False

NEEDS_CRYPTO = "cryptography is not installed here; the security-02 workflow installs it"


@unittest.skipUnless(HAVE_CRYPTO, NEEDS_CRYPTO)
class SecretsStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = crypto.InMemoryKeySource()
        self.store = secrets_store.SecretsStore(self.base / secrets_store.FILE_NAME, source=self.source)

    def test_a_secret_goes_in_and_comes_back(self):
        self.store.put("openai", "sk-test-1234")
        self.assertEqual(self.store.get("openai"), "sk-test-1234")
        self.assertEqual(self.store.names(), ["openai"])

    def test_nothing_readable_is_left_in_the_file(self):
        self.store.put("openai", "sk-very-secret-value")
        raw = (self.base / secrets_store.FILE_NAME).read_bytes()
        self.assertNotIn(b"sk-very-secret-value", raw)
        self.assertNotIn(b"openai", raw)

    def test_the_wrong_key_fails_closed_and_writes_nothing(self):
        self.store.put("openai", "sk-test-1234")
        before = (self.base / secrets_store.FILE_NAME).read_bytes()
        other = secrets_store.SecretsStore(self.base / secrets_store.FILE_NAME,
                                           source=crypto.InMemoryKeySource())
        with self.assertRaises(secrets_store.SecretError):
            other.get("openai")
        with self.assertRaises(secrets_store.SecretError):
            other.put("openai", "sk-other")
        self.assertEqual((self.base / secrets_store.FILE_NAME).read_bytes(), before)

    def test_an_edited_vault_fails_closed(self):
        self.store.put("openai", "sk-test-1234")
        path = self.base / secrets_store.FILE_NAME
        raw = bytearray(path.read_bytes())
        raw[-1] ^= 0x01
        path.write_bytes(bytes(raw))
        with self.assertRaises(secrets_store.SecretError) as raised:
            self.store.names()
        self.assertIn("cannot be opened", str(raised.exception))

    def test_a_missing_secret_says_its_name(self):
        with self.assertRaises(secrets_store.SecretError) as raised:
            self.store.get("anthropic")
        self.assertIn("anthropic", str(raised.exception))

    def test_an_empty_secret_or_a_blank_name_is_refused(self):
        with self.assertRaises(secrets_store.SecretError):
            self.store.put("openai", "   ")
        with self.assertRaises(secrets_store.SecretError):
            self.store.put("  ", "sk-test")

    def test_replacing_keeps_the_other_secrets(self):
        self.store.put("openai", "sk-one")
        self.store.put("elevenlabs", "el-two")
        result = self.store.put("openai", "sk-three")
        self.assertTrue(result["replaced"])
        self.assertEqual(self.store.get("openai"), "sk-three")
        self.assertEqual(self.store.get("elevenlabs"), "el-two")
        self.assertEqual(self.store.names(), ["elevenlabs", "openai"])

    def test_the_audit_log_names_the_secret_and_never_its_value(self):
        self.store.put("openai", "sk-test-1234", note="set from the settings screen")
        self.store.put("openai", "sk-test-5678")
        entries = audit_log.read(self.base / audit_log.LOG_NAME)
        self.assertEqual([entry["action"] for entry in entries], ["secret-stored", "secret-replaced"])
        self.assertEqual(entries[0]["target"], "openai")
        self.assertEqual(entries[0]["actor"], "user")
        self.assertEqual(entries[0]["executor"], "secrets-store")
        written = (self.base / audit_log.LOG_NAME).read_text(encoding="utf-8")
        self.assertNotIn("sk-test-1234", written)
        self.assertNotIn("sk-test-5678", written)
        self.assertTrue(audit_log.verify(self.base / audit_log.LOG_NAME)["ok"])

    def test_mask_shows_only_the_last_four_characters(self):
        self.store.put("openai", "sk-test-1234")
        # "sk-test-1234" is twelve characters: eight hidden, the last four shown.
        self.assertEqual(self.store.mask("openai"), "********1234")
        self.store.put("short", "ab")
        self.assertEqual(self.store.mask("short"), "**")

    def test_a_vault_that_does_not_exist_yet_is_empty_not_broken(self):
        self.assertEqual(self.store.names(), [])
        self.assertFalse(self.store.has("openai"))
        self.assertFalse((self.base / secrets_store.FILE_NAME).exists())


@unittest.skipUnless(HAVE_CRYPTO, NEEDS_CRYPTO)
class TheAppReadsTheVaultFirstTests(unittest.TestCase):
    """A key in the vault wins over the same key sitting in api_keys.json."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        from memory import config_manager
        self.config = config_manager
        self._saved = (config_manager.CONFIG_DIR, config_manager.CONFIG_FILE,
                       config_manager.VAULT_SOURCE)
        self.addCleanup(self.restore)
        config_manager.CONFIG_DIR = self.base / "config"
        config_manager.CONFIG_FILE = config_manager.CONFIG_DIR / "api_keys.json"
        config_manager.CONFIG_DIR.mkdir(parents=True)
        config_manager.CONFIG_FILE.write_text(
            json.dumps({"gemini_api_key": "from-the-file", "user_name": "ahmed"}),
            encoding="utf-8")
        self.source = crypto.InMemoryKeySource()
        config_manager.VAULT_SOURCE = self.source

    def restore(self):
        self.config.CONFIG_DIR, self.config.CONFIG_FILE, self.config.VAULT_SOURCE = self._saved

    def test_a_key_in_the_vault_wins_over_the_file(self):
        store = secrets_store.SecretsStore(self.base / "config" / secrets_store.FILE_NAME,
                                           source=self.source)
        store.put("gemini_api_key", "from-the-vault")
        keys = self.config.load_api_keys()
        self.assertEqual(keys["gemini_api_key"], "from-the-vault")
        # Everything else still comes from the file.
        self.assertEqual(keys["user_name"], "ahmed")

    def test_without_a_vault_the_file_is_read_exactly_as_before(self):
        keys = self.config.load_api_keys()
        self.assertEqual(keys["gemini_api_key"], "from-the-file")

    def test_a_vault_that_cannot_be_opened_is_treated_as_absent(self):
        secrets_store.SecretsStore(self.base / "config" / secrets_store.FILE_NAME,
                                   source=crypto.InMemoryKeySource()).put("gemini_api_key", "x")
        # A different key source than the one the vault was sealed with.
        self.config.VAULT_SOURCE = crypto.InMemoryKeySource()
        keys = self.config.load_api_keys()
        self.assertEqual(keys["gemini_api_key"], "from-the-file")


if __name__ == "__main__":
    unittest.main()
