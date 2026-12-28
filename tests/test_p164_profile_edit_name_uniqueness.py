import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import paths
from core.assistant_profiles import initialize_profiles
from core.profile_editor import create_profile, edit_profile


class ProfileEditNameUniquenessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="batman-p164-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)}).start()
        create_profile("scout", "SCOUT", "Research assistant")
        self.registry = paths.config_dir() / "batman_profiles.json"

    def test_edit_rejects_case_insensitive_duplicate_of_custom_profile(self):
        before = self.registry.read_bytes()
        with self.assertRaisesRegex(ValueError, "display name is already in use"):
            edit_profile("jarvis", display_name="scout")
        self.assertEqual(self.registry.read_bytes(), before)

    def test_edit_rejects_duplicate_of_builtin_profile(self):
        before = self.registry.read_bytes()
        with self.assertRaisesRegex(ValueError, "display name is already in use"):
            edit_profile("scout", display_name="ALFRED")
        self.assertEqual(self.registry.read_bytes(), before)

    def test_edit_allows_keeping_its_own_display_name(self):
        updated = edit_profile("scout", persona="Updated research instructions")
        self.assertEqual(updated.display_name, "SCOUT")
        self.assertEqual(updated.persona, "Updated research instructions")
        self.assertEqual(initialize_profiles()["scout"], updated)

    def test_edit_allows_a_new_unique_display_name(self):
        updated = edit_profile("scout", display_name="FIELD SCOUT")
        self.assertEqual(updated.display_name, "FIELD SCOUT")
        self.assertEqual(initialize_profiles()["scout"].display_name, "FIELD SCOUT")

    def test_failed_duplicate_edit_does_not_partially_persist_other_fields(self):
        before = self.registry.read_bytes()
        with self.assertRaises(ValueError):
            edit_profile("scout", display_name="JARVIS", persona="Must not persist")
        self.assertEqual(self.registry.read_bytes(), before)
        self.assertEqual(initialize_profiles()["scout"].persona, "Research assistant")


if __name__ == "__main__":
    unittest.main()
