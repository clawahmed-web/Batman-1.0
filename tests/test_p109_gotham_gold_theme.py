import ast
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "app/gui/theme.py"

class GothamGoldThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = THEME.read_text(encoding="utf-8")
        ast.parse(cls.source)

    def test_default_palette_is_dark_gotham_with_signal_gold(self):
        expected = {
            "BG": "#050505", "PANEL": "#101010", "PANEL2": "#171717",
            "PRI": "#f2c14e", "PRI_DIM": "#a27a28", "PRI_GHO": "#30240a",
            "TEXT": "#f2e7c9", "WHITE": "#fff7df",
        }
        for key, value in expected.items():
            pattern = re.compile(rf"^    {key}\\s*=\\s*\\"{re.escape(value)}\\"$", re.MULTILINE)
            self.assertRegex(self.source, pattern, msg=f"Unexpected Gotham palette value for {key}")

    def test_default_ui_accent_is_derived_from_gotham_primary(self):
        self.assertIn('DEFAULT_UI_COLOR = _PALETTE_DEFAULTS["PRI"]', self.source)
        self.assertIn('"PRI", "PRI_DIM", "PRI_GHO"', self.source)

    def test_status_semantics_remain_independent_of_user_accent(self):
        self.assertIn('GREEN     = "#00e58a"', self.source)
        self.assertIn('RED       = "#ff3355"', self.source)
        self.assertIn('AMB       = "#ffb547"', self.source)
        self.assertIn("# Status colours remain independent", self.source)

    def test_user_selected_accent_remains_supported(self):
        self.assertIn("def apply_ui_accent(accent_hex: str) -> bool:", self.source)
        self.assertIn("acc_h, acc_s, _av = _hsv(accent_hex)", self.source)
        self.assertIn("dh   = acc_h - base_h", self.source)
        self.assertIn("return True", self.source)

if __name__ == "__main__":
    unittest.main()
