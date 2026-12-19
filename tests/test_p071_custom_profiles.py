import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import active_profile, paths, profile_voice_store
from core.assistant_profiles import MAX_PROFILES, initialize_profiles
from core.avatar_model_store import AvatarModelStore
from core.avatar_profiles import AvatarProfileStore
from core.profile_editor import create_profile
from core.runtime_identity import runtime_profile


class CustomAssistantProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="batman-p071-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        self.addCleanup(runtime_profile.cache_clear)
        runtime_profile.cache_clear()
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)}).start()

    def test_custom_profile_persists_and_is_available_to_runtime_stores(self):
        created = create_profile("scout", "SCOUT", "Curious research assistant")
        self.assertEqual(created.id, "scout")
        self.assertEqual(initialize_profiles()["scout"].persona, "Curious research assistant")
        self.assertEqual(profile_voice_store.get_profile_voice("scout"), "Charon")
        profile_voice_store.save_profile_voice("scout", "Puck")
        self.assertEqual(profile_voice_store.get_profile_voice("scout"), "Puck")

        appearance = AvatarProfileStore(self.root / "appearance")
        models = AvatarModelStore(self.root / "models")
        self.assertEqual(appearance.path_for("scout").resolve(), (self.root / "appearance" / "avatars" / "scout.json").resolve())
        self.assertEqual(models.path_for("scout").resolve(), (self.root / "models" / "scout" / "avatar.vrm").resolve())

    def test_custom_profile_selection_is_restart_scoped(self):
        create_profile("scout", "SCOUT", "Curious research assistant")
        self.assertEqual(runtime_profile().id, "jarvis")
        active_profile.select_profile("scout")
        self.assertEqual(runtime_profile().id, "jarvis")
        runtime_profile.cache_clear()
        self.assertEqual(runtime_profile().id, "scout")

    def test_duplicate_identity_name_and_invalid_slug_are_rejected(self):
        create_profile("scout", "SCOUT", "Curious research assistant")
        registry_path = paths.config_dir() / "batman_profiles.json"
        before = registry_path.read_bytes()
        for profile_id, name in (
            ("scout", "ANOTHER"),
            ("helper", "SCOUT"),
            ("Bad ID", "VALID"),
        ):
            with self.subTest(profile_id=profile_id, name=name):
                with self.assertRaises(ValueError):
                    create_profile(profile_id, name, "A valid persona")
                self.assertEqual(registry_path.read_bytes(), before)

    def test_profile_registry_has_a_hard_limit_and_preserves_existing_profiles(self):
        for index in range(MAX_PROFILES - 6):
            create_profile(f"custom{index + 1}", f"CUSTOM {index + 1}", "A separate assistant")
        registry_path = paths.config_dir() / "batman_profiles.json"
        before = registry_path.read_bytes()
        self.assertEqual(len(initialize_profiles()), MAX_PROFILES)
        with self.assertRaises(ValueError):
            create_profile("overflow", "OVERFLOW", "Should not be added")
        self.assertEqual(registry_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
