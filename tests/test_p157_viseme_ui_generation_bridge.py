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
    and node.name in {"push_visemes", "_push_visemes_on_ui_thread", "clear_visemes", "_clear_visemes_on_ui_thread"}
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
        self.window = SimpleNamespace(
            push_visemes=Mock(),
            clear_visemes=Mock(),
        )
        self.ui = Facade()
        self.ui._win = self.window

    def test_push_routes_through_window_and_preserves_generation(self):
        frames = [(0.8, 0.4, -0.2)]
        self.ui.push_visemes(frames, 0.02, 123.0, 17)
        self.window.push_visemes.assert_called_once_with(frames, 0.02, 123.0, 17)

    def test_clear_routes_through_window(self):
        self.ui.clear_visemes(18)
        self.window.clear_visemes.assert_called_once_with(18)

    def test_legacy_push_without_generation_remains_supported(self):
        frames = [(0.2, 0.1, 0.0)]
        self.ui.push_visemes(frames, 0.02, 124.0)
        self.window.push_visemes.assert_called_once_with(frames, 0.02, 124.0, None)



WINDOW_SOURCE = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
WINDOW_TREE = ast.parse(WINDOW_SOURCE)
MAIN_WINDOW = next(
    node for node in WINDOW_TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
)
WINDOW_METHODS = [
    node for node in MAIN_WINDOW.body
    if isinstance(node, ast.FunctionDef)
    and node.name in {"push_visemes", "_push_visemes_on_ui_thread", "clear_visemes", "_clear_visemes_on_ui_thread"}
]
window_namespace = {}
exec(compile(ast.fix_missing_locations(
    ast.Module(body=WINDOW_METHODS, type_ignores=[])
), "main_window_viseme_methods.py", "exec"), window_namespace)
WindowFacade = type("WindowFacade", (), {
    name: window_namespace[name] for name in ("push_visemes", "_push_visemes_on_ui_thread", "clear_visemes", "_clear_visemes_on_ui_thread")
})


class ImmediateSignal:
    def __init__(self, slot):
        self.slot = slot

    def emit(self, *args):
        self.slot(*args)


class FullBodyVrMVisemeRoutingTests(unittest.TestCase):
    def setUp(self):
        self.hud = SimpleNamespace(
            push_visemes=Mock(),
            clear_visemes=Mock(),
        )
        self.avatar_widget = SimpleNamespace(
            push_visemes=Mock(),
            clear_visemes=Mock(),
        )
        self.window = WindowFacade()
        self.window.hud = self.hud
        self.window._avatar_hud_widget = self.avatar_widget
        self.window._viseme_push_sig = ImmediateSignal(self.window._push_visemes_on_ui_thread)
        self.window._viseme_clear_sig = ImmediateSignal(self.window._clear_visemes_on_ui_thread)

    def test_main_window_fans_frames_out_to_classic_hud_and_vrm(self):
        frames = [(0.9, 0.7, 0.1)]
        self.window.push_visemes(frames, 0.02, 200.0, 31)
        self.hud.push_visemes.assert_called_once_with(frames, 0.02, 200.0, 31)
        self.avatar_widget.push_visemes.assert_called_once_with(
            frames, 0.02, 200.0, 31
        )

    def test_main_window_invalidates_both_renderers(self):
        self.window.clear_visemes(32)
        self.hud.clear_visemes.assert_called_once_with(32)
        self.avatar_widget.clear_visemes.assert_called_once_with(32)


if __name__ == "__main__":
    unittest.main()
