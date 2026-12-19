from pathlib import Path
import unittest


class DashboardAudioUiTests(unittest.TestCase):
    def test_mobile_dashboard_exposes_live_phone_mic_health(self):
        page = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "app.html"
        source = page.read_text(encoding="utf-8")
        self.assertIn('id="mic-health"', source)
        self.assertIn("function _refreshMicHealth()", source)
        self.assertIn("'/api/phone-audio/status'", source)
        self.assertIn("state.frames_dropped", source)
        self.assertIn("MIC LIVE", source)
        self.assertIn("MIC BUSY", source)
        self.assertIn("mic-meter-fill", source)
        self.assertIn("state.audio_level", source)
        self.assertIn("state.peak_level", source)

    def test_mobile_dashboard_explains_expired_or_busy_phone_stream(self):
        page = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "app.html"
        source = page.read_text(encoding="utf-8")
        self.assertIn("event.code === 4001", source)
        self.assertIn("event.code === 4002", source)
        self.assertIn("function _stopMicHealth()", source)


if __name__ == "__main__":
    unittest.main()
