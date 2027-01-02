import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util
if importlib.util.find_spec("PyQt6") is None:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from PyQt6.QtWidgets import QApplication
from core import persona_library
from gui.overlays import PersonaLibraryDialog


class PersonaLibraryPresetImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p091-")
        self.addCleanup(self.temp.cleanup)
        self.config_patch = patch.object(
            persona_library, "config_dir", return_value=Path(self.temp.name) / "config"
        )
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.isolation_patch = patch.object(persona_library, "assert_isolated_install")
        self.isolation_patch.start()
        self.addCleanup(self.isolation_patch.stop)

    def test_builtin_preset_is_copied_as_editable_user_owned_persona(self):
        dialog = PersonaLibraryDialog()
        index = dialog.preset_picker.findData("shrek-inspired")
        self.assertGreater(index, 0)
        dialog.preset_picker.setCurrentIndex(index)
        dialog._import_builtin_preset()
        self.assertEqual(dialog.name_input.text(), "Shrek")
        self.assertIn("dry humor", dialog.instructions_input.toPlainText())
        self.assertIsNone(dialog._persona_id)
        self.assertEqual(dialog._source_preset_id, "shrek-inspired")

        dialog.instructions_input.setPlainText("My own edited version.")
        dialog._save_persona()
        saved = persona_library.list_saved_personas()[0]
        self.assertEqual(saved.source_preset_id, "shrek-inspired")
        self.assertEqual(saved.instructions, "My own edited version.")
        self.assertEqual(saved.name, "Shrek")
        dialog.close()

    def test_rocky_preset_is_copied_into_editable_user_owned_library(self):
        dialog = PersonaLibraryDialog()
        index = dialog.preset_picker.findData("rocky-inspired")
        self.assertGreater(index, 0)
        dialog.preset_picker.setCurrentIndex(index)
        dialog._import_builtin_preset()

        original = dialog.instructions_input.toPlainText()
        self.assertIn("nonhuman engineer", original.lower())
        self.assertIn("testable solutions", original.lower())
        self.assertEqual(dialog._source_preset_id, "rocky-inspired")
        self.assertIsNone(dialog._persona_id)

        edited = original + " Ask before making irreversible changes."
        dialog.instructions_input.setPlainText(edited)
        dialog._save_persona()

        saved = persona_library.list_saved_personas()[0]
        self.assertEqual(saved.source_preset_id, "rocky-inspired")
        self.assertEqual(saved.name, "Rocky")
        self.assertEqual(saved.instructions, edited)
        self.assertNotIn("avatar", saved.__dataclass_fields__)
        dialog.close()

    def test_zero_two_and_darwin_import_as_editable_user_owned_personas(self):
        for preset_id, expected_name in (
            ("zero-two-inspired", "Zero Two"),
            ("darwin-inspired", "Darwin"),
        ):
            with self.subTest(preset=preset_id):
                dialog = PersonaLibraryDialog()
                index = dialog.preset_picker.findData(preset_id)
                self.assertGreater(index, 0)
                dialog.preset_picker.setCurrentIndex(index)
                dialog._import_builtin_preset()

                original = dialog.instructions_input.toPlainText()
                self.assertTrue(original.strip())
                self.assertEqual(dialog.name_input.text(), expected_name)
                self.assertEqual(dialog._source_preset_id, preset_id)
                self.assertIsNone(dialog._persona_id)

                edited = original + " Respect the user's explicit boundaries."
                dialog.instructions_input.setPlainText(edited)
                self.assertTrue(dialog._save_persona())

                saved = next(
                    persona for persona in persona_library.list_saved_personas()
                    if persona.source_preset_id == preset_id
                )
                self.assertEqual(saved.name, expected_name)
                self.assertEqual(saved.instructions, edited)
                self.assertNotIn("avatar", saved.__dataclass_fields__)
                dialog.close()

    def test_search_filters_saved_personas_without_deleting_them(self):
        persona_library.save_persona("Zero Two", "Bold.")
        persona_library.save_persona("Shrek", "Blunt.")
        dialog = PersonaLibraryDialog()
        self.assertEqual(dialog.persona_list.count(), 2)
        dialog.search_input.setText("shre")
        visible = [
            dialog.persona_list.item(i).text()
            for i in range(dialog.persona_list.count())
            if not dialog.persona_list.item(i).isHidden()
        ]
        self.assertEqual(visible, ["Shrek"])
        self.assertEqual(len(persona_library.list_saved_personas()), 2)
        dialog.close()


if __name__ == "__main__":
    unittest.main()
