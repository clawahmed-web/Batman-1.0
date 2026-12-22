"""The JarvisUI facade must preserve viseme generation and invalidation."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from ui import JarvisUI


class VisemeUiGenerationBridgeTests(unittest.TestCase):
    def setUp(self):
        self.hud = SimpleNamespace(
            push_visemes=Mock(),
            clear_visemes=Mock(),
        )
        self.ui = JarvisUI.__new__(JarvisUI)
        self.ui._win = SimpleNamespace(hud=self.hud)

    def test_push_preserves_generation(self):
        frames = [(0.8, 0.4, -0.2)]
        self.ui.push_visemes(frames, 0.02, 123.0, 17)
        self.hud.push_visemes.assert_called_once_with(frames, 0.02, 123.0, 17)

    def test_clear_forwards_generation(self):
        self.ui.clear_visemes(18)
        self.hud.clear_visemes.assert_called_once_with(18)

    def test_legacy_push_without_generation_remains_supported(self):
        frames = [(0.2, 0.1, 0.0)]
        self.ui.push_visemes(frames, 0.02, 124.0)
        self.hud.push_visemes.assert_called_once_with(frames, 0.02, 124.0, None)


if __name__ == "__main__":
    unittest.main()
