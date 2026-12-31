"""Seeing and handling memories per scope: show, edit, pin, export, delete, and undo all of it.

What the tests hold the module to:

- every scope is shown, including the empty ones, because a screen that hides the inference
  layer is how an inference becomes a fact;
- an edit is the person's correction, kept beside the original - the original is still there;
- a pin puts a memory at the top and is not a promotion;
- a delete takes the memory out of use and out of the view, and can be undone;
- an export does not write a file until the person's agreement is spent on it;
- the model cannot correct or delete the person's memory through this door.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_memory as memory, adult_mode_storage as storage
from core import memory_view, sensitive_action


def item(identifier, layer="canon", text="the harbour closed at midnight", profile="p1"):
    return memory.MemoryItem(id=identifier, layer=layer, text=text, source="the story",
                             profile_id=profile, created_at=1_800_000_000.0)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ViewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        memory.add(item("fact-one"))
        memory.add(item("guess-one", layer="inference", text="he is afraid of water"))

    def test_every_scope_is_shown_even_when_it_is_empty(self):
        counts = memory_view.scopes("p1")
        self.assertEqual(sorted(counts), sorted(memory.LAYERS))
        self.assertEqual(counts["canon"]["live"], 1)
        self.assertEqual(counts["scene"]["live"], 0)

    def test_the_view_says_which_scope_each_memory_is_in(self):
        rows = memory_view.view("p1")
        self.assertEqual({row["scope"] for row in rows}, {"canon", "inference"})

    def test_one_scope_can_be_shown_alone(self):
        rows = memory_view.view("p1", layer="canon")
        self.assertEqual([row["id"] for row in rows], ["fact-one"])

    def test_an_unknown_scope_is_refused(self):
        with self.assertRaises(memory_view.MemoryViewError):
            memory_view.view("p1", layer="rumours")

    def test_another_profile_sees_nothing(self):
        self.assertEqual(memory_view.view("p2"), [])


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class HandlingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        memory.add(item("fact-one"))
        memory.add(item("guess-one", layer="inference", text="he is afraid of water"))

    def test_a_pin_puts_it_first(self):
        memory_view.pin("guess-one", profile_id="p1")
        self.assertEqual(memory_view.view("p1")[0]["id"], "guess-one")

    def test_a_pin_can_be_taken_off(self):
        memory_view.pin("guess-one", profile_id="p1")
        memory_view.pin("guess-one", profile_id="p1", on=False)
        self.assertFalse(memory_view.view("p1")[0]["pinned"])

    def test_a_pin_is_not_a_promotion(self):
        memory_view.pin("guess-one", profile_id="p1")
        rows = {row["id"]: row for row in memory_view.view("p1")}
        self.assertEqual(rows["guess-one"]["scope"], "inference")

    def test_promotion_needs_the_person(self):
        with self.assertRaises(memory_view.MemoryViewError):
            memory_view.promote("guess-one", profile_id="p1", approved_by_user=False)
        promoted = memory_view.promote("guess-one", profile_id="p1", approved_by_user=True)
        self.assertEqual(promoted["scope"], "canon")

    def test_an_edit_is_the_persons(self):
        with self.assertRaises(memory_view.MemoryViewError):
            memory_view.edit("fact-one", text="something else", profile_id="p1", by_person=False)

    def test_an_edit_keeps_the_original(self):
        memory_view.edit("fact-one", text="the harbour closed at dawn", profile_id="p1",
                         by_person=True)
        row = {value["id"]: value for value in memory_view.view("p1")}["fact-one"]
        self.assertEqual(row["text"], "the harbour closed at dawn")
        self.assertEqual(row["original"], "the harbour closed at midnight")
        self.assertTrue(row["edited"])

    def test_an_empty_correction_is_refused(self):
        with self.assertRaises(memory_view.MemoryViewError):
            memory_view.edit("fact-one", text="  ", profile_id="p1", by_person=True)

    def test_a_delete_takes_it_out_of_the_view_and_out_of_use(self):
        memory_view.delete("fact-one", profile_id="p1")
        self.assertNotIn("fact-one", [row["id"] for row in memory_view.view("p1")])
        self.assertEqual(memory_view.scopes("p1")["canon"]["live"], 0)
        self.assertEqual(memory_view.scopes("p1")["canon"]["retired"], 1)

    def test_a_delete_is_kept_and_can_be_undone(self):
        memory_view.delete("fact-one", profile_id="p1")
        seen = {row["id"]: row for row in memory_view.view("p1", include_deleted=True)}
        self.assertTrue(seen["fact-one"]["deleted"])
        memory_view.restore("fact-one", profile_id="p1")
        self.assertIn("fact-one", [row["id"] for row in memory_view.view("p1")])

    def test_a_memory_of_another_profile_is_refused(self):
        with self.assertRaises(memory_view.MemoryViewError):
            memory_view.delete("fact-one", profile_id="p2")


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)
        memory.add(item("fact-one"))
        memory.add(item("guess-one", layer="inference", text="he is afraid of water"))

    def test_an_export_says_what_it_carries_and_where_it_goes(self):
        exported = memory_view.export("p1")
        self.assertEqual(exported.count(), 2)
        self.assertIn("memories", exported.action.describe())
        self.assertEqual(exported.action.kind, sensitive_action.EXPORT)

    def test_an_export_of_one_scope_carries_only_that_scope(self):
        exported = memory_view.export("p1", layer="canon")
        self.assertEqual([row["id"] for row in exported.payload["memories"]], ["fact-one"])

    def test_nothing_is_written_before_the_agreement_is_spent(self):
        exported = memory_view.export("p1")
        target = self.root / "out" / "memories.json"
        self.assertFalse(target.exists())
        gate = sensitive_action.Gate()
        confirmation = gate.confirm(exported.action, phrase=sensitive_action.PHRASE,
                                    by_person=True)
        memory_view.save(exported, path=target, gate=gate, confirmation=confirmation)
        self.assertTrue(target.is_file())
        written = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(len(written["memories"]), 2)

    def test_the_same_agreement_does_not_export_twice(self):
        exported = memory_view.export("p1")
        gate = sensitive_action.Gate()
        confirmation = gate.confirm(exported.action, phrase=sensitive_action.PHRASE,
                                    by_person=True)
        target = self.root / "out" / "memories.json"
        memory_view.save(exported, path=target, gate=gate, confirmation=confirmation)
        with self.assertRaises(sensitive_action.SensitiveError):
            memory_view.save(exported, path=target, gate=gate, confirmation=confirmation)


if __name__ == "__main__":
    unittest.main()
