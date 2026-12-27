"""P208.117: six memory layers, and an inference never becomes canon by itself."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_memory as memory, adult_mode_storage as storage

BASE = dict(id="mara-is-patient", layer="character", text="Mara waits before she speaks",
            source="owner", profile_id="explicit-jarvis", created_at=100.0)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def _item(self, **overrides):
        values = dict(BASE)
        values.update(overrides)
        return memory.MemoryItem(**values)

    def test_all_six_layers_are_known(self):
        self.assertEqual(len(memory.LAYERS), 6)
        for layer in memory.LAYERS:
            self.assertEqual(self._item(layer=layer).layer, layer)

    def test_an_unknown_layer_is_refused(self):
        with self.assertRaises(memory.MemoryError):
            self._item(layer="rumour")

    def test_confidence_is_between_zero_and_one(self):
        with self.assertRaises(memory.MemoryError):
            self._item(confidence=1.5)

    def test_a_memory_needs_its_source(self):
        with self.assertRaises(memory.MemoryError):
            self._item(source="  ")

    def test_items_are_listed_per_layer(self):
        memory.add(self._item())
        memory.add(self._item(id="world-law", layer="world", text="no night sailing"))
        self.assertEqual(len(memory.items(profile_id="explicit-jarvis", layer="world")), 1)

    def test_another_profile_never_sees_the_memory(self):
        memory.add(self._item())
        self.assertEqual(memory.items(profile_id="explicit-bruce"), [])

    def test_the_same_id_cannot_be_written_twice(self):
        memory.add(self._item())
        with self.assertRaises(memory.MemoryError):
            memory.add(self._item())

    def test_an_inference_is_not_promoted_by_itself(self):
        memory.add(self._item(layer="inference", confidence=0.4))
        with self.assertRaises(memory.MemoryError):
            memory.promote("mara-is-patient", approved_by_user=False,
                           profile_id="explicit-jarvis")
        self.assertEqual(memory.items(profile_id="explicit-jarvis", layer="inference")[0].layer,
                         "inference")

    def test_the_users_approval_promotes_it_into_canon(self):
        memory.add(self._item(layer="inference", confidence=0.4))
        promoted = memory.promote("mara-is-patient", approved_by_user=True,
                                  profile_id="explicit-jarvis")
        self.assertEqual(promoted.layer, "canon")
        self.assertTrue(promoted.promoted)

    def test_a_canon_fact_is_not_promoted_again(self):
        memory.add(self._item(layer="canon"))
        with self.assertRaises(memory.MemoryError):
            memory.promote("mara-is-patient", approved_by_user=True, profile_id="explicit-jarvis")

    def test_retiring_keeps_the_record(self):
        memory.add(self._item())
        memory.retire("mara-is-patient", profile_id="explicit-jarvis")
        self.assertEqual(memory.items(profile_id="explicit-jarvis"), [])
        self.assertEqual(len(memory.items(profile_id="explicit-jarvis", include_retired=True)), 1)

    def test_the_memory_file_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            memory.items(profile_id="explicit-jarvis")

    def test_the_memory_file_is_private(self):
        memory.add(self._item())
        path = memory.memory_path()
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
