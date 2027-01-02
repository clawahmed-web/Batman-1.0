import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util
if importlib.util.find_spec("PyQt6") is None:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from PyQt6.QtWidgets import QApplication, QDialog
from core import persona_library
from gui.overlays import PersonaLibraryDialog


class PersonaUnsavedEditGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p092-")
        self.addCleanup(self.temp.cleanup)
        self.config_patch = patch.object(
            persona_library, "config_dir", return_value=Path(self.temp.name) / "config"
        )
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.isolation_patch = patch.object(persona_library, "assert_isolated_install")
        self.isolation_patch.start()
        self.addCleanup(self.isolation_patch.stop)

    def test_cancel_exit_keeps_dialog_open_and_does_not_write_edits(self):
        original = persona_library.save_persona("JARVIS", "Original instructions.")
        dialog = PersonaLibraryDialog()
        dialog.show()
        self.app.processEvents()
        dialog.instructions_input.setPlainText("Uncommitted changes.")
        with patch.object(dialog, "_ask_unsaved_changes", return_value="cancel"):
            dialog.reject()
        self.assertFalse(dialog.isHidden())
        self.assertEqual(persona_library.get_saved_persona(original.id).instructions,
                         "Original instructions.")
        dialog._loaded_snapshot = dialog._current_snapshot()
        dialog.close()

    def test_discard_before_use_returns_persisted_version_not_draft(self):
        original = persona_library.save_persona("EDITH", "Saved version.")
        dialog = PersonaLibraryDialog()
        dialog.instructions_input.setPlainText("Unsaved draft.")
        with patch.object(dialog, "_ask_unsaved_changes", return_value="discard"):
            dialog._use_persona()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(dialog.selected_persona.instructions, "Saved version.")
        dialog.close()

    def test_save_before_exit_persists_edits(self):
        original = persona_library.save_persona("FRIDAY", "Before edit.")
        dialog = PersonaLibraryDialog()
        dialog.instructions_input.setPlainText("Saved update.")
        with patch.object(dialog, "_ask_unsaved_changes", return_value="save"):
            dialog.reject()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Rejected)
        self.assertEqual(persona_library.get_saved_persona(original.id).instructions,
                         "Saved update.")
        dialog.close()

    def test_cancel_switch_restores_previous_selection_and_keeps_draft(self):
        persona_library.save_persona("Alpha", "A.")
        persona_library.save_persona("Beta", "B.")
        dialog = PersonaLibraryDialog()
        dialog.persona_list.setCurrentRow(0)
        dialog.instructions_input.setPlainText("Unsaved Alpha.")
        with patch.object(dialog, "_ask_unsaved_changes", return_value="cancel"):
            dialog.persona_list.setCurrentRow(1)
        self.assertEqual(dialog.persona_list.currentItem().text(), "Alpha")
        self.assertEqual(dialog.instructions_input.toPlainText(), "Unsaved Alpha.")
        dialog._loaded_snapshot = dialog._current_snapshot()
        dialog.close()


if __name__ == "__main__":
    unittest.main()
