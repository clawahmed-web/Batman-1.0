"""Worlds and sessions: each handled on its own, and none of them changing another.

The isolation is checked with a fingerprint: take it before, do something in another world, take
it again. If it moved, something leaked across. The rest is what "on its own" means: a session
belongs to one world and cannot be written into another through its id, a world with sessions is
not removed by accident, and a removal keeps what it removed in old/.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import sensitive_action
from core import world_sessions as worlds


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "worlds"
        self.store = worlds.Worlds(self.root)
        self.store.create("harbour", "The Harbour")
        self.store.create("mountain", "The Mountain")

    def session(self, name="the night"):
        return {"name": name, "turns": [{"speaker": "mira", "text": "hello"}]}


class MakingTests(Base):
    def test_a_world_gets_a_folder_and_a_name(self):
        self.assertEqual([row["id"] for row in self.store.list()], ["harbour", "mountain"])
        self.assertEqual(self.store.list()[0]["name"], "The Harbour")

    def test_two_worlds_with_the_same_id_are_refused(self):
        with self.assertRaises(worlds.WorldError):
            self.store.create("harbour", "Another")

    def test_a_world_id_that_is_not_an_id_is_refused(self):
        with self.assertRaises(worlds.WorldError):
            self.store.create("../escape", "Bad")

    def test_a_world_without_a_name_is_refused(self):
        with self.assertRaises(worlds.WorldError):
            self.store.create("empty", "  ")


class SessionTests(Base):
    def test_a_session_belongs_to_one_world(self):
        self.store.put_session("harbour", "night", self.session())
        self.assertEqual(self.store.sessions("harbour"), ["night"])
        self.assertEqual(self.store.sessions("mountain"), [])

    def test_a_session_cannot_be_read_out_of_another_world(self):
        self.store.put_session("harbour", "night", self.session())
        with self.assertRaises(worlds.WorldError):
            self.store.read_session("mountain", "night")

    def test_the_same_session_id_can_exist_in_two_worlds_without_mixing(self):
        self.store.put_session("harbour", "night", self.session("in the harbour"))
        self.store.put_session("mountain", "night", self.session("on the mountain"))
        self.assertEqual(self.store.read_session("harbour", "night")["name"], "in the harbour")
        self.assertEqual(self.store.read_session("mountain", "night")["name"], "on the mountain")

    def test_a_session_id_that_is_a_path_is_refused(self):
        with self.assertRaises(worlds.WorldError):
            self.store.put_session("harbour", "../mountain/x", self.session())

    def test_writing_into_a_world_that_does_not_exist_is_refused(self):
        with self.assertRaises(worlds.WorldError):
            self.store.put_session("nowhere", "night", self.session())


class ApartTests(Base):
    def test_working_in_one_world_leaves_the_other_exactly_as_it_was(self):
        self.store.put_session("mountain", "peak", self.session("on the mountain"))
        before = self.store.digest("mountain")
        self.store.put_session("harbour", "night", self.session())
        self.store.delete_session("harbour", "night")
        self.assertEqual(self.store.digest("mountain"), before)

    def test_a_change_inside_a_world_does_change_its_own_fingerprint(self):
        self.store.put_session("harbour", "night", self.session())
        before = self.store.digest("harbour")
        self.store.put_session("harbour", "dawn", self.session("at dawn"))
        self.assertNotEqual(self.store.digest("harbour"), before)


class KeepingTests(Base):
    def test_a_session_is_moved_into_old_not_deleted(self):
        self.store.put_session("harbour", "night", self.session())
        kept = self.store.delete_session("harbour", "night")
        self.assertTrue(kept.is_file())
        self.assertEqual(self.store.sessions("harbour"), [])
        self.assertIn("old", str(kept))
        self.assertEqual(json.loads(kept.read_text(encoding="utf-8"))["name"], "the night")

    def test_a_world_with_sessions_is_not_removed_by_accident(self):
        self.store.put_session("harbour", "night", self.session())
        with self.assertRaises(worlds.WorldError):
            self.store.delete_world("harbour")
        self.assertIn("harbour", [row["id"] for row in self.store.list()])

    def test_a_world_goes_with_its_sessions_when_it_is_said_out_loud(self):
        self.store.put_session("harbour", "night", self.session())
        kept = self.store.delete_world("harbour", with_sessions=True)
        self.assertTrue((kept / "sessions" / "night.json").is_file())
        self.assertNotIn("harbour", [row["id"] for row in self.store.list()])

    def test_removing_one_world_leaves_the_other(self):
        self.store.put_session("mountain", "peak", self.session())
        before = self.store.digest("mountain")
        self.store.delete_world("harbour")
        self.assertEqual(self.store.digest("mountain"), before)


class ExportTests(Base):
    def test_an_export_carries_one_world_and_its_sessions(self):
        self.store.put_session("harbour", "night", self.session())
        exported = self.store.export_world("harbour")
        self.assertEqual(exported.payload["world"]["id"], "harbour")
        self.assertEqual(exported.sessions(), 1)
        self.assertNotIn("mountain", json.dumps(exported.payload))

    def test_an_export_is_a_sensitive_action(self):
        exported = self.store.export_world("harbour")
        self.assertEqual(exported.action.kind, sensitive_action.EXPORT)
        self.assertIn("The Harbour", exported.action.describe())

    def test_nothing_is_written_before_the_agreement_is_spent(self):
        exported = self.store.export_world("harbour")
        target = Path(self.temp.name) / "out" / "harbour.json"
        gate = sensitive_action.Gate()
        confirmation = gate.confirm(exported.action, phrase=sensitive_action.PHRASE,
                                    by_person=True)
        self.store.save(exported, path=target, gate=gate, confirmation=confirmation)
        self.assertTrue(target.is_file())

    def test_exporting_a_world_that_is_not_there_is_refused(self):
        with self.assertRaises(worlds.WorldError):
            self.store.export_world("nowhere")


if __name__ == "__main__":
    unittest.main()
