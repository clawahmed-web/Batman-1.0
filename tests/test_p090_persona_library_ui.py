import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util

if importlib.util.find_spec("PyQt6") is None:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox

from core import persona_library
from gui import overlays


class PersonaLibraryDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p090-")
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name) / "config"
        self.config_patch = patch.object(persona_library, "config_dir", return_value=self.config)
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.isolation_patch = patch.object(persona_library, "assert_isolated_install")
        self.isolation_patch.start()
        self.addCleanup(self.isolation_patch.stop)

    def test_dialog_creates_edits_and_returns_a_saved_persona(self):
        dialog = overlays.PersonaLibraryDialog()
        dialog.name_input.setText("Rocky")
        dialog.description_input.setText("Collaborative researcher")
        dialog.instructions_input.setPlainText("Curious, patient and scientific.")
        dialog._save_persona()
        self.assertEqual(dialog.persona_list.count(), 1)
        self.assertEqual(dialog.persona_list.currentItem().text(), "Rocky")

        dialog.name_input.setText("Rocky Revised")
        dialog.instructions_input.setPlainText("Updated collaboration style.")
        dialog._save_persona()
        saved = persona_library.list_saved_personas()[0]
        self.assertEqual(saved.id, "rocky")
        self.assertEqual(saved.name, "Rocky Revised")

        dialog._use_persona()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(dialog.selected_persona.instructions, "Updated collaboration style.")
        dialog.close()

    def test_create_assistant_dialog_can_import_saved_persona(self):
        persona_library.save_persona("Shrek", "Blunt but helpful.")
        class FakeLibraryDialog:
            selected_persona = SimpleNamespace(id="shrek", name="Shrek", instructions="Blunt but helpful.")
            def __init__(self, parent=None):
                pass
            def exec(self):
                return QDialog.DialogCode.Accepted

        with patch.object(overlays, "PersonaLibraryDialog", FakeLibraryDialog):
            dialog = overlays.CreateProfileDialog()
            dialog._open_persona_library()
            self.assertEqual(dialog.persona_input.toPlainText(), "Blunt but helpful.")
            dialog.close()

    def test_saved_persona_manager_is_separate_from_avatar_and_profile_controls(self):
        dialog = overlays.PersonaLibraryDialog()
        self.assertIsNone(getattr(dialog, "avatar_input", None))
        self.assertIsNone(getattr(dialog, "profile_selector", None))
        self.assertEqual(dialog.persona_list.count(), 0)
        dialog.close()

    def test_delete_requires_confirmation_and_removes_only_library_record(self):
        persona_library.save_persona("Custom", "Only persona instructions.")
        dialog = overlays.PersonaLibraryDialog()
        with patch.object(overlays.QMessageBox, "question",
                          return_value=QMessageBox.StandardButton.Yes):
            dialog._delete_persona()
        self.assertEqual(persona_library.list_saved_personas(), ())
        dialog.close()


if __name__ == "__main__":
    unittest.main()
