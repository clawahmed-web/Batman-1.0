import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import paths
from core.assistant_profiles import Profile, initialize_profiles, save_profiles


class ProfileRegistryNameInvariantTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="batman-p165-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        from unittest.mock import patch
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)}).start()
        self.profiles = initialize_profiles()
        self.registry = paths.config_dir() / "batman_profiles.json"

    def test_persistence_rejects_case_insensitive_duplicate_names(self):
        before = self.registry.read_bytes()
        profiles = dict(self.profiles)
        profiles["custom_one"] = Profile("custom_one", "SCOUT", "Research")
        profiles["custom_two"] = Profile("custom_two", "scout", "Planning")
        with self.assertRaisesRegex(ValueError, "display name is already in use"):
            save_profiles(self.registry, profiles)
        self.assertEqual(self.registry.read_bytes(), before)

    def test_persistence_rejects_unicode_casefold_collision(self):
        before = self.registry.read_bytes()
        profiles = dict(self.profiles)
        profiles["custom_one"] = Profile("custom_one", "Straße", "Research")
        profiles["custom_two"] = Profile("custom_two", "STRASSE", "Planning")
        with self.assertRaisesRegex(ValueError, "display name is already in use"):
            save_profiles(self.registry, profiles)
        self.assertEqual(self.registry.read_bytes(), before)

    def test_persistence_accepts_distinct_names_and_keeps_order(self):
        profiles = dict(self.profiles)
        profiles["custom_one"] = Profile("custom_one", "FIELD SCOUT", "Research")
        save_profiles(self.registry, profiles)
        loaded = initialize_profiles()
        self.assertEqual(loaded["custom_one"], profiles["custom_one"])
        self.assertEqual(list(loaded), list(profiles))


if __name__ == "__main__":
    unittest.main()
