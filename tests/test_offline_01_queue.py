"""Offline Mode: work waits for the network instead of being lost with it.

The matrix asks for tasks that wait for the connection and are sent later, and for the
queue to survive being offline. This test holds those rules, including the ones that
matter when something goes wrong: a failed send keeps the task, a task that keeps
failing is parked rather than retried for ever, and nothing is ever dropped.

- adding the same key twice queues it once;
- a queue survives a restart because it is one file, written atomically;
- sync sends in the order things were queued and only once each;
- with the network reported as absent nothing is attempted and nothing changes;
- a failure counts the attempt and records the error; after the limit the task is
  parked, kept and reported, not retried;
- a sent task moves to the history with its time.
"""
import tempfile
import unittest
from pathlib import Path

from core import offline_queue


class OfflineQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "offline-queue.json"
        self.queue = offline_queue.OfflineQueue(self.path, max_attempts=2)

    def add(self, kind="message", key=None, **payload):
        return self.queue.add({"kind": kind, "payload": payload or {"text": "hello"}}, key=key)

    def test_a_task_waits_and_is_listed(self):
        entry = self.add()
        self.assertTrue(entry["id"])
        self.assertEqual(entry["attempts"], 0)
        self.assertEqual([item["id"] for item in self.queue.waiting()], [entry["id"]])
        self.assertEqual(self.queue.size(), 1)

    def test_the_same_key_is_queued_once(self):
        first = self.add(key="msg-1")
        second = self.add(key="msg-1")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(self.queue.size(), 1)

    def test_the_queue_survives_a_restart(self):
        self.add(key="msg-1", text="first")
        reopened = offline_queue.OfflineQueue(self.path)
        self.assertEqual(reopened.size(), 1)
        self.assertEqual(reopened.waiting()[0]["payload"]["text"], "first")

    def test_an_empty_task_is_refused(self):
        with self.assertRaises(offline_queue.OfflineQueueError):
            self.queue.add({})

    def test_a_sync_sends_in_order_and_only_once(self):
        self.add(key="a", text="first")
        self.add(key="b", text="second")
        seen = []
        result = self.queue.sync(lambda entry: seen.append(entry["payload"]["text"]))
        self.assertEqual(seen, ["first", "second"])
        self.assertEqual(result["sent"], 2)
        self.assertEqual(result["remaining"], 0)
        self.assertEqual(self.queue.size(), 0)
        self.assertEqual([item["payload"]["text"] for item in self.queue.history()],
                         ["first", "second"])
        self.assertTrue(self.queue.history()[0]["sent_at"])
        # A second sync has nothing to send.
        self.assertEqual(self.queue.sync(lambda entry: seen.append("again"))["sent"], 0)
        self.assertEqual(seen, ["first", "second"])

    def test_offline_attempts_nothing_and_changes_nothing(self):
        self.add(key="a")
        calls = []
        result = self.queue.sync(calls.append, is_online=lambda: False)
        self.assertTrue(result["skipped"])
        self.assertEqual(calls, [])
        self.assertEqual(self.queue.size(), 1)
        self.assertEqual(self.queue.waiting()[0]["attempts"], 0)

    def test_a_failed_send_keeps_the_task_and_counts_the_attempt(self):
        self.add(key="a")
        def send(entry):
            raise ConnectionError("no route to host")
        result = self.queue.sync(send)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["parked"], 0)
        self.assertEqual(self.queue.size(), 1)
        entry = self.queue.waiting()[0]
        self.assertEqual(entry["attempts"], 1)
        self.assertIn("no route to host", entry["last_error"])

    def test_a_task_that_keeps_failing_is_parked_not_dropped(self):
        self.add(key="a")
        def send(entry):
            raise TimeoutError("slow")
        self.queue.sync(send)
        result = self.queue.sync(send)
        self.assertEqual(result["parked"], 1)
        self.assertEqual(self.queue.size(), 0)
        parked = self.queue.parked()
        self.assertEqual(len(parked), 1)
        self.assertEqual(parked[0]["attempts"], 2)
        self.assertTrue(parked[0]["parked_at"])
        # Parked work is not retried by a later sync, and it is still on record.
        self.assertEqual(self.queue.sync(send)["sent"], 0)
        self.assertEqual(len(self.queue.parked()), 1)

    def test_a_parked_key_is_not_queued_again_by_accident(self):
        self.add(key="a")
        def send(entry):
            raise TimeoutError("slow")
        self.queue.sync(send)
        self.queue.sync(send)
        self.add(key="a")
        self.assertEqual(self.queue.size(), 0)
        self.assertEqual(len(self.queue.parked()), 1)

    def test_one_bad_task_does_not_stop_the_ones_after_it(self):
        self.add(key="bad", text="bad")
        self.add(key="good", text="good")
        seen = []
        def send(entry):
            if entry["payload"]["text"] == "bad":
                raise RuntimeError("refused")
            seen.append(entry["payload"]["text"])
        result = self.queue.sync(send)
        self.assertEqual(seen, ["good"])
        self.assertEqual(result["sent"], 1)
        self.assertEqual(result["failed"], 1)
        self.assertEqual([item["key"] for item in self.queue.waiting()], ["bad"])

    def test_the_file_is_left_whole(self):
        self.add(key="a")
        self.queue.sync(lambda entry: None)
        self.assertTrue(self.path.is_file())
        self.assertFalse(self.path.with_suffix(self.path.suffix + ".tmp").exists())


if __name__ == "__main__":
    unittest.main()
