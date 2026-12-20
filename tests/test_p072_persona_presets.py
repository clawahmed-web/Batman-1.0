import unittest

from core.persona_presets import get_persona_preset, list_persona_presets


class PersonaPresetCatalogTests(unittest.TestCase):
    def test_requested_presets_are_available_with_unique_stable_ids(self):
        presets = list_persona_presets()
        names = {preset.display_name for preset in presets}
        self.assertTrue({
            "Zero Two", "Shrek", "Rocky", "Darwin", "Optimus Prime",
            "SpongeBob", "WALL-E", "Baymax",
        } <= names)
        self.assertEqual(len({preset.id for preset in presets}), len(presets))

    def test_presets_are_editable_text_and_do_not_contain_avatar_settings(self):
        for preset in list_persona_presets():
            with self.subTest(preset=preset.id):
                self.assertTrue(preset.summary.strip())
                self.assertTrue(preset.persona.strip())
                self.assertGreater(len(preset.persona), 80)
                self.assertFalse(hasattr(preset, "avatar"))
                self.assertFalse(hasattr(preset, "model_path"))

    def test_unknown_preset_is_rejected(self):
        with self.assertRaises(KeyError):
            get_persona_preset("not-a-real-preset")


if __name__ == "__main__":
    unittest.main()
