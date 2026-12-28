from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VisemeInterruptionResetTests(unittest.TestCase):
    def test_desktop_non_speaking_state_clears_browser_schedule(self):
        source = (ROOT / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
        self.assertIn("window.clearBatmanVisemeSchedule", source)
        self.assertIn("window.setBatmanSpeaking", source)
        self.assertIn("if (!{speaking} && window.clearBatmanVisemeSchedule)", source)

    def test_browser_clear_resets_queue_and_active_expression_target(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("window.clearBatmanVisemeSchedule = (generation) =>", source)
        self.assertIn("visemeGeneration.set(generation)", source)
        self.assertIn("visemeScheduler.clear();", source)
        self.assertIn("activeVisemeFrame = null;", source)
        self.assertIn("expressionController?.setVisemeFrame(null);", source)

    def test_speech_stop_cannot_replay_stale_queued_frames(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        start = source.index("window.setBatmanSpeaking = (active) =>")
        end = source.index("window.setBatmanExpression =", start)
        stop_handler = source[start:end]
        self.assertIn("window.clearBatmanVisemeSchedule?.()", stop_handler)
        self.assertIn("if (Boolean(active))", stop_handler)


    def test_any_direct_transition_out_of_speaking_clears_visemes(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        start = source.index("window.setBatmanState = (nextState) =>")
        end = source.index("window.setBatmanSpeaking =", start)
        transition = source[start:end]
        self.assertIn('const leavingSpeech = motionState === "SPEAKING" && normalized !== "SPEAKING";', transition)
        self.assertIn("if (leavingSpeech) window.clearBatmanVisemeSchedule?.();", transition)

    def test_speaking_to_speaking_does_not_clear_continuous_batches(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        start = source.index("window.setBatmanState = (nextState) =>")
        end = source.index("window.setBatmanSpeaking =", start)
        transition = source[start:end]
        self.assertIn('const leavingSpeech = motionState === "SPEAKING" && normalized !== "SPEAKING";', transition)
        self.assertNotIn('if (normalized === "SPEAKING") window.clearBatmanVisemeSchedule', transition)


    def test_avatar_disposal_clears_visemes_before_disposing_expression_controller(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        start = source.index("function clearCurrentAvatar()")
        end = source.index("async function loadBatmanAppearance", start)
        cleanup = source[start:end]
        self.assertIn("window.clearBatmanVisemeSchedule?.();", cleanup)
        self.assertLess(cleanup.index("window.clearBatmanVisemeSchedule?.();"), cleanup.index("expressionController?.dispose();"))

    def test_successful_model_replacement_uses_central_avatar_cleanup(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        start = source.index("async function loadBatmanModel()")
        end = source.index("window.setBatmanState =", start)
        loader = source[start:end]
        self.assertIn("clearCurrentAvatar();", loader)
        self.assertLess(loader.index("clearCurrentAvatar();"), loader.index("vrm = nextVrm;"))

    def test_pagehide_teardown_routes_through_avatar_cleanup(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        start = source.index('window.addEventListener("pagehide"')
        end = source.index('window.addEventListener("resize"', start)
        teardown = source[start:end]
        self.assertIn("clearCurrentAvatar();", teardown)


if __name__ == "__main__":
    unittest.main()
