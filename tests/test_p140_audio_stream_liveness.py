from pathlib import Path
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.audio_liveness import AudioLivenessWatchdog


class AudioLivenessWatchdogTests(unittest.TestCase):
    def test_inactive_stream_never_reports_stall(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=2)
        self.assertFalse(watchdog.observe(now=100))
        self.assertFalse(watchdog.observe(now=1000))

    def test_stream_start_gets_a_full_initial_grace_period(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=2)
        watchdog.set_stream_active(True, now=100)
        self.assertFalse(watchdog.observe(now=107.9))
        self.assertFalse(watchdog.observe(now=108.0))
        self.assertTrue(watchdog.observe(now=110.0))

    def test_short_callback_gap_is_ignored(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=2)
        watchdog.set_stream_active(True, now=100)
        self.assertFalse(watchdog.observe(now=109))
        watchdog.record_callback(now=109.1)
        self.assertFalse(watchdog.observe(now=117.0))
        self.assertFalse(watchdog.observe(now=118.0))

    def test_one_stale_observation_is_not_enough(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=2)
        watchdog.set_stream_active(True, now=100)
        self.assertFalse(watchdog.observe(now=109))
        self.assertFalse(watchdog.snapshot(now=109)["stalled"])
        self.assertTrue(watchdog.observe(now=111))
        self.assertTrue(watchdog.snapshot(now=111)["stalled"])

    def test_stall_is_reported_once_until_a_callback_recovers(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=2)
        watchdog.set_stream_active(True, now=100)
        self.assertFalse(watchdog.observe(now=109))
        self.assertTrue(watchdog.observe(now=111))
        self.assertFalse(watchdog.observe(now=113))
        watchdog.record_callback(now=114)
        self.assertFalse(watchdog.observe(now=121))
        self.assertFalse(watchdog.observe(now=122))
        self.assertTrue(watchdog.observe(now=123))

    def test_stream_deactivation_clears_stale_state(self):
        watchdog = AudioLivenessWatchdog(stale_after=8, confirmations=1)
        watchdog.set_stream_active(True, now=100)
        self.assertTrue(watchdog.observe(now=109))
        watchdog.set_stream_active(False)
        self.assertFalse(watchdog.observe(now=1000))
        self.assertFalse(watchdog.snapshot(now=1000)["active"])

    def test_concurrent_callbacks_remain_safe(self):
        watchdog = AudioLivenessWatchdog()
        watchdog.set_stream_active(True, now=100)
        workers = [threading.Thread(target=lambda: [
            watchdog.record_callback() for _ in range(300)
        ]) for _ in range(4)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
        state = watchdog.snapshot()
        self.assertTrue(state["active"])
        self.assertIsNotNone(state["last_callback_age_s"])


class AudioLivenessIntegrationTests(unittest.TestCase):
    def test_microphone_callback_updates_heartbeat_before_audio_gates(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        callback = source.index("def callback(indata, frames, time_info, status):")
        heartbeat = source.index("self._audio_liveness.record_callback()", callback)
        lock_gate = source.index("if inputlock.held():", callback)
        wake_gate = source.index("if self._wake_enabled and not self._awake:", callback)
        self.assertLess(callback, heartbeat)
        self.assertLess(heartbeat, lock_gate)
        self.assertLess(heartbeat, wake_gate)

    def test_watchdog_reconnects_with_context_after_confirmed_stall(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("self._audio_liveness.observe(now=now)", source)
        self.assertIn('reason="microphone callback stall"', source)
        self.assertIn("keep_context=True", source)
        self.assertIn("next_liveness_check = now + 2.0", source)
        self.assertNotIn("async def _watch_audio_liveness", source)


if __name__ == "__main__":
    unittest.main()
