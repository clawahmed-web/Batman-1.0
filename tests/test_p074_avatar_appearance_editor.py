"""P074 appearance editor and profile isolation acceptance tests."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class P074AppearanceEditorTests(unittest.TestCase):
    def test_editor_exposes_all_appearance_fields_and_explicit_save(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
        for token in (
            "avatarBodyShape", "avatarFaceShape", "avatarHairStyle", "avatarOutfit",
            "avatarHeightScale", "avatarShoulderScale", "avatarWaistScale",
            "avatarMusculature", "avatarHairColor", "avatarEyeColor", "avatarPose",
            "avatarSkinColor", "avatarOutfitColor", "SAVE APPEARANCE",
            "def _save_appearance",
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)

    def test_preview_maps_body_and_face_presets_to_vrm_bones(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("}[appearance.body_shape]", source)
        self.assertIn("}[appearance.face_shape]", source)
        self.assertIn('scaleBone("head", faceShape[0], faceShape[1])', source)
        self.assertIn('scaleBone("chest", shoulders, shoulders)', source)
        self.assertIn("function applyBatmanPose(pose)", source)
        self.assertIn("arms_crossed", source)
        self.assertIn("leftUpperLeg", source)

    def test_dialog_saves_only_selected_assistant_appearance(self):
        try:
            from PyQt6.QtWidgets import QApplication
            from gui import avatar_creator
            from core.avatar_profiles import AvatarProfileStore
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as directory:
            store = AvatarProfileStore(directory, allowed_profiles={"jarvis", "edith"})
            installer = Mock()
            installer.is_installed.return_value = False
            models = Mock()
            models.metadata.return_value = None
            server = Mock()
            with (
                patch.object(avatar_creator, "AvatarCreatorInstaller", return_value=installer),
                patch.object(avatar_creator, "AvatarModelStore", return_value=models),
                patch.object(avatar_creator, "AvatarCreatorServer", return_value=server),
                patch.object(avatar_creator, "AvatarProfileStore", return_value=store),
            ):
                dialog = avatar_creator.AvatarCreatorDialog()
                dialog.profile.setCurrentIndex(dialog.profile.findData("jarvis"))
                dialog.body_shape.setCurrentIndex(dialog.body_shape.findData("broad"))
                dialog.face_shape.setCurrentIndex(dialog.face_shape.findData("square"))
                dialog.hair_style.setCurrentIndex(dialog.hair_style.findData("curly"))
                dialog.outfit.setCurrentIndex(dialog.outfit.findData("formal"))
                dialog.pose.setCurrentIndex(dialog.pose.findData("arms_crossed"))
                dialog.height_scale.setValue(1.08)
                dialog.shoulder_scale.setValue(1.12)
                dialog.waist_scale.setValue(0.92)
                dialog.musculature.setValue(0.8)
                dialog.hair_color.setText("#112233")
                dialog.eye_color.setText("#223344")
                dialog.skin_color.setText("#cc9977")
                dialog.outfit_color.setText("#334455")
                dialog._save_appearance()

                saved = store.load("jarvis")
                self.assertEqual(saved.body_shape, "broad")
                self.assertEqual(saved.face_shape, "square")
                self.assertEqual(saved.hair_style, "curly")
                self.assertEqual(saved.outfit, "formal")
                self.assertEqual(saved.pose, "arms_crossed")
                self.assertEqual(saved.height_scale, 1.08)
                self.assertEqual(saved.shoulder_scale, 1.12)
                self.assertEqual(saved.waist_scale, 0.92)
                self.assertEqual(saved.musculature, 0.8)
                self.assertEqual(saved.hair_color, "#112233")
                self.assertEqual(store.load("edith").body_shape, "athletic")
                self.assertEqual(store.load("edith").hair_color, "#242424")
                self.assertEqual(store.load("edith").pose, "idle")
                dialog.close()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
