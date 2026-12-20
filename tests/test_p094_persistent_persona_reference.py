import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core import assistant_profiles, paths, persona_library
from core.profile_editor import create_profile, edit_profile


class PersistentPersonaReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p094-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path_patch = patch.object(paths, "_SOURCE_ROOT", self.root / "Batman")
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.env_patch = patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)})
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.isolation_patch = patch.object(paths, "assert_isolated_install")
        self.isolation_patch.start()
        self.addCleanup(self.isolation_patch.stop)
        self.library_config_patch = patch.object(
            persona_library, "config_dir", return_value=self.root / "config"
        )
        self.library_config_patch.start()
        self.addCleanup(self.library_config_patch.stop)

    def test_new_profile_persists_saved_persona_reference(self):
        saved = persona_library.save_persona(
            "Rocky Research", "Curious, patient and scientific."
        )
        profile = create_profile(
            "rocky", "ROCKY", "Copied instructions.", persona_ref=saved.id
        )
        loaded = assistant_profiles.initialize_profiles()["rocky"]
        self.assertEqual(loaded.persona_ref, saved.id)
        self.assertEqual(
            assistant_profiles.resolve_profile_persona(loaded),
            "Curious, patient and scientific.",
        )

    def test_missing_or_deleted_library_record_falls_back_to_copied_text(self):
        saved = persona_library.save_persona("Shrek", "Blunt and practical.")
        profile = create_profile(
            "shrek", "SHREK", "Last known safe instructions.", persona_ref=saved.id
        )
        persona_library.delete_saved_persona(saved.id)
        loaded = assistant_profiles.initialize_profiles()["shrek"]
        self.assertEqual(
            assistant_profiles.resolve_profile_persona(loaded),
            "Last known safe instructions.",
        )
        self.assertEqual(loaded.persona_ref, saved.id)

    def test_legacy_profile_rows_without_persona_ref_still_load(self):
        path = self.root / "legacy-profiles.json"
        rows = [
            {"id": p.id, "display_name": p.display_name, "persona": p.persona}
            for p in assistant_profiles.defaults().values()
        ]
        path.write_text(json.dumps(rows), encoding="utf-8")
        loaded = assistant_profiles.load_profiles(path)
        self.assertEqual(loaded["jarvis"].persona_ref, "")
        self.assertEqual(
            assistant_profiles.resolve_profile_persona(loaded["jarvis"]),
            "Formal manager",
        )

    def test_edit_can_replace_or_clear_persona_reference(self):
        saved = persona_library.save_persona("EDITH Persona", "Playful and bright.")
        create_profile("edith_custom", "EDITH CUSTOM", "Text fallback.")
        updated = edit_profile("edith_custom", persona_ref=saved.id)
        self.assertEqual(updated.persona_ref, saved.id)
        cleared = edit_profile("edith_custom", persona_ref="")
        self.assertEqual(cleared.persona_ref, "")


if __name__ == "__main__":
    unittest.main()
