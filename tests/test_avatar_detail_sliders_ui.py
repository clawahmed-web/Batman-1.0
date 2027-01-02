"""The 18 per-feature sliders are built, pushed live and saved with the profile."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class AvatarDetailSliderTests(unittest.TestCase):
    def setUp(self):
        try:
            from PyQt6.QtWidgets import QApplication
            from gui import avatar_creator
            from core.avatar_profiles import AvatarProfileStore
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")
        self.avatar_creator = avatar_creator
        self.store_class = AvatarProfileStore
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = QApplication.instance() or QApplication(['batman-tests'])

    def _dialog(self):
        avatar_creator = self.avatar_creator
        store = self.store_class(Path(self.temp.name))
        installer = Mock()
        installer.is_installed.return_value = False
        models = Mock()
        models.metadata.return_value = None
        server = Mock()
        patches = [
            patch.object(avatar_creator, "AvatarCreatorInstaller", return_value=installer),
            patch.object(avatar_creator, "AvatarModelStore", return_value=models),
            patch.object(avatar_creator, "AvatarCreatorServer", return_value=server),
            patch.object(avatar_creator, "AvatarProfileStore", return_value=store),
            patch.object(avatar_creator, "QWebEngineView", None),
            patch.object(avatar_creator.QMessageBox, "warning", lambda *a, **k: None),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        return avatar_creator.AvatarCreatorDialog(), store

    def test_every_feature_has_a_slider(self):
        dialog, _ = self._dialog()
        keys = set(dialog.detail_sliders)
        expected = {
            ("face", "eye"), ("face", "nose"), ("face", "mouth"), ("face", "lips"), ("face", "chin"),
            ("face", "forehead"), ("face", "cheeks"), ("face", "ears"), ("face", "head"),
            ("body", "chest"), ("body", "waist"), ("body", "hip"), ("body", "buttocks"),
            ("body", "shoulder"), ("body", "arm"), ("body", "thigh"), ("body", "calf"), ("body", "neck"),
        }
        self.assertEqual(keys, expected)
        for spin in dialog.detail_sliders.values():
            self.assertTrue(spin.accessibleName())

    def test_live_params_carry_the_slider_values(self):
        dialog, _ = self._dialog()
        dialog.detail_sliders[("face", "nose")].setValue(0.6)
        dialog.detail_sliders[("body", "thigh")].setValue(0.35)
        params = dialog._live_params()
        self.assertEqual(params["face"]["nose"], 0.6)
        self.assertEqual(params["body"]["thigh"], 0.35)
        self.assertEqual(params["face"]["eye"], 0.0)

    def test_saved_sliders_come_back_when_the_profile_is_reopened(self):
        dialog, store = self._dialog()
        dialog.detail_sliders[("face", "nose")].setValue(0.7)
        dialog.detail_sliders[("body", "chest")].setValue(0.4)
        dialog.outfit.setCurrentIndex(dialog.outfit.findData("none"))
        dialog._save_appearance()
        profile_id = dialog._profile_id()
        saved = store.load(profile_id)
        self.assertEqual(saved.face_details, {"nose": 0.7})
        self.assertEqual(saved.body_details, {"chest": 0.4})
        self.assertEqual(saved.outfit, "none")
        for spin in dialog.detail_sliders.values():
            spin.setValue(0.0)
        dialog._refresh_profile()
        self.assertEqual(dialog.detail_sliders[("face", "nose")].value(), 0.7)
        self.assertEqual(dialog.detail_sliders[("body", "chest")].value(), 0.4)


if __name__ == "__main__":
    unittest.main()
