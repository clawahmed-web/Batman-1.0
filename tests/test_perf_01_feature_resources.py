"""Performance: a feature is measured on its own, and the report says what it does not know.

The matrix asks for RAM and CPU per feature; the app measured the machine. This test
holds the rules of the per-feature measurement, including the one that keeps a report
honest: a number that was not measured is named as missing, not left to look like zero.

- a measurement needs a name;
- a block records wall time and CPU time, and both grow with the work;
- a block that raises still records, marked failed, and the error still reaches the
  caller;
- records append to one file and survive a restart;
- the report aggregates runs, mean and worst time, largest memory, failures;
- the report names GPU and VRAM as not measured, and says memory is not a peak.
"""
import tempfile
import time
import unittest
from pathlib import Path

from core import feature_resources as perf


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / perf.RECORD_NAME

    def test_a_measurement_records_time_and_cpu(self):
        with perf.measure("slow_thing", path=self.path) as outcome:
            deadline = time.perf_counter() + 0.05
            while time.perf_counter() < deadline:
                pass
        self.assertFalse(outcome["failed"])
        record = perf.read(self.path)[0]
        self.assertEqual(record["feature"], "slow_thing")
        self.assertGreater(record["seconds"], 0.04)
        self.assertGreater(record["cpu_seconds"], 0.0)
        self.assertFalse(record["memory_is_peak"])

    def test_a_measurement_without_a_name_is_refused(self):
        with self.assertRaises(perf.FeatureResourceError):
            with perf.measure("   ", path=self.path):
                pass
        self.assertFalse(self.path.exists())

    def test_a_failing_block_is_recorded_and_the_error_still_rises(self):
        with self.assertRaises(ValueError):
            with perf.measure("broken_thing", path=self.path):
                raise ValueError("it broke")
        record = perf.read(self.path)[0]
        self.assertTrue(record["failed"])
        self.assertIn("it broke", record["error"])

    def test_records_append_and_survive_a_restart(self):
        for index in range(3):
            with perf.measure(f"feature_{index}", path=self.path):
                pass
        self.assertEqual(len(perf.read(self.path)), 3)

    def test_a_block_without_a_path_measures_but_records_nothing(self):
        with perf.measure("unrecorded") as outcome:
            pass
        self.assertFalse(outcome["failed"])
        self.assertFalse(self.path.exists())

    def test_the_report_aggregates_by_feature(self):
        with perf.measure("chat", path=self.path):
            pass
        with perf.measure("chat", path=self.path):
            deadline = time.perf_counter() + 0.03
            while time.perf_counter() < deadline:
                pass
        with perf.measure("install", path=self.path):
            pass
        body = perf.report(self.path)
        self.assertEqual(body["total_runs"], 3)
        chat = next(row for row in body["features"] if row["feature"] == "chat")
        self.assertEqual(chat["runs"], 2)
        self.assertGreater(chat["worst_seconds"], 0.02)
        self.assertGreater(chat["mean_seconds"], 0.0)
        # The worst feature comes first, which is what makes the report useful.
        self.assertEqual(body["features"][0]["feature"], "chat")

    def test_the_report_says_what_it_does_not_measure(self):
        with perf.measure("chat", path=self.path):
            pass
        body = perf.report(self.path)
        self.assertEqual(body["measured"], ["seconds", "cpu_seconds", "memory_mb"])
        self.assertEqual(body["not_measured"], ["gpu_seconds", "vram_mb"])

    def test_an_empty_report_is_empty_not_an_error(self):
        body = perf.report(Path(self.temp.name) / "nothing.jsonl")
        self.assertEqual(body["features"], [])
        self.assertEqual(body["total_runs"], 0)

    def test_a_broken_line_is_named(self):
        self.path.write_text("{not json}\n", encoding="utf-8")
        with self.assertRaises(perf.FeatureResourceError) as raised:
            perf.read(self.path)
        self.assertIn("line 1", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
