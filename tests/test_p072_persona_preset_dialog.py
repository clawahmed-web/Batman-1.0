import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt6.QtWidgets import QApplication
except ImportError:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from gui.overlays import CreateProfileDialog
from core.assistant_profiles import Profile
from gui import avatar_creator


class PersonaPresetDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def test_preset_populates_editable_persona_field(self):
        dialog = CreateProfileDialog()
        index = dialog.preset_input.findData("rocky-inspired")
        self.assertGreaterEqual(index, 0)
        dialog.preset_input.setCurrentIndex(index)
        self.assertIn("scientific curiosity", dialog.persona_input.toPlainText().lower())
        self.assertIn("nonhuman engineer", dialog.persona_input.toPlainText().lower())
        dialog.persona_input.setPlainText("My own edited Rocky-inspired persona")
        self.assertEqual(dialog.values()[2], "My own edited Rocky-inspired persona")
        dialog.close()

    def test_custom_persona_option_does_not_overwrite_user_text(self):
        dialog = CreateProfileDialog()
        dialog.persona_input.setPlainText("Custom instructions")
        dialog.preset_input.setCurrentIndex(0)
        self.assertEqual(dialog.persona_input.toPlainText(), "Custom instructions")
        dialog.close()

    def test_avatar_studio_lists_custom_assistant_profiles(self):
        profiles = {
            "jarvis": Profile("jarvis", "JARVIS", "Manager"),
            "scout": Profile("scout", "SCOUT", "Research assistant"),
        }
        with patch.object(avatar_creator, "initialize_profiles", return_value=profiles):
            self.assertEqual(
                avatar_creator.assistant_profile_options(),
                (("JARVIS", "jarvis"), ("SCOUT", "scout")),
            )


if __name__ == "__main__":
    unittest.main()
