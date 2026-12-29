"""Offline Mode: the app says what works without internet instead of failing quietly.

The matrix asks for that clarity, and clarity that is wrong is worse than none: a
feature marked local that needs the network turns into a mystery bug on a train.

- every feature names what it needs, and only the three known answers are allowed;
- a report for an online machine has nothing blocked;
- a report for an offline machine keeps the local features working, degrades the mixed
  ones and blocks the internet ones, with no overlap between the three lists;
- asking about a feature nobody named is an error that says the name, not a guess;
- the one-line summary agrees with the report it comes from.
"""
import unittest

from core import offline_capabilities as caps


class CapabilityReportTests(unittest.TestCase):
    def test_every_feature_names_a_known_need(self):
        for feature, value in caps.FEATURES.items():
            with self.subTest(feature=feature):
                self.assertIn(value, caps.NEEDS)
                self.assertTrue(feature and feature == feature.strip())

    def test_online_blocks_nothing_and_offline_blocks_only_internet_features(self):
        online = caps.report(True)
        self.assertEqual(online["blocked"], [])
        self.assertEqual(online["degraded"], [])
        offline = caps.report(False)
        self.assertEqual(sorted(offline["blocked"]),
                         sorted(name for name, need in caps.FEATURES.items() if need == caps.INTERNET))
        self.assertEqual(sorted(offline["degraded"]),
                         sorted(name for name, need in caps.FEATURES.items() if need == caps.MIXED))

    def test_local_features_work_either_way(self):
        local = {name for name, need in caps.FEATURES.items() if need == caps.LOCAL}
        for online in (True, False):
            with self.subTest(online=online):
                self.assertTrue(local <= set(caps.report(online)["works"]))

    def test_the_three_lists_never_overlap_and_cover_everything(self):
        for online in (True, False):
            body = caps.report(online)
            works, degraded, blocked = set(body["works"]), set(body["degraded"]), set(body["blocked"])
            self.assertEqual(works & degraded, set())
            self.assertEqual(works & blocked, set())
            self.assertEqual(degraded & blocked, set())
            self.assertEqual(len(works | degraded | blocked), body["total"])
            self.assertEqual(body["total"], len(caps.FEATURES))

    def test_an_unknown_feature_is_an_error_that_names_it(self):
        with self.assertRaises(caps.OfflineReportError) as raised:
            caps.needs("teleport")
        self.assertIn("teleport", str(raised.exception))

    def test_the_summary_agrees_with_the_report(self):
        offline = caps.report(False)
        line = caps.summary(False)
        self.assertIn(f"{len(offline['works'])} of {offline['total']}", line)
        self.assertIn(str(len(offline["blocked"])), line)
        self.assertIn("work now", caps.summary(True))

    def test_a_feature_listed_with_a_wrong_need_is_refused(self):
        caps.FEATURES["broken_feature"] = "sometimes"
        self.addCleanup(caps.FEATURES.pop, "broken_feature")
        with self.assertRaises(caps.OfflineReportError):
            caps.needs("broken_feature")


if __name__ == "__main__":
    unittest.main()
