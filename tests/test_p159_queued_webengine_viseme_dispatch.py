"""P159 contract tests for GUI-thread dispatch of WebEngine viseme updates."""
import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MAIN_WINDOW = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
)
METHOD_NAMES = {
    "push_visemes", "_push_visemes_on_ui_thread",
    "clear_visemes", "_clear_visemes_on_ui_thread",
}
METHODS = [
    node for node in MAIN_WINDOW.body
    if isinstance(node, ast.FunctionDef) and node.name in METHOD_NAMES
]
namespace = {}
exec(compile(ast.fix_missing_locations(
    ast.Module(body=METHODS, type_ignores=[])
), "main_window_viseme_methods.py", "exec"), namespace)
WindowMethods = type("WindowMethods", (), {
    name: namespace[name] for name in METHOD_NAMES
})


class FakeSignal:
    def __init__(self):
        self.slot = None
        self.emitted = []

    def connect(self, slot):
        self.slot = slot

    def emit(self, *args):
        self.emitted.append(args)
        if self.slot:
            self.slot(*args)


class QueuedWebEngineVisemeDispatchTests(unittest.TestCase):
    def setUp(self):
        self.window = WindowMethods()
        self.window._viseme_push_sig = FakeSignal()
        self.window._viseme_clear_sig = FakeSignal()
        self.window._viseme_push_sig.connect(self.window._push_visemes_on_ui_thread)
        self.window._viseme_clear_sig.connect(self.window._clear_visemes_on_ui_thread)
        self.window.hud = SimpleNamespace(
            push_visemes=Mock(), clear_visemes=Mock()
        )
        self.window._avatar_hud_widget = SimpleNamespace(
            push_visemes=Mock(), clear_visemes=Mock()
        )

    def test_push_queues_payload_and_fans_out_on_receiver(self):
        frames = [(0.7, 0.6, -0.2)]
        self.window.push_visemes(frames, 0.02, 123.0, 41)
        self.assertEqual(self.window._viseme_push_sig.emitted,
                         [(frames, 0.02, 123.0, 41)])
        self.window.hud.push_visemes.assert_called_once_with(frames, 0.02, 123.0, 41)
        self.window._avatar_hud_widget.push_visemes.assert_called_once_with(
            frames, 0.02, 123.0, 41
        )

    def test_clear_queues_generation_and_clears_both_renderers(self):
        self.window.clear_visemes(42)
        self.assertEqual(self.window._viseme_clear_sig.emitted, [(42,)])
        self.window.hud.clear_visemes.assert_called_once_with(42)
        self.window._avatar_hud_widget.clear_visemes.assert_called_once_with(42)

    def test_push_without_avatar_still_updates_classic_hud(self):
        self.window._avatar_hud_widget = None
        frames = [(0.3, 0.2, 0.0)]
        self.window.push_visemes(frames, 0.02, 124.0, 43)
        self.window.hud.push_visemes.assert_called_once_with(frames, 0.02, 124.0, 43)

    def test_source_connects_signals_to_gui_thread_receivers(self):
        signal_names = {
            node.targets[0].id
            for node in ast.walk(TREE)
            if isinstance(node, ast.Assign)
            and isinstance(node.value, ast.Call)
            and (
                (isinstance(node.value.func, ast.Name) and node.value.func.id == "pyqtSignal")
                or (isinstance(node.value.func, ast.Attribute) and node.value.func.attr == "pyqtSignal")
            )
            and node.targets and isinstance(node.targets[0], ast.Name)
        }
        self.assertTrue({"_viseme_push_sig", "_viseme_clear_sig"} <= signal_names)
        connected = {
            node.args[0].attr
            for node in ast.walk(MAIN_WINDOW)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "connect"
            and node.args and isinstance(node.args[0], ast.Attribute)
        }
        self.assertTrue({
            "_push_visemes_on_ui_thread", "_clear_visemes_on_ui_thread"
        } <= connected)


if __name__ == "__main__":
    unittest.main()
