"""P208.119: the acceptance gate fails when a suite fails, and never passes empty."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "alpha"))

import gate_adult_mode as gate_module  # noqa: E402


class GateTests(unittest.TestCase):
    def test_a_run_where_everything_passes_passes(self):
        verdict = gate_module.gate(["a", "b"], runner=lambda name: (True, "OK"))
        self.assertTrue(verdict["ok"])
        self.assertEqual(verdict["ran"], 2)
        self.assertEqual(verdict["failed"], [])

    def test_one_failing_suite_fails_the_gate(self):
        def runner(name):
            return (name != "b", "FAILED")

        verdict = gate_module.gate(["a", "b"], runner=runner)
        self.assertFalse(verdict["ok"])
        self.assertEqual(verdict["failed"], ["b"])

    def test_a_suite_that_cannot_start_is_a_failure(self):
        def runner(name):
            raise OSError("the interpreter is missing")

        verdict = gate_module.gate(["a"], runner=runner)
        self.assertFalse(verdict["ok"])
        self.assertIn("OSError", verdict["results"][0]["output"])

    def test_an_empty_run_never_passes(self):
        with self.assertRaises(gate_module.GateError):
            gate_module.gate([])

    def test_the_output_of_each_suite_is_kept(self):
        verdict = gate_module.gate(["a"], runner=lambda name: (True, "Ran 3 tests"))
        self.assertIn("Ran 3 tests", verdict["results"][0]["output"])

    def test_the_verdict_reads_as_a_sentence(self):
        passed = gate_module.report({"ok": True, "ran": 3, "failed": [], "results": []})
        failed = gate_module.report({"ok": False, "ran": 3, "failed": ["b"], "results": []})
        self.assertIn("passed", passed)
        self.assertIn("failed", failed)
        self.assertIn("b", failed)

    def test_the_mode_suites_are_discovered_by_name(self):
        suites = gate_module.mode_suites()
        self.assertTrue(suites)
        self.assertTrue(all(name.startswith("test_p208_") for name in suites))
        self.assertIn("test_p208_100_adult_mode_gate", suites)

    def test_a_pattern_expands_to_the_suites_it_matches(self):
        names = gate_module.expand(["test_p208_11*_adult_mode_*.py"])
        self.assertIn("test_p208_114_adult_mode_characters", names)
        self.assertNotIn("test_p208_100_adult_mode_gate", names)

    def test_the_gate_writes_its_report_and_returns_the_right_code(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        out = Path(temp.name) / "verdict.json"
        with patch.dict("os.environ", {"GATE_REPORT": str(out)}), \
             patch.object(gate_module, "gate", return_value={"ok": False, "ran": 1,
                                                            "failed": ["x"], "results": []}):
            code = gate_module.main(["x"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["failed"], ["x"])

    def test_a_refused_gate_returns_its_own_code(self):
        with patch.object(gate_module, "gate", side_effect=gate_module.GateError("nothing")):
            self.assertEqual(gate_module.main(["x"]), 2)


if __name__ == "__main__":
    unittest.main()
