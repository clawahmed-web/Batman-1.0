import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util
if importlib.util.find_spec("PyQt6") is None:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from PyQt6.QtWidgets import QApplication
from gui import overlays


class PersonaLinkControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def test_linked_persona_name_is_visible(self):
        saved = SimpleNamespace(name="Rocky Research")
        with patch("core.persona_library.get_saved_persona", return_value=saved):
            dialog = overlays.CustomizeOverlay(
                persona="Safe copied text.", persona_ref="rocky-research"
            )
        self.assertEqual(dialog.selected_persona_name, "Rocky Research")
        self.assertIn("Rocky Research", dialog._persona_source_label.text())
        self.assertTrue(dialog._persona_unlink_btn.isEnabled())
        dialog.close()

    def test_unlink_keeps_copied_instructions_and_disables_unlink(self):
        saved = SimpleNamespace(name="Shrek")
        with patch("core.persona_library.get_saved_persona", return_value=saved):
            dialog = overlays.CustomizeOverlay(
                persona="Keep this exact instruction copy.", persona_ref="shrek"
            )
        dialog._unlink_persona_reference()
        self.assertEqual(dialog.selected_persona_id, "")
        self.assertEqual(
            dialog._persona_input.toPlainText(),
            "Keep this exact instruction copy.",
        )
        self.assertEqual(
            dialog._persona_source_label.text(), "PERSONA SOURCE: CUSTOM TEXT"
        )
        self.assertFalse(dialog._persona_unlink_btn.isEnabled())
        dialog.close()

    def test_deleted_library_reference_shows_fallback_and_can_be_unlinked(self):
        with patch(
            "core.persona_library.get_saved_persona",
            side_effect=KeyError("deleted"),
        ):
            dialog = overlays.CustomizeOverlay(
                persona="Last known safe copy.", persona_ref="deleted-persona"
            )
        self.assertIn("MISSING LIBRARY ENTRY", dialog._persona_source_label.text())
        self.assertIn("USING COPIED TEXT", dialog._persona_source_label.text())
        self.assertTrue(dialog._persona_unlink_btn.isEnabled())
        dialog._unlink_persona_reference()
        self.assertEqual(dialog.selected_persona_id, "")
        self.assertEqual(
            dialog._persona_input.toPlainText(), "Last known safe copy."
        )
        dialog.close()


if __name__ == "__main__":
    unittest.main()
