from pathlib import Path
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.audio_health import AudioHealthMonitor


class AudioHealthMonitorTests(unittest.TestCase):
    def test_input_callbacks_count_frames_and_portaudio_flags(self):
        health = AudioHealthMonitor()
        health.record_input(480, type("Status", (), {
            "input_overflow": True, "input_underflow": False,
        })())
        health.record_input(320, type("Status", (), {
            "input_overflow": False, "input_underflow": True,
        })())

        state = health.snapshot()
        self.assertEqual(state["input_callbacks"], 2)
        self.assertEqual(state["input_frames"], 800)
        self.assertEqual(state["input_overflows"], 1)
        self.assertEqual(state["input_underflows"], 1)
        self.assertIsNotNone(state["input_age_s"])

    def test_output_writes_track_bytes_and_activity_age(self):
        health = AudioHealthMonitor()
        health.record_output(2048)
        health.record_output(1024)

        state = health.snapshot()
        self.assertEqual(state["output_writes"], 2)
        self.assertEqual(state["output_bytes"], 3072)
        self.assertIsNotNone(state["output_age_s"])

    def test_errors_fallbacks_and_reconnect_reasons_are_visible(self):
        health = AudioHealthMonitor()
        health.record_output_error(RuntimeError("device removed"))
        health.record_fallback("output", "device removed")
        health.record_reconnect("audio device availability")

        state = health.snapshot()
        self.assertEqual(state["output_errors"], 1)
        self.assertEqual(state["fallbacks"], 1)
        self.assertEqual(state["reconnects"], 1)
        self.assertEqual(state["last_reconnect_reason"], "audio device availability")
        self.assertIn("device removed", state["last_error"])

    def test_snapshot_before_activity_is_safe(self):
        state = AudioHealthMonitor().snapshot()
        self.assertEqual(state["input_callbacks"], 0)
        self.assertEqual(state["output_writes"], 0)
        self.assertIsNone(state["input_age_s"])
        self.assertIsNone(state["output_age_s"])

    def test_concurrent_callback_updates_are_not_lost(self):
        health = AudioHealthMonitor()
        workers = [
            threading.Thread(
                target=lambda: [health.record_input(160) for _ in range(250)]
            )
            for _ in range(4)
        ]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())

        state = health.snapshot()
        self.assertEqual(state["input_callbacks"], 1000)
        self.assertEqual(state["input_frames"], 160000)


class AudioHealthIntegrationTests(unittest.TestCase):
    def test_live_audio_paths_feed_runtime_monitor(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("self._audio_health = AudioHealthMonitor()", main)
        self.assertIn("self._audio_health.record_input(frames, status)", main)
        self.assertIn("self._audio_health.record_output(len(batch))", main)
        self.assertIn("self._audio_health.record_output_error(e)", main)
        self.assertIn("self._audio_health.record_reconnect(reason)", main)
        self.assertIn('record_fallback("input", _e)', main)
        self.assertIn('record_fallback("output", _e)', main)

    def test_health_snapshot_is_wired_to_audio_device_overlay(self):
        ui = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        window = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        overlay = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        self.assertIn("self.ui.get_audio_health = self._audio_health.snapshot", 
                      (ROOT / "app" / "main.py").read_text(encoding="utf-8"))
        self.assertIn("def get_audio_health(self)", ui)
        self.assertIn("get_health=self.get_audio_health", window)
        self.assertIn("RUNTIME  •  MIC callbacks", overlay)
        self.assertIn("SPK writes", overlay)
        self.assertIn("Reconnects", overlay)


if __name__ == "__main__":
    unittest.main()
