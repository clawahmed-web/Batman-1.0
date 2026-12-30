"""The digital twin: how the app should be, compared with how it is.

The matrix asks for a digital twin. What it is worth is the difference it can name:

- a component that is declared and missing is the most serious thing it can find;
- a version that moved and a state that is wrong are reported with what was expected;
- something found and never declared is reported too;
- the report never changes anything - it describes;
- a snapshot that is not a mapping is refused, not read as "everything missing".
"""
import unittest

from core import digital_twin as twin


def component(name, kind="module", version="1.0.0", state=twin.RUNNING):
    return twin.Component(id=name, kind=kind, version=version, state=state)


class DeclaringTests(unittest.TestCase):
    def test_a_component_has_to_say_what_it_is(self):
        with self.assertRaises(twin.TwinError):
            twin.Component(id="voice", kind="  ")

    def test_a_state_that_is_not_a_state_is_refused(self):
        with self.assertRaises(twin.TwinError):
            twin.Component(id="voice", kind="module", state="sleeping")

    def test_two_components_with_the_same_id_are_refused(self):
        picture = twin.Twin()
        picture.declare(component("voice"))
        with self.assertRaises(twin.TwinError):
            picture.declare(component("voice"))

    def test_the_summary_says_what_the_picture_holds(self):
        picture = twin.Twin()
        picture.declare(component("voice"))
        picture.declare(component("avatar", kind="plugin"))
        self.assertEqual(picture.summary()["components"], 2)
        self.assertEqual(picture.summary()["kinds"], ["module", "plugin"])


class ComparingTests(unittest.TestCase):
    def setUp(self):
        self.picture = twin.Twin()
        self.picture.declare(component("voice"))
        self.picture.declare(component("avatar", kind="plugin", version="2.0.0"))

    def test_everything_in_place_is_said_plainly(self):
        report = self.picture.compare({"voice": {"version": "1.0.0", "state": "running"},
                                       "avatar": {"version": "2.0.0", "state": "running"}})
        self.assertTrue(report["in_step"])
        self.assertEqual(twin.describe(report), "2 component(s), everything where it should be")

    def test_a_component_that_is_missing_is_the_most_serious(self):
        report = self.picture.compare({"voice": {"version": "1.0.0", "state": "running"}})
        self.assertFalse(report["in_step"])
        self.assertEqual(report["drift"][0]["component"], "avatar")
        self.assertEqual(report["drift"][0]["kind"], "missing")
        self.assertEqual(report["drift"][0]["severity"], twin.HIGH)

    def test_a_version_that_moved_is_reported_with_what_was_expected(self):
        report = self.picture.compare({"voice": {"version": "1.2.0", "state": "running"},
                                       "avatar": {"version": "2.0.0", "state": "running"}})
        found = report["drift"][0]
        self.assertEqual(found["kind"], "version")
        self.assertEqual(found["expected"], "1.0.0")
        self.assertEqual(found["found"], "1.2.0")

    def test_a_component_that_should_run_and_does_not_is_serious(self):
        report = self.picture.compare({"voice": {"version": "1.0.0", "state": "stopped"},
                                       "avatar": {"version": "2.0.0", "state": "running"}})
        self.assertEqual(report["drift"][0]["severity"], twin.HIGH)
        self.assertEqual(report["drift"][0]["kind"], "state")

    def test_something_found_and_never_declared_is_reported(self):
        report = self.picture.compare({"voice": {"version": "1.0.0", "state": "running"},
                                       "avatar": {"version": "2.0.0", "state": "running"},
                                       "surprise": {"version": "0.1", "state": "running"}})
        kinds = [(item["component"], item["kind"]) for item in report["drift"]]
        self.assertIn(("surprise", "unexpected"), kinds)

    def test_the_report_is_sorted_worst_first(self):
        report = self.picture.compare({"voice": {"version": "9.9", "state": "running"}})
        severities = [item["severity"] for item in report["drift"]]
        self.assertEqual(severities[0], twin.HIGH)
        self.assertEqual(severities, sorted(severities, key=lambda item: {twin.HIGH: 0,
                                                                         twin.MEDIUM: 1,
                                                                         twin.LOW: 2}[item]))

    def test_a_snapshot_that_is_not_a_mapping_is_refused_not_read_as_all_missing(self):
        with self.assertRaises(twin.TwinError):
            self.picture.compare(["voice", "avatar"])

    def test_a_snapshot_entry_that_is_not_a_mapping_is_refused(self):
        with self.assertRaises(twin.TwinError):
            self.picture.compare({"voice": "running"})

    def test_describing_the_worst_difference_says_which_one_it_is(self):
        report = self.picture.compare({})
        said = twin.describe(report)
        self.assertIn("difference", said)
        self.assertIn("missing", said)


if __name__ == "__main__":
    unittest.main()
