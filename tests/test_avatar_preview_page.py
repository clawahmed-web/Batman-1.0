from pathlib import Path
import unittest


class AvatarPreviewPageTests(unittest.TestCase):
    def test_preview_uses_only_pinned_local_vendor_modules(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("../vendor/three-0.183.2/three.module.min.js", source)
        self.assertIn("../vendor/three-vrm-3.5.1/three-vrm.module.min.js", source)
        self.assertIn("VRMLoaderPlugin", source)
        self.assertIn("OrbitControls", source)
        self.assertIn('"/models/"', source)
        self.assertNotIn("https://", source)
        self.assertNotIn("http://", source)

    def test_preview_exposes_rotation_zoom_and_vrm_idle_update(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("controls.enableDamping = true", source)
        self.assertIn("controls.minDistance", source)
        self.assertIn("controls.maxDistance", source)
        self.assertIn("vrm.update(delta)", source)
        self.assertIn("getNormalizedBoneNode", source)

    def test_preview_fetches_and_applies_saved_profile_appearance(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn('"/appearance/"', source)
        self.assertIn("applyBatmanAppearance", source)
        self.assertIn("height_scale", source)
        self.assertIn("shoulder_scale", source)
        self.assertIn("waist_scale", source)
        self.assertIn("skin_color", source)
        self.assertIn("outfit_color", source)
        self.assertIn("applyBatmanPose(appearance.pose)", source)
        self.assertIn("originalBoneRotations", source)
        self.assertIn("arms_crossed", source)
        self.assertIn("seated", source)


if __name__ == "__main__":
    unittest.main()
