import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.assistant_profiles import Profile
from core.runtime_identity import profile_restart_pending


class ProfileRestartPendingTests(unittest.TestCase):
    def setUp(self):
        self.running = Profile("alfred", "ALFRED", "Original persona", "")

    def test_same_persisted_profile_does_not_request_restart(self):
        with (
            patch("core.runtime_identity.get_active_profile", return_value=self.running),
            patch("core.runtime_identity.runtime_profile", return_value=self.running),
        ):
            self.assertFalse(profile_restart_pending())

    def test_selecting_another_assistant_requests_restart(self):
        selected = Profile("jarvis", "JARVIS", "Formal manager", "")
        with (
            patch("core.runtime_identity.get_active_profile", return_value=selected),
            patch("core.runtime_identity.runtime_profile", return_value=self.running),
        ):
            self.assertTrue(profile_restart_pending())

    def test_editing_active_assistant_name_requests_restart_even_when_id_is_unchanged(self):
        edited = Profile("alfred", "ALFRED PRIME", "Original persona", "")
        with (
            patch("core.runtime_identity.get_active_profile", return_value=edited),
            patch("core.runtime_identity.runtime_profile", return_value=self.running),
        ):
            self.assertTrue(profile_restart_pending())

    def test_editing_active_persona_requests_restart_even_when_id_is_unchanged(self):
        edited = Profile("alfred", "ALFRED", "Updated persona instructions", "")
        with (
            patch("core.runtime_identity.get_active_profile", return_value=edited),
            patch("core.runtime_identity.runtime_profile", return_value=self.running),
        ):
            self.assertTrue(profile_restart_pending())

    def test_changing_saved_persona_reference_requests_restart(self):
        edited = Profile("alfred", "ALFRED", "Original persona", "saved-persona")
        with (
            patch("core.runtime_identity.get_active_profile", return_value=edited),
            patch("core.runtime_identity.runtime_profile", return_value=self.running),
        ):
            self.assertTrue(profile_restart_pending())


if __name__ == "__main__":
    unittest.main()
