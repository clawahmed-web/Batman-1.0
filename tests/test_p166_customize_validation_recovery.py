import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CustomizeValidationRecoveryTests(unittest.TestCase):
    def test_overlay_stays_open_when_synchronous_save_slot_rejects_profile(self):
        source = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        start = source.index("    def _save(self):", source.index("class CustomizeOverlay"))
        end = source.index("\n\nclass PluginManagerOverlay", start)
        method = source[start:end]
        self.assertIn("self._save_error = False", method)
        self.assertIn("self.saved.emit(", method)
        self.assertIn("if not self._save_error:", method)
        self.assertLess(method.index("self.saved.emit("), method.index("if not self._save_error:"))
        self.assertIn("self.hide()", method)

    def test_window_marks_customize_overlay_on_profile_save_failure(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        start = source.index("    def _apply_name_update(")
        end = source.index("    def _centre_overlay(", start)
        method = source[start:end]
        self.assertIn('overlay = getattr(self, "_customize_overlay", None)', method)
        self.assertIn("overlay._save_error = True", method)
        self.assertLess(method.index("overlay._save_error = True"), method.index("QMessageBox.warning"))
        self.assertIn('QMessageBox.warning(self, "Assistant profile not saved", str(exc))', method)

    def test_successful_save_still_closes_customize_overlay(self):
        source = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        start = source.index("    def _save(self):", source.index("class CustomizeOverlay"))
        end = source.index("\n\nclass PluginManagerOverlay", start)
        method = source[start:end]
        self.assertIn("if not self._save_error:", method)
        self.assertGreater(method.index("self.hide()"), method.index("if not self._save_error:"))


if __name__ == "__main__":
    unittest.main()
