import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from core.avatar_profiles import AvatarAppearance, AvatarProfileStore


class AvatarProfileStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = AvatarProfileStore(Path(self.temp.name), {"jarvis", "edith", "friday"})

    def test_defaults_are_independent_per_assistant(self):
        jarvis = self.store.load("jarvis")
        edith = self.store.load("edith")
        self.assertEqual(jarvis, AvatarAppearance("jarvis"))
        self.assertEqual(edith, AvatarAppearance("edith"))
        self.assertNotEqual(jarvis.profile_id, edith.profile_id)

    def test_save_load_and_reset_round_trip(self):
        configured = replace(
            AvatarAppearance("jarvis"),
            body_shape="broad",
            height_scale=1.08,
            musculature=0.82,
            hair_color="#ABCDEF",
            outfit="formal",
            expression="focused",
            pose="arms_crossed",
        )
        self.store.save(configured)
        loaded = self.store.load("jarvis")
        self.assertEqual(loaded, replace(configured, hair_color="#abcdef"))
        self.assertEqual(self.store.load("edith"), AvatarAppearance("edith"))
        self.assertEqual(self.store.reset("jarvis"), AvatarAppearance("jarvis"))
        self.assertFalse(self.store.path_for("jarvis").exists())

    def test_rejects_unknown_profiles_and_path_traversal(self):
        for profile_id in ("../mark", "..", "", "missing"):
            with self.assertRaises(ValueError):
                self.store.path_for(profile_id)

    def test_rejects_out_of_range_and_invalid_appearance_values(self):
        invalid = (
            replace(AvatarAppearance("jarvis"), height_scale=1.5),
            replace(AvatarAppearance("jarvis"), shoulder_scale=0.1),
            replace(AvatarAppearance("jarvis"), musculature=True),
            replace(AvatarAppearance("jarvis"), outfit="admin"),
            replace(AvatarAppearance("jarvis"), eye_color="red"),
            replace(AvatarAppearance("jarvis"), expression="surprised"),
        )
        for appearance in invalid:
            with self.subTest(appearance=appearance):
                with self.assertRaises(ValueError):
                    self.store.save(appearance)

    def test_corrupt_or_foreign_profile_file_fails_closed(self):
        path = self.store.path_for("jarvis")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"profile_id": "edith"}), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")


    def test_expression_presets_persist_per_assistant(self):
        self.store.save(replace(AvatarAppearance("jarvis"), expression="focused"))
        self.store.save(replace(AvatarAppearance("edith"), expression="happy"))
        self.assertEqual(self.store.load("jarvis").expression, "focused")
        self.assertEqual(self.store.load("edith").expression, "happy")

if __name__ == "__main__":
    unittest.main()
