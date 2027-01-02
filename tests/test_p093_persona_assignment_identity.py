import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util
if importlib.util.find_spec("PyQt6") is None:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from PyQt6.QtWidgets import QApplication, QDialog
from gui import overlays


class PersonaAssignmentIdentityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def test_create_profile_shows_saved_source_and_keeps_values_contract(self):
        persona = SimpleNamespace(
            id="zero-two-inspired-copy",
            name="Zero Two Custom",
            instructions="Bold, warm and loyal.",
        )

        class FakeLibraryDialog:
            selected_persona = persona
            def __init__(self, parent=None):
                pass
            def exec(self):
                return QDialog.DialogCode.Accepted

        with patch.object(overlays, "PersonaLibraryDialog", FakeLibraryDialog):
            dialog = overlays.CreateProfileDialog()
            dialog._open_persona_library()
            self.assertEqual(dialog.selected_persona_id, persona.id)
            self.assertEqual(dialog.selected_persona_name, persona.name)
            self.assertIn("SAVED LIBRARY", dialog.persona_source_label.text())
            self.assertIn(persona.name, dialog.persona_source_label.text())
            self.assertEqual(dialog.values()[2], persona.instructions)
            self.assertEqual(len(dialog.values()), 3)
            dialog.close()

    def test_manual_edit_clears_saved_persona_source(self):
        persona = SimpleNamespace(
            id="shrek-copy", name="Shrek Custom", instructions="Blunt and practical."
        )

        class FakeLibraryDialog:
            selected_persona = persona
            def __init__(self, parent=None):
                pass
            def exec(self):
                return QDialog.DialogCode.Accepted

        with patch.object(overlays, "PersonaLibraryDialog", FakeLibraryDialog):
            dialog = overlays.CreateProfileDialog()
            dialog._open_persona_library()
            dialog.persona_input.append(" Add a little dry humor.")
            self.assertEqual(dialog.selected_persona_id, "")
            self.assertEqual(dialog.selected_persona_name, "")
            self.assertEqual(dialog.persona_source_label.text(), "PERSONA SOURCE: CUSTOM TEXT")
            dialog.close()

    def test_builtin_preset_is_labeled_as_editable_copy_not_saved_library_item(self):
        dialog = overlays.CreateProfileDialog()
        index = dialog.preset_input.findData("shrek-inspired")
        self.assertGreater(index, 0)
        dialog.preset_input.setCurrentIndex(index)
        self.assertEqual(dialog.selected_persona_id, "")
        self.assertIn("BUILT-IN PRESET", dialog.persona_source_label.text())
        self.assertIn("editable instructions", dialog.persona_source_label.text())
        dialog.close()


if __name__ == "__main__":
    unittest.main()
