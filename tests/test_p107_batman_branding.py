import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BatmanBrandingTests(unittest.TestCase):
    def test_window_brand_is_independent_from_assistant_profile(self):
        source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('self.setWindowTitle(f"{APP_VERSION} — {_display}")', source)
        self.assertIn('self._title_lbl = QLabel("BATMAN")', source)
        self.assertIn('setObjectName("batmanProductBrand")', source)
        self.assertIn('self._sub_lbl = QLabel(f"{display}  ·  PERSONAL AI SYSTEM")', source)

    def test_app_version_is_batman(self):
        source = (ROOT / "app/gui/theme.py").read_text(encoding="utf-8")
        self.assertIn('APP_VERSION  = "BATMAN 1.0"', source)

    def test_jarvis_remains_an_assistant_profile_not_product_brand(self):
        source = (ROOT / "app/core/assistant_profiles.py").read_text(encoding="utf-8")
        self.assertIn("Profile('jarvis', 'JARVIS'", source)
        window = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertNotIn('self._title_lbl = QLabel(display)', window)


if __name__ == "__main__":
    unittest.main()
