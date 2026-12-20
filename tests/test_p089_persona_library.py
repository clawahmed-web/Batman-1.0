import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import persona_library


class SavedPersonaLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p089-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.patch = patch.object(persona_library, "config_dir", return_value=self.config)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.isolation = patch.object(persona_library, "assert_isolated_install")
        self.isolation.start()
        self.addCleanup(self.isolation.stop)

    def test_create_list_get_and_persist_persona(self):
        saved = persona_library.save_persona(
            "Rocky", "Curious and collaborative.", description="Research partner",
            source_preset_id="rocky-inspired",
        )
        self.assertEqual(saved.id, "rocky")
        self.assertEqual(persona_library.get_saved_persona("rocky"), saved)
        self.assertEqual(persona_library.list_saved_personas(), (saved,))
        self.assertTrue((self.config / "batman_persona_library.json").is_file())

    def test_saved_persona_can_be_edited_without_changing_its_identity(self):
        saved = persona_library.save_persona("Shrek", "Dry humor.")
        updated = persona_library.save_persona(
            "Shrek Revised", "Direct and practical.", persona_id=saved.id
        )
        self.assertEqual(updated.id, saved.id)
        self.assertEqual(updated.name, "Shrek Revised")
        self.assertEqual(len(persona_library.list_saved_personas()), 1)

    def test_names_are_unique_and_new_ids_are_stable_and_collision_safe(self):
        first = persona_library.save_persona("My Persona", "One.")
        second = persona_library.save_persona("My Persona", "Two.")
        self.assertEqual((first.id, second.id), ("my-persona", "my-persona-2"))
        with self.assertRaisesRegex(ValueError, "already in use"):
            persona_library.save_persona("MY PERSONA", "Duplicate.")

    def test_invalid_input_and_unknown_update_are_rejected(self):
        for kwargs in (
            {"name": "", "instructions": "Valid."},
            {"name": "Valid", "instructions": ""},
            {"name": "Bad\u0000Name", "instructions": "Valid."},
            {"name": "x" * 65, "instructions": "Valid."},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                persona_library.save_persona(**kwargs)
        with self.assertRaisesRegex(ValueError, "Unknown saved persona"):
            persona_library.save_persona("Ghost", "No.", persona_id="ghost")

    def test_delete_only_removes_user_saved_persona(self):
        saved = persona_library.save_persona("Custom", "Independent.")
        self.assertTrue(persona_library.delete_saved_persona(saved.id))
        self.assertFalse(persona_library.delete_saved_persona(saved.id))
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_corrupt_store_is_not_overwritten(self):
        self.config.mkdir(parents=True)
        path = self.config / "batman_persona_library.json"
        path.write_text("{broken", encoding="utf-8")
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "existing data was preserved"):
            persona_library.save_persona("New", "Should not overwrite.")
        self.assertEqual(path.read_bytes(), before)

    def test_duplicate_records_and_malformed_records_fail_closed(self):
        self.config.mkdir(parents=True)
        path = self.config / "batman_persona_library.json"
        record = {"id":"alpha","name":"Alpha","instructions":"One.","description":"","source_preset_id":""}
        path.write_text(json.dumps([record, record]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "could not be loaded"):
            persona_library.list_saved_personas()

    def test_library_limit_is_enforced(self):
        for index in range(persona_library.MAX_PERSONAS):
            persona_library.save_persona(f"Persona {index}", f"Instructions {index}.")
        with self.assertRaisesRegex(ValueError, "At most"):
            persona_library.save_persona("Overflow", "No more.")

    def test_persona_records_do_not_contain_avatar_or_assistant_fields(self):
        saved = persona_library.save_persona("Independent", "Persona only.")
        self.assertEqual(set(saved.__dataclass_fields__), {
            "id", "name", "instructions", "description", "source_preset_id"
        })
        self.assertFalse(hasattr(saved, "avatar"))
        self.assertFalse(hasattr(saved, "profile_id"))


if __name__ == "__main__":
    unittest.main()
