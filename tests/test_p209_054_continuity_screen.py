"""The continuity screen shows the merge, names both sides of a conflict, and keeps both."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core import continuity

try:
    from PyQt6.QtWidgets import QApplication
except ModuleNotFoundError as exc:
    raise unittest.SkipTest("PyQt6 is not installed here") from exc

from gui.continuity_screen import ContinuityScreen, default_states, page

app = QApplication.instance() or QApplication(["batman-tests"])

HERE = continuity.Device("here", "This laptop")
THERE = continuity.Device("there", "The desktop")


def states(here_revision=2, there_revision=3, agreed=1):
    local = continuity.State(HERE)
    remote = continuity.State(THERE)
    local.put(continuity.Record("session-1", here_revision, "wrote it here", 100))
    remote.put(continuity.Record("session-1", there_revision, "wrote it there", 200))
    local.agreed["session-1"] = agreed
    remote.agreed["session-1"] = agreed
    return local, remote


class TheMergeIsShownAsItIs(unittest.TestCase):
    def test_two_changed_sides_are_a_conflict_with_both_payloads_named(self):
        answer = page(*states())
        self.assertFalse(answer["clean"])
        self.assertEqual(len(answer["conflicts"]), 1)
        line = answer["conflicts"][0]["line"]
        self.assertIn("wrote it here", line)
        self.assertIn("wrote it there", line)
        self.assertIn("This laptop", line)
        self.assertIn("The desktop", line)

    def test_one_changed_side_is_merged_and_says_which_one(self):
        local, remote = states(here_revision=2, there_revision=1, agreed=1)
        answer = page(local, remote)
        self.assertTrue(answer["clean"])
        self.assertEqual(answer["rows"][0]["from"], "here")
        self.assertIn("from one side", answer["rows"][0]["line"])

    def test_where_the_person_was_is_named_with_its_device(self):
        answer = page(*states())
        self.assertIsNotNone(answer["where"])
        self.assertIn(answer["where"]["device"], ("This laptop", "The desktop"))

    def test_an_empty_pair_says_there_is_nothing_to_settle(self):
        answer = page(continuity.State(HERE), continuity.State(THERE))
        self.assertTrue(answer["clean"])
        self.assertIn("Nothing to settle", answer["line"])


class TheScreenSettlesOnlyByThePerson(unittest.TestCase):
    def setUp(self):
        self.screen = ContinuityScreen(*states())
        self.addCleanup(self.screen.close)

    def test_each_conflict_is_drawn_with_a_button_for_each_side(self):
        self.assertEqual(len(self.screen.conflict_widgets), 1)
        pair = self.screen.conflict_widgets[0]["buttons"]
        self.assertIn("THIS LAPTOP", pair["local"].text())
        self.assertIn("THE DESKTOP", pair["remote"].text())

    def test_settling_keeps_the_chosen_side_and_the_other_one_beside_it(self):
        conflict = self.screen.conflict_widgets[0]["conflict"]
        answer = self.screen.settle(conflict, "remote")
        self.assertTrue(answer["settled"])
        self.assertEqual(answer["record"].payload, "wrote it there")
        self.assertEqual(answer["also_kept"], "wrote it here", "the other version is kept")
        self.assertIn("kept beside it", self.screen.status.text())

    def test_a_choice_that_is_not_a_side_is_refused_with_its_reason(self):
        conflict = self.screen.conflict_widgets[0]["conflict"]
        answer = self.screen.settle(conflict, "both")
        self.assertFalse(answer["settled"])
        self.assertIn("one of the two", answer["reason"])


class TheTwoSidesAreReadFromOneFolder(unittest.TestCase):
    def setUp(self):
        self.place = Path(tempfile.mkdtemp())

    def write(self, name, body):
        (self.place / name).write_text(json.dumps(body), encoding="utf-8")

    def test_a_missing_folder_is_two_empty_sides_not_a_crash(self):
        local, remote = default_states(self.place / "nothing")
        self.assertEqual(local.records, {})
        self.assertEqual(remote.records, {})

    def test_the_records_and_the_agreed_point_are_read_back(self):
        self.write("local.json", {"device_id": "here", "device_name": "This laptop",
                                  "records": [{"id": "s1", "revision": 2, "payload": "p",
                                               "updated_at": 5}],
                                  "agreed": {"s1": 1}})
        local, remote = default_states(self.place)
        self.assertEqual(local.device.name, "This laptop")
        self.assertEqual(local.records["s1"].revision, 2)
        self.assertEqual(local.agreed["s1"], 1)
        self.assertEqual(remote.records, {})

    def test_a_broken_file_is_an_empty_side(self):
        (self.place / "local.json").write_text("{ not json", encoding="utf-8")
        local, _ = default_states(self.place)
        self.assertEqual(local.records, {})


if __name__ == "__main__":
    unittest.main()
