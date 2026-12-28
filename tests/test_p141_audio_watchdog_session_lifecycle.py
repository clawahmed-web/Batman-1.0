from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.audio_liveness import AudioLivenessWatchdog


class AudioWatchdogSessionLifecycleTests(unittest.TestCase):
    def test_liveness_polling_is_owned_by_listen_task(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("async def _listen_audio(self):")
        end = source.index("async def _flush_pending_vision", start)
        listen = source[start:end]
        self.assertIn("next_liveness_check = time.monotonic() + 2.0", listen)
        self.assertIn("self._audio_liveness.observe(now=now)", listen)
        self.assertIn("finally:", listen)
        self.assertIn("self._audio_liveness.set_stream_active(False)", listen)
        self.assertNotIn("asyncio.create_task(", listen)
        self.assertNotIn("_keep_task(", listen)
        self.assertNotIn("_watch_audio_liveness", source)

    def test_watchdog_deactivates_before_stream_context_exits(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("with _mic_stream:")
        end = source.index("except Exception as e:", start)
        deactivate = source.index("self._audio_liveness.set_stream_active(False)", start)
        self.assertLess(deactivate, end)

    def test_inactive_stream_requests_context_preserving_reconnect(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('reason="microphone stream inactive"', source)
        self.assertIn('reason="microphone callback stall"', source)
        self.assertIn("keep_context=True", source)

    def test_late_callback_after_deactivation_is_ignored(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=1)
        watchdog.set_stream_active(True, now=10)
        watchdog.set_stream_active(False, now=11)
        watchdog.record_callback(now=12)
        state = watchdog.snapshot(now=30)
        self.assertFalse(state["active"])
        self.assertIsNone(state["last_callback_age_s"])
        self.assertFalse(state["stalled"])

    def test_new_stream_starts_with_clean_heartbeat_state(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=1)
        watchdog.set_stream_active(True, now=10)
        self.assertTrue(watchdog.observe(now=19))
        watchdog.set_stream_active(False, now=20)
        watchdog.set_stream_active(True, now=50)
        self.assertFalse(watchdog.snapshot(now=51)["stalled"])
        self.assertEqual(watchdog.snapshot(now=51)["last_callback_age_s"], 1.0)
        self.assertFalse(watchdog.observe(now=57))


if __name__ == "__main__":
    unittest.main()