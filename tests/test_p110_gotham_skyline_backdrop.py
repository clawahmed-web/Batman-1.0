import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
LOOK = ROOT / "app/gui/look.py"
CONFIG = ROOT / "app/memory/config_manager.py"

class GothamSkylineBackdropTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.look = LOOK.read_text(encoding="utf-8")
        cls.config = CONFIG.read_text(encoding="utf-8")
        ast.parse(cls.look)
        ast.parse(cls.config)

    def test_gotham_is_the_fresh_install_default(self):
        self.assertIn('"backdrop": "gotham"', self.config)
        self.assertIn('("gotham", "grid", "hex", "stars", "plain")', self.config)

    def test_gotham_can_be_selected_in_appearance(self):
        self.assertIn('("gotham", "GOTHAM")', self.look)
        self.assertIn('seg("backdrop",', self.look)

    def test_renderer_draws_a_stable_city_silhouette(self):
        self.assertIn('elif kind == "gotham":', self.look)
        self.assertIn("random.Random(110)", self.look)
        self.assertIn("signal_center = QPointF", self.look)
        self.assertIn("Sparse lit windows", self.look)
        self.assertIn("Occasional antennae", self.look)

    def test_existing_backdrop_choices_remain_available(self):
        for option in ('"grid"', '"hex"', '"stars"', '"plain"'):
            self.assertIn(option, self.config)

if __name__ == "__main__":
    unittest.main()
