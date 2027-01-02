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


class PersonaExplicitDetachTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p098-")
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

    def _create_linked_persona(self):
        saved = persona_library.save_persona(
            "Shared Research", "Library instructions that remain reusable."
        )
        profiles = assistant_profiles.defaults()
        profiles["jarvis"] = replace(
            profiles["jarvis"], persona="JARVIS's own saved fallback.",
            persona_ref=saved.id,
        )
        profiles["edith"] = replace(
            profiles["edith"], persona="EDITH's own saved fallback.",
            persona_ref=saved.id,
        )
        assistant_profiles.save_profiles(
            self.root / "config" / "batman_profiles.json", profiles
        )
        return saved

    def test_explicit_detach_preserves_each_profile_copy_and_persona_record(self):
        saved = self._create_linked_persona()
        dialog = overlays.PersonaLibraryDialog()
        dialog._persona_id = saved.id
        dialog._refresh_linked_assistant_controls()
        self.assertTrue(dialog.detach_button.isEnabled())
        captured = []

        def confirm(parent, title, message, buttons, default):
            captured.append(message)
            return QMessageBox.StandardButton.Yes

        with patch.object(overlays.QMessageBox, "question", side_effect=confirm):
            dialog._detach_linked_assistants()

        self.assertIn("JARVIS", captured[0])
        self.assertIn("EDITH", captured[0])
        profiles = assistant_profiles.initialize_profiles()
        self.assertEqual(profiles["jarvis"].persona_ref, "")
        self.assertEqual(profiles["edith"].persona_ref, "")
        self.assertEqual(profiles["jarvis"].persona, "JARVIS's own saved fallback.")
        self.assertEqual(profiles["edith"].persona, "EDITH's own saved fallback.")
        self.assertEqual(persona_library.get_saved_persona(saved.id).name, "Shared Research")
        self.assertFalse(dialog.detach_button.isEnabled())
        dialog.close()

    def test_cancel_detach_preserves_all_links_and_copies(self):
        saved = self._create_linked_persona()
        dialog = overlays.PersonaLibraryDialog()
        dialog._persona_id = saved.id
        dialog._refresh_linked_assistant_controls()
        with patch.object(
            overlays.QMessageBox, "question",
            return_value=QMessageBox.StandardButton.No,
        ):
            dialog._detach_linked_assistants()
        profiles = assistant_profiles.initialize_profiles()
        self.assertEqual(profiles["jarvis"].persona_ref, saved.id)
        self.assertEqual(profiles["edith"].persona_ref, saved.id)
        self.assertTrue(dialog.detach_button.isEnabled())
        dialog.close()

    def test_core_detach_is_idempotent_and_rejects_invalid_ids(self):
        saved = self._create_linked_persona()
        detached = assistant_profiles.unlink_profiles_using_persona(saved.id)
        self.assertEqual([p.id for p in detached], ["jarvis", "edith"])
        self.assertEqual(assistant_profiles.unlink_profiles_using_persona(saved.id), ())
        with self.assertRaises(ValueError):
            assistant_profiles.unlink_profiles_using_persona("../invalid")

    def test_unlinked_persona_without_profiles_is_not_modified(self):
        saved = persona_library.save_persona("Standalone", "No assistant uses me.")
        self.assertEqual(assistant_profiles.unlink_profiles_using_persona(saved.id), ())
        self.assertEqual(persona_library.get_saved_persona(saved.id).instructions,
                         "No assistant uses me.")


if __name__ == "__main__":
    unittest.main()
