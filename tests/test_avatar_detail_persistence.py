"""Per-feature avatar sliders survive a save/load round trip and old files keep working."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from core.avatar_profiles import AvatarAppearance, AvatarProfileStore


class AvatarDetailPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = AvatarProfileStore(Path(self.temp.name), {"jarvis", "edith"})

    def test_face_and_body_details_round_trip(self):
        configured = replace(
            AvatarAppearance("jarvis"),
            face_details={"nose": 0.8, "chin": 0.35},
            body_details={"chest": 0.6, "thigh": 1.0},
        )
        self.store.save(configured)
        loaded = self.store.load("jarvis")
        self.assertEqual(loaded.face_details, {"nose": 0.8, "chin": 0.35})
        self.assertEqual(loaded.body_details, {"chest": 0.6, "thigh": 1.0})
        self.assertEqual(self.store.load("edith").face_details, {})

    def test_defaults_are_empty_maps(self):
        self.assertEqual(self.store.load("jarvis"), AvatarAppearance("jarvis"))
        self.assertEqual(AvatarAppearance("jarvis").face_details, {})
        self.assertEqual(AvatarAppearance("jarvis").body_details, {})

    def test_unknown_or_out_of_range_details_are_rejected(self):
        invalid = (
            replace(AvatarAppearance("jarvis"), face_details={"tail": 0.4}),
            replace(AvatarAppearance("jarvis"), body_details={"chest": 1.4}),
            replace(AvatarAppearance("jarvis"), face_details={"nose": True}),
            replace(AvatarAppearance("jarvis"), body_details=["chest"]),
        )
        for appearance in invalid:
            with self.subTest(appearance=appearance):
                with self.assertRaises(ValueError):
                    self.store.save(appearance)

    def test_new_outfits_are_accepted(self):
        for outfit in ("work", "light", "none"):
            with self.subTest(outfit=outfit):
                self.store.save(replace(AvatarAppearance("jarvis"), outfit=outfit))
                self.assertEqual(self.store.load("jarvis").outfit, outfit)

    def test_a_file_from_before_the_sliders_loads_with_neutral_details(self):
        legacy = {
            "profile_id": "jarvis", "body_shape": "broad", "height_scale": 1.08,
            "shoulder_scale": 1.0, "waist_scale": 1.0, "musculature": 0.82,
            "face_shape": "oval", "hair_style": "long", "hair_color": "#242424",
            "eye_color": "#4b6b88", "skin_color": "#c58f70", "outfit": "formal",
            "outfit_color": "#202a3a", "expression": "focused", "pose": "idle",
        }
        path = self.store.path_for("jarvis")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(legacy), encoding="utf-8")
        loaded = self.store.load("jarvis")
        self.assertEqual(loaded.body_shape, "broad")
        self.assertEqual(loaded.hair_style, "long")
        self.assertEqual(loaded.expression, "focused")
        self.assertEqual(loaded.face_details, {})
        self.assertEqual(loaded.body_details, {})

    def test_a_foreign_or_truncated_file_still_fails_closed(self):
        path = self.store.path_for("jarvis")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"profile_id": "jarvis"}), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")
        path.write_text(json.dumps({"profile_id": "edith"}), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.load("jarvis")


if __name__ == "__main__":
    unittest.main()
