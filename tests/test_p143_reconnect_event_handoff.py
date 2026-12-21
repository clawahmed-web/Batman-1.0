"""Deterministic regressions for reconnect event/request handoff."""
import asyncio
import threading
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from core.reconnect_requests import ReconnectRequestState


class ReconnectEventHarness:
    """Mirror production ordering: publish state, schedule Event.set,
    then wait -> consume -> clear without yielding between consume and clear.
    """
    def __init__(self):
        self.loop = asyncio.get_running_loop()
        self.event = asyncio.Event()
        self.requests = ReconnectRequestState()

    def request(self, keep_context=True, reason=""):
        self.requests.request(keep_context, reason)
        self.loop.call_soon_threadsafe(self.event.set)

    async def next_batch(self):
        while True:
            await self.event.wait()
            batch = self.requests.consume()
            self.event.clear()
            if batch is not None:
                return batch

    def begin_session(self):
        if not self.requests.pending:
            self.event.clear()


class ReconnectEventHandoffTests(unittest.IsolatedAsyncioTestCase):
    async def test_simultaneous_sources_become_one_rebuild_batch(self):
        bridge = ReconnectEventHarness()
        bridge.request(True, "audio device")
        bridge.request(True, "microphone callback stall")
        bridge.request(True, "microphone stream inactive")
        batch = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertTrue(batch["keep_context"])
        for reason in ("audio device", "microphone callback stall", "microphone stream inactive"):
            self.assertIn(reason, batch["reason"])
        self.assertFalse(bridge.requests.pending)

    async def test_duplicate_scheduled_set_callbacks_do_not_create_empty_batch(self):
        bridge = ReconnectEventHarness()
        bridge.request(True, "audio device")
        bridge.request(True, "audio device")
        first = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertEqual(first["reason"], "audio device")
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(bridge.next_batch(), timeout=0.03)

    async def test_request_during_old_session_unwind_survives_new_session_start(self):
        bridge = ReconnectEventHarness()
        bridge.request(True, "first failure")
        first = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertEqual(first["reason"], "first failure")
        bridge.request(False, "new voice")
        bridge.begin_session()
        second = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertFalse(second["keep_context"])
        self.assertEqual(second["reason"], "new voice")

    async def test_worker_thread_request_is_visible_to_event_loop(self):
        bridge = ReconnectEventHarness()
        worker = threading.Thread(target=bridge.request, kwargs={
            "keep_context": True, "reason": "worker signal"
        })
        worker.start()
        worker.join(timeout=1)
        self.assertFalse(worker.is_alive())
        batch = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertEqual(batch["reason"], "worker signal")

    async def test_request_after_first_batch_is_a_distinct_second_batch(self):
        bridge = ReconnectEventHarness()
        bridge.request(True, "first")
        first = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertEqual(first["reason"], "first")
        bridge.request(True, "arrived during teardown")
        bridge.begin_session()
        second = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertEqual(second["reason"], "arrived during teardown")

    async def test_fresh_session_precedence_survives_concurrent_reasons(self):
        bridge = ReconnectEventHarness()
        bridge.request(True, "device changed")
        bridge.request(False, "voice changed")
        bridge.request(True, "callback stalled")
        batch = await asyncio.wait_for(bridge.next_batch(), timeout=1)
        self.assertFalse(batch["keep_context"])
        self.assertIn("voice changed", batch["reason"])


class ProductionHandoffContractTests(unittest.TestCase):
    def test_production_keeps_consume_clear_and_empty_batch_guard(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        consume = source.index("request = self._reconnect_requests.consume()")
        clear = source.index("self._reconnect_event.clear()", consume)
        self.assertLess(consume, clear)
        self.assertIn("if request is None:", source[clear:clear + 180])
        self.assertIn("if not self._reconnect_requests.pending:", source)
        self.assertIn("loop.call_soon_threadsafe(ev.set)", source)

    def test_reconnect_metadata_is_not_last_writer_wins(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("self._reconnect_keep", source)
        self.assertNotIn("self._reconnect_reason", source)
        self.assertIn("self._reconnect_requests.request(keep_context, reason)", source)


if __name__ == "__main__":
    unittest.main()
