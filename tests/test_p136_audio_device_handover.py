from pathlib import Path
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.playback_output import InterruptibleOutput


class FakeStream:
    def __init__(self, name, events=None, block=False, block_close=False):
        self.name = name
        self.events = events if events is not None else []
        self.active = True
        self.block = block
        self.entered = threading.Event()
        self.release = threading.Event()
        self.writes = []
        self.aborted = 0
        self.stopped = 0
        self.closed = 0
        self.block_close = block_close
        self.close_entered = threading.Event()
        self.release_close = threading.Event()

    def write(self, data):
        self.entered.set()
        if self.block:
            self.release.wait(timeout=2)
        if not self.active:
            raise RuntimeError("retired stream")
        self.writes.append(data)
        self.events.append(f"{self.name}.write")

    def abort(self):
        self.aborted += 1
        self.active = False
        self.release.set()
        self.events.append(f"{self.name}.abort")

    def stop(self):
        self.stopped += 1
        self.active = False
        self.events.append(f"{self.name}.stop")

    def close(self):
        self.close_entered.set()
        if self.block_close:
            self.release_close.wait(timeout=2)
        self.closed += 1
        self.events.append(f"{self.name}.close")


class OutputHandoverTests(unittest.TestCase):
    def test_open_retires_old_endpoint_before_factory_opens_new(self):
        events = []
        old = FakeStream("old", events)
        new = FakeStream("new", events)
        output = InterruptibleOutput()
        output.attach(old, generation=3)

        opened = output.open(
            lambda: (events.append("factory"), new)[1], generation=4
        )

        self.assertIs(opened, new)
        self.assertEqual(
            events[:4],
            ["old.abort", "old.stop", "old.close", "factory"],
        )
        self.assertEqual(old.aborted, 1)
        self.assertEqual(old.stopped, 1)
        self.assertEqual(old.closed, 1)

    def test_old_session_writer_cannot_write_to_replacement_endpoint(self):
        old = FakeStream("old")
        new = FakeStream("new")
        output = InterruptibleOutput()
        output.attach(old, generation=5)
        output.open(lambda: new, generation=5)

        self.assertFalse(output.write(b"old session", 5, old))
        self.assertTrue(output.write(b"new session", 5, new))
        self.assertEqual(old.writes, [])
        self.assertEqual(new.writes, [b"new session"])

    def test_handover_aborts_inflight_old_write_and_marks_it_stale(self):
        old = FakeStream("old", block=True)
        new = FakeStream("new")
        output = InterruptibleOutput()
        output.attach(old, generation=7)
        result = []

        writer = threading.Thread(
            target=lambda: result.append(output.write(b"old", 7, old))
        )
        writer.start()
        self.assertTrue(old.entered.wait(timeout=1))

        output.open(lambda: new, generation=7)
        writer.join(timeout=1)

        self.assertFalse(writer.is_alive())
        self.assertEqual(result, [False])
        self.assertEqual(old.aborted, 1)
        self.assertEqual(new.writes, [])

    def test_interrupt_during_open_rejects_and_closes_late_stream(self):
        output = InterruptibleOutput()
        late = FakeStream("late")

        def factory():
            output.interrupt(12)
            return late

        result = output.open(factory, generation=11)

        self.assertIsNone(result)
        self.assertIsNone(output._stream)
        self.assertEqual(late.aborted, 1)
        self.assertEqual(late.stopped, 1)
        self.assertEqual(late.closed, 1)
        self.assertFalse(output.write(b"stale", 11, late))

    def test_stale_generation_does_not_open_a_new_endpoint(self):
        output = InterruptibleOutput()
        output.interrupt(9)
        calls = []

        result = output.open(
            lambda: calls.append("opened") or FakeStream("late"),
            generation=8,
        )

        self.assertIsNone(result)
        self.assertEqual(calls, [])

    def test_failed_replacement_does_not_leave_old_endpoint_attached(self):
        old = FakeStream("old")
        output = InterruptibleOutput()
        output.attach(old, generation=2)

        def fail_open():
            raise OSError("device disappeared")

        with self.assertRaisesRegex(OSError, "device disappeared"):
            output.open(fail_open, generation=3)

        self.assertIsNone(output._stream)
        self.assertEqual(old.aborted, 1)
        self.assertEqual(old.closed, 1)
        self.assertFalse(output.write(b"no endpoint", 3))

    def test_detach_only_allows_current_owner_to_close_endpoint(self):
        first = FakeStream("first")
        second = FakeStream("second")
        output = InterruptibleOutput()
        output.attach(first, generation=1)
        output.attach(second, generation=1)

        self.assertFalse(output.detach(first))
        self.assertTrue(output.detach(second))
        self.assertFalse(output.detach(second))

    def test_retire_holds_lifecycle_lock_until_old_device_is_closed(self):
        events = []
        old = FakeStream("old", events, block_close=True)
        new = FakeStream("new", events)
        output = InterruptibleOutput()
        output.attach(old, generation=2)
        opened = threading.Event()

        retirer = threading.Thread(target=lambda: output.retire(old))
        retirer.start()
        self.assertTrue(old.close_entered.wait(timeout=1))

        def factory():
            events.append("factory")
            opened.set()
            return new

        opener = threading.Thread(target=lambda: output.open(factory, generation=3))
        opener.start()
        self.assertFalse(opened.wait(timeout=0.05))

        old.release_close.set()
        retirer.join(timeout=1)
        opener.join(timeout=1)

        self.assertFalse(retirer.is_alive())
        self.assertFalse(opener.is_alive())
        self.assertTrue(opened.is_set())
        self.assertLess(events.index("old.close"), events.index("factory"))

    def test_stale_retire_cannot_close_replacement_endpoint(self):
        old = FakeStream("old")
        new = FakeStream("new")
        output = InterruptibleOutput()
        output.attach(old, generation=4)
        output.open(lambda: new, generation=4)

        self.assertFalse(output.retire(old))
        self.assertEqual(new.closed, 0)
        self.assertTrue(output.write(b"current", 4, new))

    def test_main_opens_through_handover_and_binds_writer_to_stream(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("self._playback_output.open(", source)
        self.assertIn("self._playback_output.write, bytes(batch), generation, stream", source)
        self.assertIn("owned = self._playback_output.retire(stream)", source)
        self.assertIn("if owned:", source)


if __name__ == "__main__":
    unittest.main()
