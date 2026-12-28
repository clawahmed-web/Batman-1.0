from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BrowserVisemeBridgeTests(unittest.TestCase):
    def test_desktop_hud_forwards_real_audio_schedule_to_vrm(self):
        source = (ROOT / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
        self.assertIn("def push_visemes(self, frames, hop: float, at: float", source)
        self.assertIn("window.setBatmanVisemeSchedule", source)
        self.assertIn("allow_nan=False", source)

    def test_window_keeps_classic_hud_and_full_body_avatar_in_sync(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("def push_visemes(self, frames, hop: float, at: float", source)
        self.assertIn("self.hud.push_visemes(frames, hop, at, generation)", source)
        self.assertIn("widget.push_visemes(frames, hop, at, generation)", source)

    def test_preview_uses_timestamped_bounded_schedule_and_clears_after_playback(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("window.setBatmanVisemeSchedule", source)
        self.assertIn("createBatmanVisemeScheduler", source)
        self.assertIn("visemeScheduler.sample(Date.now() / 1000)", source)
        self.assertIn("updateBatmanVisemeClock();", source)
        self.assertIn("activeVisemeFrame = null", source)
        self.assertIn("expressionController?.update(delta, activeExpression, 0, blink, activeVisemeFrame)", source)


if __name__ == "__main__":
    unittest.main()
