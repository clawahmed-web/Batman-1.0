"""P208.112: a run is measured and the numbers are kept for the report."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import (
    adult_mode,
    adult_mode_metrics as metrics,
    adult_mode_provider as provider,
    adult_mode_storage as storage,
)


def _request(**overrides):
    values = {"text": "hello", "profile_id": "explicit-jarvis", "session_id": "s-1"}
    values.update(overrides)
    return provider.ProviderRequest(**values)


class _Clock:
    def __init__(self, steps):
        self.steps = list(steps)
        self.now = 0.0

    def __call__(self):
        value = self.now
        if self.steps:
            self.now += self.steps.pop(0)
        return value


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_a_finished_run_is_measured(self):
        backend = provider.FakeBackend(replies=("one two three",))
        measurement = metrics.measure(backend, _request(), model_id="tiny-story-1b",
                                      clock=_Clock([2.0]))
        self.assertEqual(measurement.tokens, 3)
        self.assertEqual(measurement.finish_reason, "stop")
        self.assertEqual(measurement.error, "")

    def test_speed_is_tokens_over_the_time_it_took(self):
        backend = provider.FakeBackend(replies=("one two three four",))
        measurement = metrics.measure(backend, _request(), model_id="m", clock=_Clock([2.0]))
        self.assertEqual(measurement.tokens_per_second, 2.0)

    def test_a_cancelled_run_is_recorded_as_cancelled(self):
        backend = provider.FakeBackend()
        backend.cancel()
        measurement = metrics.measure(backend, _request(), model_id="m", clock=_Clock([0.5]))
        self.assertEqual(measurement.finish_reason, "cancelled")
        self.assertEqual(measurement.tokens, 0)

    def test_a_failed_run_keeps_its_error(self):
        backend = provider.FakeBackend(fail_with="engine stopped")
        measurement = metrics.measure(backend, _request(), model_id="m", clock=_Clock([0.1]))
        self.assertEqual(measurement.error, "engine stopped")

    def test_the_measurement_names_the_model_and_profile(self):
        measurement = metrics.measure(provider.FakeBackend(), _request(), model_id="m",
                                      clock=_Clock([1.0]))
        self.assertEqual(measurement.model_id, "m")
        self.assertEqual(measurement.profile_id, "explicit-jarvis")

    def test_measurements_are_listed_newest_last(self):
        for index in range(3):
            metrics.measure(provider.FakeBackend(), _request(), model_id=f"m{index}",
                            clock=_Clock([1.0]))
        self.assertEqual([row.model_id for row in metrics.rows()], ["m0", "m1", "m2"])

    def test_the_summary_counts_finished_runs_only(self):
        metrics.measure(provider.FakeBackend(), _request(), model_id="m", clock=_Clock([1.0]))
        metrics.measure(provider.FakeBackend(fail_with="boom"), _request(), model_id="m",
                        clock=_Clock([1.0]))
        summary = metrics.summary()
        self.assertEqual(summary["runs"], 2)
        self.assertEqual(summary["finished"], 1)

    def test_memory_is_unknown_without_the_reading_library(self):
        with patch.dict("sys.modules", {"psutil": None}):
            measurement = metrics.measure(provider.FakeBackend(), _request(), model_id="m",
                                          clock=_Clock([1.0]))
        self.assertIsNone(measurement.peak_memory_mb)

    def test_measuring_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            metrics.measure(provider.FakeBackend(), _request(), model_id="m")

    def test_the_measurement_file_is_private(self):
        metrics.measure(provider.FakeBackend(), _request(), model_id="m", clock=_Clock([1.0]))
        path = metrics.metrics_path()
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_a_measurement_needs_its_model(self):
        with self.assertRaises(metrics.MetricsError):
            metrics.Measurement(model_id="", profile_id="p", session_id="s", seconds=1.0,
                                first_token_seconds=1.0, tokens=1, finish_reason="stop")


if __name__ == "__main__":
    unittest.main()
