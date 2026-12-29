"""Performance: Lite Mode decides from numbers, and says why for every feature.

The matrix asks for a Lite Mode. The failure mode of one is a feature that vanishes
with no explanation, so this test holds the reasons as tightly as the decision.

- a machine is lite, standard or full from its memory, cores and GPU, by the stated
  thresholds and nothing else;
- a description that is missing a field or cannot be true is refused, not guessed;
- on a Lite machine the heavy features are off, each with a reason a person can read,
  and the light ones stay on with what they cost;
- a feature nobody listed is decided by the same rules, not by its name;
- the answer is a report: deciding changes nothing about the caller's data.
"""
import unittest

from core import lite_mode


class LiteModeTests(unittest.TestCase):
    def spec(self, **overrides):
        values = {"memory_gb": 4.0, "cores": 4, "has_gpu": False}
        values.update(overrides)
        return values

    def test_the_three_classes_follow_the_numbers(self):
        self.assertEqual(lite_mode.classify(self.spec()), lite_mode.LITE)
        self.assertEqual(lite_mode.classify(self.spec(memory_gb=12.0, cores=6)), lite_mode.STANDARD)
        self.assertEqual(lite_mode.classify(self.spec(memory_gb=32.0, cores=12, has_gpu=True)),
                         lite_mode.FULL)
        # Plenty of memory but no GPU is not full: the heavier features need it.
        self.assertEqual(lite_mode.classify(self.spec(memory_gb=32.0, cores=12)), lite_mode.STANDARD)

    def test_the_thresholds_are_the_ones_the_report_names(self):
        body = lite_mode.decide(self.spec())
        self.assertEqual(body["thresholds"]["lite_below_gb"], lite_mode.LITE_MEMORY_GB)
        self.assertEqual(body["thresholds"]["full_at_gb"], lite_mode.FULL_MEMORY_GB)
        self.assertEqual(body["thresholds"]["full_cores"], lite_mode.FULL_CORES)

    def test_a_description_that_cannot_be_true_is_refused(self):
        for bad in ({"memory_gb": 0}, {"memory_gb": -1}, {"cores": 0}, {"cores": 2.5},
                    {"has_gpu": "yes"}, {"memory_gb": None}):
            with self.subTest(bad=bad):
                with self.assertRaises(lite_mode.LiteModeError):
                    lite_mode.classify(self.spec(**bad))

    def test_a_missing_field_is_named(self):
        with self.assertRaises(lite_mode.LiteModeError) as raised:
            lite_mode.classify({"memory_gb": 4.0, "cores": 4})
        self.assertIn("has_gpu", str(raised.exception))

    def test_on_a_lite_machine_every_disabled_feature_carries_its_reason(self):
        body = lite_mode.decide(self.spec())
        self.assertEqual(body["class"], lite_mode.LITE)
        self.assertTrue(body["off"])
        for feature, reason in body["off"].items():
            with self.subTest(feature=feature):
                self.assertTrue(reason.strip())
        for feature, note in body["on"].items():
            with self.subTest(feature=feature):
                self.assertIn("kept on", note)
        self.assertIn("feature(s) off", body["summary"])

    def test_a_full_machine_switches_nothing_off(self):
        body = lite_mode.decide(self.spec(memory_gb=32.0, cores=12, has_gpu=True))
        self.assertEqual(body["off"], {})
        self.assertTrue(all(note == "on" for note in body["on"].values()))

    def test_a_feature_the_module_never_heard_of_is_decided_by_the_rules(self):
        body = lite_mode.decide(self.spec(), features=["something_new", "chat_with_local_model"])
        self.assertIn("something_new", body["on"])
        self.assertIn("chat_with_local_model", body["off"])

    def test_the_summary_says_the_machine_and_the_count(self):
        body = lite_mode.decide(self.spec(memory_gb=4.0, cores=2))
        self.assertIn("lite on 4 GB and 2 cores", body["summary"])
        self.assertIn("no usable GPU", body["summary"])


if __name__ == "__main__":
    unittest.main()
