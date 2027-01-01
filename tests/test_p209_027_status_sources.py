"""The status board asks the modules that own each fact, and never fills a gap with a zero.

The screen said "3 of 6 sections reported; unknown: devices, offline, queue" - and two of those
were the app's own fault: the offline check existed in core.connectivity and the queue existed in
core.offline_queue, and neither was handed to the board. This suite holds both now that they are,
and holds the rule that made the board worth building: a section with no source stays unknown,
with the reason, instead of showing an empty list or a zero that reads like a real value.

Nothing here opens a socket: the connectivity check is injected, and the queue is a temp file.
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core import connectivity, offline_queue, status_board, status_sources


class TheOfflineSection(unittest.TestCase):
    def test_an_online_answer_is_passed_on_as_it_was_measured(self):
        data = status_sources._offline(lambda: {"state": connectivity.ONLINE, "online": True,
                                                "detail": "", "tried": "1.1.1.1:443"})
        self.assertEqual(data["state"], "online")
        self.assertEqual(data["tried"], "1.1.1.1:443")

    def test_offline_is_a_measurement_and_says_what_it_tried(self):
        data = status_sources._offline(lambda: {"state": connectivity.OFFLINE, "online": False,
                                                "detail": "OSError: no route", "tried": "1.1.1.1:443"})
        self.assertEqual(data["state"], "offline")
        self.assertIn("no route", data["detail"])

    def test_a_check_that_could_not_run_is_not_reported_as_offline(self):
        data = status_sources._offline(lambda: {"state": connectivity.UNKNOWN, "online": False,
                                                "detail": "socket is gone", "tried": "1.1.1.1:443"})
        self.assertEqual(data["state"], "unknown")

    def test_an_answer_that_is_not_one_of_the_three_is_refused(self):
        with self.assertRaises(RuntimeError):
            status_sources._offline(lambda: {"state": "probably fine"})


class TheQueueSection(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = Path(self.folder.name) / "offline_queue.json"

    def tearDown(self):
        self.folder.cleanup()

    def test_a_queue_that_was_never_written_says_so_instead_of_just_zero(self):
        data = status_sources._queue(self.path)
        self.assertEqual((data["waiting"], data["parked"]), (0, 0))
        self.assertIn("nothing has queued", data["note"])

    def test_a_waiting_task_is_counted(self):
        queue = offline_queue.OfflineQueue(self.path)
        queue.add({"kind": "reminder", "payload": {"text": "call back"}})
        data = status_sources._queue(self.path)
        self.assertEqual(data["waiting"], 1)
        self.assertNotIn("note", data)

    def test_a_parked_task_is_counted_separately(self):
        queue = offline_queue.OfflineQueue(self.path, max_attempts=1)
        queue.add({"kind": "reminder"})
        queue.sync(lambda entry: (_ for _ in ()).throw(RuntimeError("no network")))
        data = status_sources._queue(self.path)
        self.assertEqual(data["parked"], 1)


class TheWholeBoard(unittest.TestCase):
    def test_the_board_now_reports_the_offline_section_and_the_queue(self):
        with tempfile.TemporaryDirectory() as folder:
            sources = status_sources.collect()
            sources["offline"] = lambda: status_sources._offline(
                lambda: {"state": connectivity.ONLINE, "online": True, "detail": "",
                         "tried": "1.1.1.1:443"})
            sources["queue"] = lambda: status_sources._queue(Path(folder) / "q.json")
            body = status_board.board(sources)

        self.assertEqual(body["sections"]["offline"]["status"], status_board.OK)
        self.assertEqual(body["sections"]["queue"]["status"], status_board.OK)
        self.assertIn("offline", body["reported"])
        self.assertIn("queue", body["reported"])

    def test_every_section_has_a_source_now(self):
        # devices was the last one without a source; core.device_registry answers it, so the board
        # built from the real sources reports all six instead of naming a gap.
        self.assertEqual(sorted(status_sources.collect()), sorted(status_board.SECTIONS))

    def test_a_section_with_no_source_still_says_so_instead_of_showing_zero(self):
        sources = status_sources.collect()
        sources.pop("devices", None)
        body = status_board.board(sources)
        section = body["sections"]["devices"]
        self.assertEqual(section["status"], status_board.UNKNOWN)
        self.assertEqual(section["reason"], "no source for this section")
        self.assertIn("devices", body["unknown"])

    def test_a_source_that_fails_is_unknown_with_its_reason_not_a_blank(self):
        sources = {"assistants": lambda: (_ for _ in ()).throw(RuntimeError("profiles unreadable"))}
        body = status_board.board(sources)
        section = body["sections"]["assistants"]
        self.assertEqual(section["status"], status_board.UNKNOWN)
        self.assertIn("profiles unreadable", section["reason"])
        self.assertIn("assistants", status_board.summary(body))


if __name__ == "__main__":
    unittest.main()
