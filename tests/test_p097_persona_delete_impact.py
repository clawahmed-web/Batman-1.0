import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util
if importlib.util.find_spec("PyQt6") is None:
    raise unittest.SkipTest("PyQt6 is not installed in this test environment")

from PyQt6.QtWidgets import QApplication, QMessageBox

from core import assistant_profiles, persona_library
from gui import overlays


class PersonaDeleteImpactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p097-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile_config = patch.object(
            assistant_profiles, "config_dir", return_value=self.root / "config"
        )
        self.profile_config.start()
        self.addCleanup(self.profile_config.stop)
        self.persona_config = patch.object(
            persona_library, "config_dir", return_value=self.root / "config"
        )
        self.persona_config.start()
        self.addCleanup(self.persona_config.stop)
        self.profile_isolation = patch.object(assistant_profiles, "assert_isolated_install")
        self.profile_isolation.start()
        self.addCleanup(self.profile_isolation.stop)
        self.persona_isolation = patch.object(persona_library, "assert_isolated_install")
        self.persona_isolation.start()
        self.addCleanup(self.persona_isolation.stop)

    def _link_profiles(self, persona_id):
        profiles = assistant_profiles.defaults()
        profiles["jarvis"] = replace(
            profiles["jarvis"], persona="JARVIS last-known instructions.",
            persona_ref=persona_id,
        )
        profiles["edith"] = replace(
            profiles["edith"], persona="EDITH last-known instructions.",
            persona_ref=persona_id,
        )
        assistant_profiles.save_profiles(
            self.root / "config" / "batman_profiles.json", profiles
        )

    def test_delete_confirmation_names_linked_assistants_and_preserves_fallbacks(self):
        saved = persona_library.save_persona("Research Persona", "Current library instructions.")
        self._link_profiles(saved.id)
        dialog = overlays.PersonaLibraryDialog()
        captured = []

        def confirm(parent, title, message, buttons, default):
            captured.append((title, message))
            return QMessageBox.StandardButton.Yes

        with patch.object(overlays.QMessageBox, "question", side_effect=confirm):
            dialog._delete_persona()

        self.assertIn("JARVIS", captured[0][1])
        self.assertIn("EDITH", captured[0][1])
        self.assertIn("saved instruction copies remain available as a fallback", captured[0][1])
        self.assertEqual(persona_library.list_saved_personas(), ())
        profiles = assistant_profiles.initialize_profiles()
        self.assertEqual(
            assistant_profiles.resolve_profile_persona(profiles["jarvis"]),
            "JARVIS last-known instructions.",
        )
        self.assertEqual(
            assistant_profiles.resolve_profile_persona(profiles["edith"]),
            "EDITH last-known instructions.",
        )
        dialog.close()

    def test_cancel_delete_keeps_library_entry_and_profile_links(self):
        saved = persona_library.save_persona("Shrek", "Direct and practical.")
        self._link_profiles(saved.id)
        dialog = overlays.PersonaLibraryDialog()
        with patch.object(
            overlays.QMessageBox, "question",
            return_value=QMessageBox.StandardButton.No,
        ):
            dialog._delete_persona()
        self.assertEqual(persona_library.get_saved_persona(saved.id).name, "Shrek")
        linked = assistant_profiles.profiles_using_persona(saved.id)
        self.assertEqual([profile.display_name for profile in linked], ["JARVIS", "EDITH"])
        dialog.close()

    def test_profile_usage_query_rejects_invalid_reference(self):
        with self.assertRaises(ValueError):
            assistant_profiles.profiles_using_persona("../outside")


if __name__ == "__main__":
    unittest.main()
