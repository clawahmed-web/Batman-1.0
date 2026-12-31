"""One world store: a folder per world, and the old single file moved to old/worlds.

Ahmed's decision of 31 Dec: a world is its own file so it can travel and be backed up, and two
stores is the mistake we are removing. These tests hold both halves of that: what the app writes now,
and what happened to what it used to write.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_world as world, adult_mode_storage as storage, world_sessions


class StoreTests(unittest.TestCase):
    def setUp(self):
        """A fresh config folder per test, the way the mode's own suites do it."""
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        # The mode's open state is global: leaving it open changes what later suites see.
        self.addCleanup(adult_mode.lock)

    def tearDown(self):
        try:
            adult_mode.lock()
        except Exception:
            pass

    def world(self, world_id="salt-coast", name="Salt Coast"):
        return world.World(id=world_id, name=name, profile_id="explicit-jarvis",
                           locations=("harbour",), factions=("guild",), laws=("no open flame",))

    def unlocked(self):
        """Turn the mode on the way the app does; an already-active mode is fine."""
        from core import adult_mode as mode
        try:
            mode.activate("correct horse battery staple", confirm_adult=True)
        except Exception:
            pass
        return mode

    def test_a_world_is_a_folder_with_its_own_file(self):
        self.unlocked()
        world.save(self.world())
        folder = world_sessions.Worlds().folder("salt-coast")
        self.assertTrue((folder / world_sessions.META_FILE).is_file())
        self.assertFalse((Path(storage.root()) / "story" / "worlds.json").exists())

    def test_the_world_file_is_private(self):
        self.unlocked()
        world.save(self.world())
        path = world_sessions.Worlds().folder("salt-coast") / world_sessions.META_FILE
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode) & 0o077, 0)

    def test_editing_a_world_keeps_what_is_inside_its_folder(self):
        self.unlocked()
        world.save(self.world())
        store = world_sessions.Worlds()
        store.put_session("salt-coast", "s1", {"beat": 1})
        world.save(self.world(name="Salt Coast Renamed"))
        self.assertEqual(store.sessions("salt-coast"), ["s1"])
        self.assertEqual(world.load("salt-coast").name, "Salt Coast Renamed")


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        # The mode's open state is global: leaving it open changes what later suites see.
        self.addCleanup(adult_mode.lock)

    def test_the_old_single_file_is_imported_and_moved_to_old(self):
        from core import adult_mode as mode
        try:
            mode.activate("correct horse battery staple", confirm_adult=True)
        except Exception:
            pass
        path = world.worlds_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"version": 1, "worlds": [
            {"id": "old-world", "name": "Old World", "profile_id": "explicit-jarvis",
             "locations": ["market"], "factions": [], "laws": ["peace"], "timeline": [],
             "scene": {}, "archived": False},
        ]}), encoding="utf-8")

        listed = [item.id for item in world.worlds(include_archived=True)]
        self.assertIn("old-world", listed)
        self.assertFalse(path.exists())
        moved = list((Path(storage.root()) / "old" / "worlds").glob("worlds.json.*"))
        self.assertTrue(moved)
        mode.lock()


if __name__ == "__main__":
    unittest.main()
