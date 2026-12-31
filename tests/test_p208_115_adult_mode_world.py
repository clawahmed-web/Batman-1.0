"""P208.115: a world owns its places and laws, and a scene stays inside them."""
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_storage as storage, adult_mode_world as world

BASE = dict(
    id="salt-coast",
    name="The Salt Coast",
    profile_id="explicit-jarvis",
    locations=("harbour", "lighthouse"),
    factions=("the guild",),
    laws=("no one sails at night",),
    timeline=({"when": "before the story", "what": "the harbour closed"},),
)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class WorldTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def _world(self, **overrides):
        values = dict(BASE)
        values.update(overrides)
        return world.World(**values)

    def test_a_complete_world_is_accepted(self):
        self.assertEqual(self._world().name, "The Salt Coast")

    def test_a_world_needs_a_name_and_a_place(self):
        with self.assertRaises(world.WorldError):
            self._world(name=" ")
        with self.assertRaises(world.WorldError):
            self._world(locations=())

    def test_a_world_needs_its_laws(self):
        with self.assertRaises(world.WorldError):
            self._world(laws=())

    def test_every_timeline_entry_needs_a_time_and_an_event(self):
        with self.assertRaises(world.WorldError):
            self._world(timeline=({"when": "later"},))
        with self.assertRaises(world.WorldError):
            self._world(timeline=({"what": "something"},))

    def test_a_saved_world_loads_back_unchanged(self):
        world.save(self._world())
        loaded = world.load("salt-coast")
        self.assertEqual(tuple(loaded.locations), ("harbour", "lighthouse"))
        self.assertEqual(loaded.timeline[0]["what"], "the harbour closed")

    def test_a_scene_cannot_happen_in_a_place_the_world_does_not_have(self):
        with self.assertRaises(world.WorldError):
            self._world(scene={"location": "desert"})

    def test_a_scene_can_be_set_inside_the_world(self):
        world.save(self._world())
        moved = world.set_scene("salt-coast", location="harbour", present=("Mara",), goal="leave")
        self.assertEqual(moved.scene["location"], "harbour")
        self.assertEqual(tuple(moved.scene["present"]), ("Mara",))
        self.assertEqual(world.load("salt-coast").scene["goal"], "leave")

    def test_archiving_keeps_the_world(self):
        world.save(self._world())
        world.archive("salt-coast")
        self.assertEqual(world.worlds(), [])
        self.assertTrue(world.load("salt-coast").archived)
        self.assertEqual(len(world.worlds(include_archived=True)), 1)

    def test_the_list_is_sorted_by_name(self):
        world.save(self._world())
        world.save(self._world(id="north-road", name="The North Road"))
        self.assertEqual([row.name for row in world.worlds()], ["The North Road", "The Salt Coast"])

    def test_the_world_file_needs_the_mode_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            world.worlds()

    def test_the_world_file_is_private(self):
        """A world is its own file in its own folder now (Ahmed, 31 Dec) - and still private.

        The old single worlds.json is no longer written, so this asserts the property on the file
        that replaced it rather than on the one that used to hold it.
        """
        world.save(self._world())
        from core import world_sessions

        path = world_sessions.Worlds().folder("salt-coast") / world_sessions.META_FILE
        self.assertTrue(path.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
