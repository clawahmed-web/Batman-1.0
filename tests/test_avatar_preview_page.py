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

    def test_vrm_load_uses_one_verified_payload_and_rejects_stale_completions(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("new AbortController()", source)
        self.assertIn("const generation = ++modelGeneration", source)
        self.assertIn("await response.arrayBuffer()", source)
        self.assertIn("await loader.parseAsync(modelBytes, location.href)", source)
        self.assertNotIn('loader.load(', source)
        self.assertIn("generation !== modelGeneration", source)
        self.assertIn("window.reloadBatmanAvatarModel = loadBatmanModel", source)
        self.assertIn('id="reload-model"', source)
        self.assertIn('addEventListener("click", () => { void loadBatmanModel(); })', source)

    def test_vrm_load_and_pagehide_release_owned_resources(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("function disposeBatmanScene(root)", source)
        self.assertIn("geometry.dispose()", source)
        self.assertIn("material.dispose()", source)
        self.assertIn("texture.dispose()", source)
        self.assertIn("function clearCurrentAvatar()", source)
        self.assertIn("entry.handle.detach()", source)
        self.assertIn("disposeBatmanScene(gltf.scene)", source)
        self.assertIn("cancelAnimationFrame(animationFrameId)", source)
        self.assertIn("activeModelAbortController?.abort()", source)
        self.assertIn("activeAppearanceAbortController?.abort()", source)
        self.assertIn("for (const pending of accessoryAbortControllers) pending.abort()", source)
        self.assertIn("previewDisposed = true", source)

    def test_accessory_load_cannot_attach_to_replaced_avatar(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("const targetGeneration = modelGeneration", source)
        self.assertIn("vrm !== targetVrm", source)
        self.assertIn("modelGeneration !== targetGeneration", source)
        self.assertIn("The active Avatar changed while the accessory was loading", source)
        self.assertIn("signal:requestController.signal", source)

    def test_preview_layers_attention_after_source_animation_and_disposes_it(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn('import { createBatmanAttentionController } from "./avatar_attention.js";', source)
        self.assertIn("attentionController?.dispose()", source)
        self.assertIn("candidateAttentionController = createBatmanAttentionController(THREE, nextVrm)", source)
        self.assertIn("attentionController?.beforeVrmUpdate()", source)
        self.assertIn("motionController?.beforeVrmUpdate()", source)
        self.assertIn("vrm.update(delta)", source)
        self.assertIn("motionController?.update(delta)", source)
        self.assertIn("attentionController?.update(delta, motionState, speaking)", source)
        self.assertLess(source.index("attentionController?.beforeVrmUpdate()"), source.index("vrm.update(delta)"))
        self.assertLess(source.index("vrm.update(delta)"), source.index("motionController?.update(delta)"))
        self.assertLess(source.index("motionController?.update(delta)"), source.index("attentionController?.update(delta, motionState, speaking)"))

    def test_accessory_catalog_request_is_aborted_on_avatar_change_and_pagehide(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("let activeAccessoryCatalogAbortController = null", source)
        self.assertIn("async function refreshAccessoryList(generation = modelGeneration, signal = null)", source)
        self.assertIn('credentials:"same-origin", signal', source)
        self.assertIn("activeAccessoryCatalogAbortController?.abort()", source)
        self.assertIn("refreshAccessoryList(generation, catalogController.signal)", source)
        self.assertIn("!signal?.aborted && generation === modelGeneration", source)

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
        self.assertNotIn("applyBatmanPose", source)
        self.assertNotIn("originalBoneRotations", source)
        self.assertIn("vrm.update(delta)", source)



    def test_preview_integrates_smooth_expression_controller(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn('import { createBatmanExpressionController } from "./avatar_expression.js";', source)
        self.assertIn("candidateExpressionController = nextVrm.expressionManager", source)
        self.assertIn("createBatmanExpressionController(nextVrm.expressionManager, expressionMap)", source)
        self.assertIn("expressionController?.update(delta, activeExpression, 0, blink, activeVisemeFrame)", source)
        self.assertIn("window.setBatmanVisemeFrame = (frame) =>", source)
        self.assertIn("return expressionController.setVisemeFrame(frame)", source)
        self.assertNotIn("Math.abs(Math.sin(clock.elapsedTime * 9.5))", source)
        self.assertIn("expressionController?.dispose()", source)

    def test_preview_integrates_read_only_humanoid_rig_diagnostics(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn('import { diagnoseBatmanHumanoidRig, selectBatmanMotionBones } from "./avatar_rig_diagnostics.js";', source)
        self.assertIn('id="rig-diagnostics"', source)
        self.assertIn("const rigReport = diagnoseBatmanHumanoidRig(vrm)", source)
        self.assertIn("window.batmanVrmRigDiagnostics = rigReport", source)
        self.assertIn('rigPanel.dataset.rigStatus = rigReport.status', source)


    def test_preview_accepts_audio_viseme_frames_and_removes_synthetic_mouth_flap(self):
        path = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "avatar_preview.html"
        source = path.read_text(encoding="utf-8")
        self.assertIn("let activeVisemeFrame = null", source)
        self.assertIn("window.setBatmanVisemeFrame = (frame) =>", source)
        self.assertIn("activeVisemeFrame = frame", source)
        self.assertIn("expressionController?.setVisemeFrame(null)", source)
        self.assertIn("expressionController?.update(delta, activeExpression, 0, blink, activeVisemeFrame)", source)
        self.assertNotIn("Math.abs(Math.sin(clock.elapsedTime * 9.5))", source)


if __name__ == "__main__":
    unittest.main()
