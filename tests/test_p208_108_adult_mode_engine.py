"""P208.108: the engine process starts verified, on loopback, and stops for real."""
import hashlib
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode_engine as engine


class FakeProcess:
    def __init__(self, argv, **options):
        self.argv = argv
        self.options = options
        self.terminated = False
        self.killed = False
        self._done = False
        self._hang_once = options.pop("_hang_once", False)

    def poll(self):
        return 0 if self._done else None

    def terminate(self):
        self.terminated = True
        self._done = True

    def kill(self):
        self.killed = True
        self._done = True

    def wait(self, timeout=None):
        if self._hang_once and self.terminated and not self.killed:
            self._hang_once = False
            raise subprocess.TimeoutExpired(cmd="engine", timeout=timeout or 0)
        return 0


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.model = self.root / "model.gguf"
        self.model.write_bytes(b"weights")
        self.sha = hashlib.sha256(b"weights").hexdigest()

    def _spec(self, **overrides):
        values = {
            "command": ("engine", "--model", str(self.model)),
            "model_path": self.model,
            "model_sha256": self.sha,
        }
        values.update(overrides)
        return engine.EngineSpec(**values)

    def test_a_matching_model_file_is_accepted(self):
        self.assertEqual(engine.verify(self._spec()), self.model)

    def test_a_missing_model_file_stops_the_start(self):
        with self.assertRaises(engine.EngineError):
            engine.verify(self._spec(model_path=self.root / "absent.gguf"))

    def test_a_checksum_mismatch_stops_the_start(self):
        with self.assertRaises(engine.EngineError):
            engine.verify(self._spec(model_sha256="0" * 64))

    def test_the_engine_may_not_listen_on_a_public_address(self):
        with self.assertRaises(engine.EngineError):
            self._spec(host="0.0.0.0")

    def test_an_empty_command_is_refused(self):
        with self.assertRaises(engine.EngineError):
            self._spec(command=())

    def test_the_port_must_be_usable(self):
        with self.assertRaises(engine.EngineError):
            self._spec(port=80)

    def test_a_short_checksum_is_refused(self):
        with self.assertRaises(engine.EngineError):
            self._spec(model_sha256="abc")

    def test_start_launches_without_a_shell(self):
        calls = {}

        def fake(argv, **options):
            calls["argv"], calls["options"] = argv, options
            return FakeProcess(argv, **options)

        supervisor = engine.Supervisor(self._spec(), popen=fake)
        supervisor.start()
        self.assertEqual(calls["options"]["shell"], False)
        self.assertEqual(calls["argv"][0], "engine")
        self.assertTrue(supervisor.is_running())

    def test_a_second_start_is_refused(self):
        supervisor = engine.Supervisor(self._spec(), popen=FakeProcess)
        supervisor.start()
        with self.assertRaises(engine.EngineError):
            supervisor.start()

    def test_stop_terminates_the_process(self):
        process = FakeProcess([])
        supervisor = engine.Supervisor(self._spec(), popen=lambda *a, **k: process)
        supervisor.start()
        supervisor.stop()
        self.assertTrue(process.terminated)
        self.assertFalse(supervisor.is_running())

    def test_stop_kills_a_process_that_will_not_leave(self):
        process = FakeProcess([], _hang_once=True)
        supervisor = engine.Supervisor(self._spec(), popen=lambda *a, **k: process)
        supervisor.start()
        supervisor.stop(timeout=0.01)
        self.assertTrue(process.killed)

    def test_cancel_stops_and_marks_the_supervisor(self):
        process = FakeProcess([])
        supervisor = engine.Supervisor(self._spec(), popen=lambda *a, **k: process)
        supervisor.start()
        supervisor.cancel()
        self.assertTrue(supervisor.cancelled)
        self.assertTrue(process.terminated)

    def test_the_endpoint_is_loopback(self):
        self.assertEqual(
            engine.Supervisor(self._spec()).endpoint(), "http://127.0.0.1:8080/"
        )
        self.assertEqual(
            engine.Supervisor(self._spec(host="localhost")).endpoint(),
            "http://127.0.0.1:8080/",
        )

    def test_starting_opens_no_socket(self):
        def refuse(*_args, **_kwargs):
            raise AssertionError("starting the engine must not open a socket here")

        supervisor = engine.Supervisor(self._spec(), popen=FakeProcess)
        with patch.object(socket, "socket", refuse), patch.object(socket, "create_connection", refuse):
            supervisor.start()


if __name__ == "__main__":
    unittest.main()
