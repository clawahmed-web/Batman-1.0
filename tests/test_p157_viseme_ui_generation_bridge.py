"""The JarvisUI facade must preserve viseme generation and invalidation."""
import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
JARVIS_UI = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "JarvisUI"
)
METHODS = [
    node for node in JARVIS_UI.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    and node.name in {"push_visemes", "clear_visemes"}
]
module = ast.Module(body=METHODS, type_ignores=[])
namespace = {}
exec(compile(ast.fix_missing_locations(module), "ui_viseme_facade.py", "exec"),
     namespace)
Facade = type("Facade", (), {
    name: namespace[name] for name in ("push_visemes", "clear_visemes")
})


class VisemeUiGenerationBridgeTests(unittest.TestCase):
    def setUp(self):
        self.hud = SimpleNamespace(
            push_visemes=Mock(),
            clear_visemes=Mock(),
        )
        self.ui = Facade()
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
