"""Runtime resource quiescence gates a clean process handoff."""
import sys
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.playback_output import InterruptibleOutput
from core.tasks.engine import TaskEngine
from core.routines.engine import RoutineEngine


class FakeAudioStream:
    def __init__(self):
        self.calls = []

    def abort(self):
        self.calls.append("abort")

    def stop(self):
        self.calls.append("stop")

    def close(self):
        self.calls.append("close")


class RuntimeResourceQuiescenceTests(unittest.TestCase):
    def test_playback_retire_closes_the_owned_stream(self):
        output = InterruptibleOutput()
        stream = FakeAudioStream()
        output.attach(stream)
        self.assertTrue(output.retire())
        self.assertEqual(stream.calls, ["abort", "stop", "close"])
        self.assertFalse(output.retire())

    def test_task_shutdown_joins_scheduler_and_workers_with_one_deadline(self):
        engine = object.__new__(TaskEngine)
        engine._stop = threading.Event()
        engine._wake = threading.Event()
        engine._lock = threading.RLock()
        engine._flags = {"worker": {"halt": False}}
        release_worker = threading.Event()
        worker = threading.Thread(target=release_worker.wait, name="p149-test-worker")
        scheduler_started = threading.Event()
        def run_scheduler():
            scheduler_started.set()
            engine._stop.wait()
        scheduler = threading.Thread(target=run_scheduler, name="p149-test-scheduler")
        engine._workers = {"worker": worker}
        engine._thread = scheduler
        worker.start()
        scheduler.start()
        self.assertTrue(scheduler_started.wait(1.0))

        self.assertFalse(engine.shutdown(wait=0.02))
        self.assertFalse(scheduler.is_alive())
        self.assertTrue(worker.is_alive())
        release_worker.set()
        self.assertTrue(engine.shutdown(wait=1.0))
        self.assertFalse(worker.is_alive())
        self.assertTrue(engine._flags["worker"]["halt"])

    def test_task_shutdown_called_by_owned_worker_reports_not_quiescent(self):
        engine = object.__new__(TaskEngine)
        engine._stop = threading.Event()
        engine._wake = threading.Event()
        engine._lock = threading.RLock()
        engine._flags = {"worker": {"halt": False}}
        result = []
        ready = threading.Event()

        def shutdown_from_worker():
            ready.set()
            result.append(engine.shutdown(wait=0.1))

        worker = threading.Thread(target=shutdown_from_worker, name="p149-self-shutdown")
        engine._workers = {"worker": worker}
        engine._thread = None
        worker.start()
        self.assertTrue(ready.wait(1.0))
        worker.join(1.0)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result, [False])
        self.assertTrue(engine.shutdown(wait=0.0))

    def test_routine_shutdown_joins_its_scheduler_thread(self):
        engine = object.__new__(RoutineEngine)
        engine._stop = threading.Event()
        engine._wake = threading.Event()
        scheduler_started = threading.Event()
        def run_scheduler():
            scheduler_started.set()
            engine._stop.wait()
        scheduler = threading.Thread(target=run_scheduler, name="p149-test-routine-scheduler")
        engine._thread = scheduler
        scheduler.start()
        self.assertTrue(scheduler_started.wait(1.0))
        self.assertTrue(engine.shutdown(wait=1.0))
        self.assertFalse(scheduler.is_alive())

    def test_shutdown_with_no_owned_threads_is_successful(self):
        engine = object.__new__(TaskEngine)
        engine._stop = threading.Event()
        engine._wake = threading.Event()
        engine._lock = threading.RLock()
        engine._flags = {}
        engine._workers = {}
        engine._thread = None
        self.assertTrue(engine.shutdown(wait=0.0))

    def test_production_finish_retires_audio_and_clears_liveness(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("    def finish(self, timeout: float = 15.0) -> bool:")
        end = source.index("    # ── Routines (core/routines)", start)
        method = source[start:end]
        # P153 centralizes cleanup so every release step runs even when
        # an earlier step fails. Assert the callable handoff and its order,
        # rather than requiring the pre-P153 inline-call syntax.
        self.assertIn("self._finished = run_cleanup_steps(", method)
        retire = method.index("self._playback_output.retire,")
        liveness = method.index("self._audio_liveness.set_stream_active(False)")
        stop_engines = method.index("self._stop_engines,")
        self.assertLess(retire, liveness)
        self.assertLess(liveness, stop_engines)
        self.assertIn("with self._finish_lock:", method)

    def test_restart_waits_for_task_engine_quiescence(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        engine = (ROOT / "app" / "core" / "tasks" / "engine.py").read_text(encoding="utf-8")
        self.assertIn("routines.shutdown(wait=5.0)", main)
        self.assertIn("eng.shutdown(wait=5.0)", main)
        self.assertIn("if jarvis is not None and not jarvis.finish():", main)
        self.assertIn("Restart waiting for background cleanup", main)
        self.assertIn("return not any(", engine)
        self.assertIn("for th in [*workers, scheduler]", engine)
        routines = (ROOT / "app" / "core" / "routines" / "engine.py").read_text(encoding="utf-8")
        self.assertIn("def shutdown(self, wait: float = 0.0) -> bool:", routines)
        self.assertIn("thread.join(max(0.0, float(wait)))", routines)

    def test_task_shutdown_uses_a_single_bounded_deadline(self):
        engine = (ROOT / "app" / "core" / "tasks" / "engine.py").read_text(encoding="utf-8")
        start = engine.index("    def shutdown(self, wait: float = 0.0) -> bool:")
        end = engine.index("    def _recover(", start)
        method = engine[start:end]
        self.assertEqual(method.count("deadline = time.monotonic()"), 1)
        self.assertIn("th.join(max(0.0, deadline - time.monotonic()))", method)
        self.assertIn("scheduler = self._thread", method)


if __name__ == "__main__":
    unittest.main()
