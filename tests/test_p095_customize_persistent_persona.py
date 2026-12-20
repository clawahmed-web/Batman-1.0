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


class CustomizePersistentPersonaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_existing_persona_reference_is_loaded_and_preserved_on_save(self):
        dialog = overlays.CustomizeOverlay(
            assistant_name="JARVIS",
            persona="Copied instructions.",
            persona_ref="rocky-research",
        )
        captured = []
        dialog.saved.connect(lambda *args: captured.append(args))
        dialog._save()
        self.assertEqual(len(captured), 1)
        self.assertEqual(len(captured[0]), 6)
        self.assertEqual(captured[0][4], "Copied instructions.")
        self.assertEqual(captured[0][5], "rocky-research")
        dialog.close()

    def test_manual_persona_edit_detaches_saved_reference(self):
        dialog = overlays.CustomizeOverlay(
            assistant_name="JARVIS",
            persona="Copied instructions.",
            persona_ref="rocky-research",
        )
        dialog._persona_input.append("Custom addition.")
        self.assertEqual(dialog.selected_persona_id, "")
        self.assertEqual(
            dialog._persona_source_label.text(), "PERSONA SOURCE: CUSTOM TEXT"
        )
        dialog.close()

    def test_library_selection_saves_reference_not_just_copied_text(self):
        persona = SimpleNamespace(
            id="shrek-persona", name="Shrek", instructions="Blunt and practical."
        )

        class FakeLibraryDialog:
            selected_persona = persona
            def __init__(self, parent=None):
                pass
            def exec(self):
                return QDialog.DialogCode.Accepted

        dialog = overlays.CustomizeOverlay(persona="Old instructions.")
        with (
            patch.object(overlays, "PersonaLibraryDialog", FakeLibraryDialog),
            patch("core.persona_library.get_saved_persona", return_value=persona),
        ):
            dialog._open_persona_library()
        self.assertEqual(dialog._persona_input.toPlainText(), persona.instructions)
        self.assertEqual(dialog.selected_persona_id, persona.id)
        self.assertEqual(dialog.selected_persona_id, persona.id)
        self.assertEqual(dialog.selected_persona_name, persona.name)
        self.assertIn(persona.name, dialog._persona_source_label.text())
        captured = []
        dialog.saved.connect(lambda *args: captured.append(args))
        dialog._save()
        self.assertEqual(captured[0][5], persona.id)
        dialog.close()


if __name__ == "__main__":
    unittest.main()
