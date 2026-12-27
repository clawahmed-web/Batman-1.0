"""P208.100: Adult Fantasy Mode gate — state, password verifier and recovery key."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _state_file(self):
        return json.loads((self.root / "adult_mode.json").read_text(encoding="utf-8"))

    def test_mode_is_off_until_someone_activates_it(self):
        self.assertEqual(adult_mode.status()["state"], "off")
        self.assertFalse(adult_mode.status()["activated"])
        self.assertFalse(adult_mode.is_unlocked())
        self.assertEqual(sorted(p.name for p in self.root.glob("*")), [])

    def test_activation_needs_the_age_confirmation(self):
        with self.assertRaisesRegex(adult_mode.AdultModeError, "18"):
            adult_mode.activate("correct horse battery", confirm_adult=False)
        self.assertEqual(adult_mode.status()["state"], "off")

    def test_activation_unlocks_and_returns_a_one_time_recovery_key(self):
        key = adult_mode.activate("correct horse battery", confirm_adult=True)
        state = adult_mode.status()
        self.assertEqual(state["state"], "unlocked")
        self.assertTrue(state["activated"])
        self.assertTrue(state["age_attested"])
        self.assertTrue(state["has_recovery_key"])
        self.assertTrue(adult_mode.is_unlocked())
        self.assertGreater(len(key), 40)

    def test_lock_then_unlock_round_trip(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertFalse(adult_mode.is_unlocked())
        adult_mode.unlock("correct horse battery")
        self.assertTrue(adult_mode.is_unlocked())

    def test_wrong_password_keeps_it_locked_and_counts_attempts(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        with self.assertRaisesRegex(adult_mode.AdultModeError, "not correct"):
            adult_mode.unlock("wrong password")
        state = adult_mode.status()
        self.assertEqual(state["state"], "locked")
        self.assertEqual(state["failed_attempts"], 1)

    def test_repeated_failures_back_off_before_accepting_another_try(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        for _ in range(4):
            with self.assertRaises(adult_mode.AdultModeError):
                adult_mode.unlock("wrong password")
        with self.assertRaisesRegex(adult_mode.AdultModeError, "Too many failed attempts"):
            adult_mode.unlock("correct horse battery")
        self.assertEqual(adult_mode.status()["state"], "locked")

    def test_no_plaintext_password_or_key_is_written_anywhere(self):
        key = adult_mode.activate("correct horse battery", confirm_adult=True)
        for path in self.root.glob("*"):
            raw = path.read_bytes()
            self.assertNotIn(b"correct horse battery", raw, path.name)
            self.assertNotIn(key.encode("utf-8"), raw, path.name)

    def test_files_are_private(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        for name in ("adult_mode.json", "adult_mode_verifier.json", "adult_mode_recovery.json"):
            self.assertTrue((self.root / name).is_file(), name)
            # POSIX carries the mode; Windows keeps the profile ACL that the rest of
            # the application's files already inherit (no 0o600 equivalent there).
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE((self.root / name).stat().st_mode), 0o600, name)

    def test_verifier_stores_the_argon2_parameters_with_the_hash(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        verifier = json.loads((self.root / "adult_mode_verifier.json").read_text(encoding="utf-8"))
        self.assertEqual(verifier["algorithm"], "argon2id")
        self.assertTrue(verifier["hash"].startswith("$argon2id$"))
        self.assertEqual(verifier["params"]["memory_cost"], 65536)
        self.assertEqual(verifier["params"]["time_cost"], 3)
        self.assertEqual(verifier["params"]["parallelism"], 4)
        self.assertIn("m=65536,t=3,p=4", verifier["hash"])

    def test_corrupt_state_fails_closed_instead_of_opening(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        (self.root / "adult_mode.json").write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(adult_mode.AdultModeError, "corrupt"):
            adult_mode.status()

    def test_state_without_a_verifier_reports_locked_not_open(self):
        payload = json.dumps({"state": "unlocked", "age_attested": True}).encode("utf-8")
        descriptor = os.open(self.root / "adult_mode.json", os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            os.write(descriptor, payload)
        finally:
            os.close(descriptor)
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertFalse(adult_mode.is_unlocked())

    def test_recovery_key_resets_the_password_without_opening_the_mode(self):
        key = adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        fresh = adult_mode.reset_with_recovery_key(key, "a different password")
        self.assertEqual(adult_mode.status()["state"], "locked")
        self.assertFalse(adult_mode.is_unlocked())
        with self.assertRaises(adult_mode.AdultModeError):
            adult_mode.unlock("correct horse battery")
        adult_mode.unlock("a different password")
        self.assertTrue(adult_mode.is_unlocked())
        self.assertNotEqual(fresh, key)

    def test_recovery_key_is_consumed_after_one_use(self):
        key = adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.reset_with_recovery_key(key, "a different password")
        with self.assertRaisesRegex(adult_mode.AdultModeError, "not correct"):
            adult_mode.reset_with_recovery_key(key, "another password")

    def test_wrong_recovery_key_changes_nothing(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        with self.assertRaisesRegex(adult_mode.AdultModeError, "not correct"):
            adult_mode.reset_with_recovery_key("AAAA-BBBB-CCCC", "hijacked password")
        adult_mode.unlock("correct horse battery")
        self.assertTrue(adult_mode.is_unlocked())

    def test_deactivate_turns_the_mode_off_and_keeps_the_data(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        marker = self.root / "explicit-data.json"
        marker.write_text("keep me", encoding="utf-8")
        adult_mode.deactivate("correct horse battery")
        self.assertEqual(adult_mode.status()["state"], "off")
        self.assertTrue(marker.exists())

    def test_deactivate_needs_the_password(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        with self.assertRaisesRegex(adult_mode.AdultModeError, "not correct"):
            adult_mode.deactivate("wrong password")
        self.assertNotEqual(adult_mode.status()["state"], "off")

    def test_audit_log_records_events_but_no_secrets(self):
        key = adult_mode.activate("correct horse battery", confirm_adult=True)
        adult_mode.lock()
        adult_mode.unlock("correct horse battery")
        log = (self.root / "adult_mode_audit.jsonl").read_text(encoding="utf-8")
        events = [json.loads(line)["event"] for line in log.splitlines()]
        self.assertEqual(events, ["activate", "lock", "unlock"])
        self.assertNotIn("correct horse battery", log)
        self.assertNotIn(key, log)

    def test_second_activation_is_refused(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        with self.assertRaisesRegex(adult_mode.AdultModeError, "already activated"):
            adult_mode.activate("another password", confirm_adult=True)

    def test_symlinked_settings_are_refused(self):
        if os.name == "nt":
            self.skipTest("symbolic links need extra privileges on Windows")
        target = self.root / "elsewhere.json"
        target.write_text("{}", encoding="utf-8")
        (self.root / "adult_mode.json").symlink_to(target)
        with self.assertRaisesRegex(adult_mode.AdultModeError, "regular file"):
            adult_mode.status()


if __name__ == "__main__":
    unittest.main()
