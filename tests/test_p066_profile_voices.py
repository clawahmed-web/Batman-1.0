import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import active_profile, paths, profile_voice_store
from core.runtime_identity import runtime_profile
from memory import config_manager


class ProfileVoiceIsolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        self.addCleanup(runtime_profile.cache_clear)
        runtime_profile.cache_clear()
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}).start()
        config = self.root / "Batman" / "config"
        patch.object(config_manager, "BASE_DIR", self.root / "Batman").start()
        patch.object(config_manager, "CONFIG_DIR", config).start()
        patch.object(config_manager, "CONFIG_FILE", config / "api_keys.json").start()

    def test_legacy_global_voice_is_preserved_for_jarvis_only(self):
        config_manager.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        config_manager.CONFIG_FILE.write_text(
            json.dumps({"voice_name": "Fenrir"}), encoding="utf-8"
        )
        self.assertEqual(config_manager.get_voice("jarvis"), "Fenrir")
        self.assertEqual(config_manager.get_voice("edith"), "Aoede")
        self.assertEqual(config_manager.get_voice("friday"), "Kore")
        self.assertEqual(
            json.loads(config_manager.CONFIG_FILE.read_text(encoding="utf-8"))["voice_name"],
            "Fenrir",
        )

    def test_saved_voice_is_isolated_and_persists_per_profile(self):
        config_manager.save_voice("Puck", "edith")
        config_manager.save_voice("Kore", "vision")
        self.assertEqual(config_manager.get_voice("edith"), "Puck")
        self.assertEqual(config_manager.get_voice("vision"), "Kore")
        self.assertEqual(config_manager.get_voice("jarvis"), "Charon")
        self.assertEqual(config_manager.get_voice("alfred"), "Charon")
        stored = json.loads(
            (paths.config_dir() / "batman_profile_voices.json").read_text(encoding="utf-8")
        )
        self.assertEqual(stored, {"edith": "Puck", "vision": "Kore"})

    def test_default_runtime_voice_follows_restart_selected_profile(self):
        active_profile.select_profile("edith")
        runtime_profile.cache_clear()
        self.assertEqual(config_manager.get_voice(), "Aoede")
        config_manager.save_voice("Fenrir")
        self.assertEqual(config_manager.get_voice(), "Fenrir")
        active_profile.select_profile("jarvis")
        runtime_profile.cache_clear()
        self.assertEqual(config_manager.get_voice(), "Charon")
        self.assertEqual(config_manager.get_voice("edith"), "Fenrir")

    def test_invalid_profile_and_voice_are_rejected_without_mutation(self):
        config_manager.save_voice("Charon", "jarvis")
        path = paths.config_dir() / "batman_profile_voices.json"
        before = path.read_bytes()
        for profile_id, voice in (("../escape", "Puck"), ("edith", "Unknown")):
            with self.subTest(profile_id=profile_id, voice=voice):
                with self.assertRaises(ValueError):
                    config_manager.save_voice(voice, profile_id)
                self.assertEqual(path.read_bytes(), before)
        with self.assertRaises(ValueError):
            config_manager.get_voice("../escape")

    def test_corrupt_store_is_not_overwritten(self):
        path = paths.config_dir() / "batman_profile_voices.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{broken", encoding="utf-8")
        before = path.read_bytes()
        self.assertEqual(
            profile_voice_store.get_profile_voice("jarvis", legacy_voice="Puck"),
            "Puck",
        )
        with self.assertRaises(ValueError):
            profile_voice_store.save_profile_voice("edith", "Kore")
        self.assertEqual(path.read_bytes(), before)

    def test_customize_overlay_reads_active_profile_voice(self):
        source = (Path(__file__).resolve().parents[1] / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("from memory.config_manager import get_voice", source)
        self.assertIn("            get_voice(),", source)
        self.assertIn("ERR: Customize partially saved", source)
        overlay = (Path(__file__).resolve().parents[1] / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        self.assertIn('"PROFILE VOICE"', overlay)


if __name__ == "__main__":
    unittest.main()
