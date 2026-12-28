"""P075 model-aware VRM capability inspection contract tests."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class P075VrmCapabilityTests(unittest.TestCase):
    def test_capability_inspector_discovers_real_model_features(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_capabilities.js").read_text(encoding="utf-8")
        for token in (
            "getNormalizedBoneNode", "getExpression", "vrm.scene.traverse",
            "object.isMesh", "material.name", "materialMatches",
            "hairMeshReplacement: false", "outfitMeshReplacement: false",
            "proceduralBodyMotion", "renderBatmanVrmCapabilities",
        ):
            with self.subTest(token=token):
                self.assertIn(token, source)

    def test_preview_integrates_inspection_after_model_load(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn('from "./avatar_capabilities.js"', source)
        self.assertIn('id="capabilities"', source)
        self.assertIn("inspectBatmanVrmCapabilities(vrm)", source)
        self.assertIn("window.batmanVrmCapabilities = report", source)

    def test_inspection_is_model_scoped_and_does_not_claim_asset_replacement(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_capabilities.js").read_text(encoding="utf-8")
        self.assertIn("hairMeshReplacement: false", source)
        self.assertIn("outfitMeshReplacement: false", source)
        self.assertIn("const meshes = new Set()", source)
        self.assertIn("const materials = new Set()", source)


if __name__ == "__main__":
    unittest.main()
