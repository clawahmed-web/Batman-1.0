from pathlib import Path
import unittest


class DashboardSpeakerTestTests(unittest.TestCase):
    def test_speaker_test_uses_local_user_gesture_audio(self):
        page = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "app.html"
        source = page.read_text(encoding="utf-8")
        self.assertIn('id="speaker-test-btn"', source)
        self.assertIn("onclick=\"testSpeaker()\"", source)
        self.assertIn("async function testSpeaker()", source)
        self.assertIn("window.AudioContext || window.webkitAudioContext", source)
        self.assertIn("oscillator.frequency.setValueAtTime(440", source)
        self.assertIn("oscillator.stop(context.currentTime + 0.36)", source)

    def test_speaker_test_does_not_upload_or_record_audio(self):
        page = Path(__file__).resolve().parents[1] / "app" / "dashboard" / "static" / "app.html"
        source = page.read_text(encoding="utf-8")
        start = source.index("async function testSpeaker()")
        end = source.index("function doMic()", start)
        speaker = source[start:end]
        self.assertNotIn("fetch(", speaker)
        self.assertNotIn("MediaRecorder", speaker)
        self.assertIn("context.destination", speaker)


if __name__ == "__main__":
    unittest.main()
