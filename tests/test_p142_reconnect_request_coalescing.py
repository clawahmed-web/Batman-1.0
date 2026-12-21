from pathlib import Path
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.reconnect_requests import ReconnectRequestState


class ReconnectRequestStateTests(unittest.TestCase):
    def test_single_request_is_preserved(self):
        state = ReconnectRequestState()
        state.request(True, "audio device")
        self.assertEqual(state.consume(), {
            "keep_context": True, "reason": "audio device"
        })
        self.assertFalse(state.pending)

    def test_multiple_resumable_requests_are_coalesced(self):
        state = ReconnectRequestState()
        state.request(True, "audio device")
        state.request(True, "microphone callback stall")
        result = state.consume()
        self.assertTrue(result["keep_context"])
        self.assertIn("audio device", result["reason"])
        self.assertIn("microphone callback stall", result["reason"])

    def test_fresh_session_request_wins_when_it_arrives_first(self):
        state = ReconnectRequestState()
        state.request(False, "new voice")
        state.request(True, "audio device")
        result = state.consume()
        self.assertFalse(result["keep_context"])
        self.assertIn("new voice", result["reason"])

    def test_fresh_session_request_wins_when_it_arrives_last(self):
        state = ReconnectRequestState()
        state.request(True, "audio device")
        state.request(False, "new voice")
        result = state.consume()
        self.assertFalse(result["keep_context"])
        self.assertIn("audio device", result["reason"])
        self.assertIn("new voice", result["reason"])

    def test_consumption_starts_a_clean_new_batch(self):
        state = ReconnectRequestState()
        state.request(False, "new voice")
        state.consume()
        state.request(True, "network retry")
        self.assertEqual(state.consume(), {
            "keep_context": True, "reason": "network retry"
        })

    def test_reasons_are_deduplicated_and_bounded(self):
        state = ReconnectRequestState(max_reasons=2)
        state.request(True, "device")
        state.request(True, "device")
        state.request(True, "network")
        state.request(True, "callback stall")
        result = state.consume()
        self.assertEqual(result["reason"], "device + network + additional reconnect causes")

    def test_concurrent_fresh_session_request_cannot_be_overwritten(self):
        state = ReconnectRequestState()
        barrier = threading.Barrier(10)
        def submit(index):
            barrier.wait(timeout=2)
            state.request(index != 0, "voice reset" if index == 0 else "device event")
        workers = [threading.Thread(target=submit, args=(i,)) for i in range(9)]
        for worker in workers:
            worker.start()
        barrier.wait(timeout=2)
        for worker in workers:
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
        result = state.consume()
        self.assertFalse(result["keep_context"])
        self.assertIn("voice reset", result["reason"])


class ReconnectRequestIntegrationTests(unittest.TestCase):
    def test_session_consumes_coalesced_state_not_last_writer_fields(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("self._reconnect_requests.request(keep_context, reason)", source)
        self.assertIn("request = self._reconnect_requests.consume()", source)
        self.assertNotIn("self._reconnect_keep", source)
        self.assertNotIn("self._reconnect_reason", source)

    def test_pending_request_is_not_cleared_at_new_session_start(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("if not self._reconnect_requests.pending:", source)
        self.assertIn("self._reconnect_event.clear()", source)


if __name__ == "__main__":
    unittest.main()
