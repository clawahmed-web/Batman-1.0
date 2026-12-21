from pathlib import Path
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.playback_output import InterruptibleOutput


class FakeOutputStream:
    def __init__(self):
        self.active = True
        self.aborted = 0
        self.started = 0
        self.writes = []
        self.entered_write = threading.Event()
        self.release_write = threading.Event()
        self.block_write = False

    def write(self, data):
        self.entered_write.set()
        if self.block_write:
            self.release_write.wait(timeout=2)
            if not self.active:
                raise RuntimeError("stream aborted")
        self.writes.append(data)

    def abort(self):
        self.aborted += 1
        self.active = False
        self.release_write.set()

    def start(self):
        self.started += 1
        self.active = True


class InterruptibleOutputTests(unittest.TestCase):
    def test_main_routes_interrupt_and_writes_through_output_controller(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("from core.playback_output import InterruptibleOutput", source)
        self.assertIn("self._playback_output = InterruptibleOutput()", source)
        self.assertIn("self._playback_output.open(", source)
        self.assertIn("self._playback_output.write, bytes(batch), generation, stream", source)
        self.assertIn("self._playback_output.interrupt(self._playback_generation)", source)
        self.assertIn("self._playback_output.write, bytes(batch), generation", source)
        self.assertIn("self._playback_output.retire(stream)", source)
        start = source.index("def interrupt(self) -> None:")
        end = source.index("def speak(self, text: str):", start)
        interrupt = source[start:end]
        self.assertLess(interrupt.index("self._playback_generation += 1"),
                        interrupt.index("self._playback_output.interrupt("))
        self.assertLess(interrupt.index("self._playback_output.interrupt("),
                        interrupt.index("q.get_nowait()"))

    def test_normal_speech_completion_does_not_abort_output_stream(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("def set_speaking(self, value: bool,")
        end = source.index("def set_push_to_talk", start)
        self.assertNotIn("_playback_output.interrupt", source[start:end])

    def test_interrupt_aborts_active_stream_and_rejects_old_generation(self):
        stream = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(stream, generation=4)

        self.assertTrue(output.interrupt(5))
        self.assertEqual(stream.aborted, 1)
        self.assertFalse(output.write(b"stale", generation=4))
        self.assertEqual(stream.writes, [])

    def test_new_generation_restarts_aborted_stream(self):
        stream = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(stream, generation=2)
        self.assertTrue(output.interrupt(3))

        self.assertTrue(output.write(b"new turn", generation=3))
        self.assertEqual(stream.started, 1)
        self.assertEqual(stream.writes, [b"new turn"])

    def test_abort_unblocks_inflight_write_and_marks_it_stale(self):
        stream = FakeOutputStream()
        stream.block_write = True
        output = InterruptibleOutput()
        output.attach(stream, generation=7)
        result = []

        writer = threading.Thread(
            target=lambda: result.append(output.write(b"old turn", generation=7))
        )
        writer.start()
        self.assertTrue(stream.entered_write.wait(timeout=1))
        self.assertTrue(output.interrupt(8))
        writer.join(timeout=1)

        self.assertFalse(writer.is_alive())
        self.assertEqual(result, [False])
        self.assertEqual(stream.writes, [])

    def test_inflight_write_from_detached_stream_is_not_reported_successful(self):
        old_stream = FakeOutputStream()
        old_stream.block_write = True
        replacement = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(old_stream, generation=4)
        result = []

        writer = threading.Thread(
            target=lambda: result.append(output.write(b"old device", generation=4))
        )
        writer.start()
        self.assertTrue(old_stream.entered_write.wait(timeout=1))

        output.detach(old_stream)
        output.attach(replacement, generation=4)
        old_stream.release_write.set()
        writer.join(timeout=1)

        self.assertFalse(writer.is_alive())
        self.assertEqual(result, [False])
        self.assertEqual(old_stream.writes, [b"old device"])
        self.assertEqual(replacement.writes, [])

    def test_error_from_detached_stream_is_suppressed_as_stale(self):
        old_stream = FakeOutputStream()
        old_stream.block_write = True
        replacement = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(old_stream, generation=10)
        result = []
        errors = []

        def write_old_stream():
            try:
                result.append(output.write(b"detached failure", generation=10))
            except Exception as exc:
                errors.append(exc)

        writer = threading.Thread(target=write_old_stream)
        writer.start()
        self.assertTrue(old_stream.entered_write.wait(timeout=1))
        output.detach(old_stream)
        output.attach(replacement, generation=10)
        old_stream.active = False
        old_stream.release_write.set()
        writer.join(timeout=1)

        self.assertFalse(writer.is_alive())
        self.assertEqual(result, [False])
        self.assertEqual(errors, [])
        self.assertEqual(replacement.writes, [])

    def test_detach_invalidates_stream_epoch_even_without_generation_change(self):
        first = FakeOutputStream()
        second = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(first, generation=6)
        output.detach(first)
        output.attach(second, generation=6)

        self.assertTrue(output.write(b"current device", generation=6))
        self.assertEqual(first.writes, [])
        self.assertEqual(second.writes, [b"current device"])

    def test_detach_makes_later_writes_noops(self):
        stream = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(stream, generation=1)
        output.detach(stream)
        self.assertFalse(output.write(b"ignored", generation=1))
        self.assertEqual(stream.writes, [])

    def test_stale_interrupt_does_not_move_generation_backwards(self):
        stream = FakeOutputStream()
        output = InterruptibleOutput()
        output.attach(stream, generation=9)
        self.assertFalse(output.interrupt(8))
        self.assertEqual(stream.aborted, 0)
        self.assertTrue(stream.active)
        self.assertFalse(output.write(b"old", generation=8))
        self.assertEqual(stream.writes, [])


if __name__ == "__main__":
    unittest.main()
