import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import active_profile, assistant_profiles, paths
from core.runtime_identity import persona_instruction
from core.persona_presets import list_persona_presets


class AlfredDefaultIdentityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}).start()

    def test_fresh_install_defaults_to_alfred_and_keeps_jarvis(self):
        profiles = assistant_profiles.initialize_profiles()
        self.assertEqual(active_profile.get_active_profile().id, "alfred")
        self.assertEqual(profiles["alfred"].display_name, "ALFRED")
        self.assertEqual(profiles["jarvis"].display_name, "JARVIS")
        preset_names = {p.display_name for p in list_persona_presets()}
        self.assertTrue({"Zero Two", "Shrek", "Rocky", "Darwin"} <= preset_names)

    def test_existing_six_profile_registry_is_migrated_without_overwriting_edits(self):
        path = paths.config_dir() / "batman_profiles.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        old_rows = [
            {"id": p.id, "display_name": ("J.A.R.V.I.S." if p.id == "jarvis" else p.display_name),
             "persona": p.persona, "persona_ref": ""}
            for p in assistant_profiles.DEFAULTS if p.id != "alfred"
        ]
        path.write_text(json.dumps(old_rows), encoding="utf-8")
        profiles = assistant_profiles.initialize_profiles()
        self.assertEqual(profiles["jarvis"].display_name, "J.A.R.V.I.S.")
        self.assertEqual(profiles["alfred"].display_name, "ALFRED")
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertIn("alfred", {row["id"] for row in saved})

    def test_runtime_prompt_separates_batman_from_alfred(self):
        profile = assistant_profiles.defaults()["alfred"]
        prompt = persona_instruction(profile)
        self.assertIn("The user is Batman", prompt)
        self.assertIn("You are the selected assistant, not Batman", prompt)
        self.assertIn("British English", prompt)
        self.assertIn("ALFRED", prompt)

    def test_explicit_jarvis_selection_is_preserved(self):
        selected = active_profile.select_profile("jarvis")
        self.assertEqual(selected.id, "jarvis")
        self.assertEqual(active_profile.get_active_profile().id, "jarvis")


if __name__ == "__main__":
    unittest.main()
