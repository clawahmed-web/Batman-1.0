"""P177: plugin manager entries expose availability and toggle state to assistive tech."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "PluginManagerOverlay"
)


def method(name):
    return next(
        node for node in PANEL.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PluginManagerAccessibilityTests(unittest.TestCase):
    def test_panel_and_plugin_list_are_named(self):
        source = ast.unparse(PANEL)
        for label in ("Plugin manager", "Discovered plugins", "Close plugin manager"):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("enable or disable valid optional plugins", source.lower())

    def test_each_plugin_row_describes_builtin_broken_and_toggle_states(self):
        source = ast.unparse(method("_build_row"))
        for label in (
            "Plugin:", "Built-in plugin", "Unavailable plugin",
            "Enable or disable plugin",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("cannot be disabled here", source)
        self.assertIn("Plugin is unavailable:", source)

    def test_toggle_description_tracks_the_current_state_and_action(self):
        source = ast.unparse(method("_style_toggle"))
        self.assertIn("is currently", source)
        self.assertIn("disable", source)
        self.assertIn("enable", source)
        self.assertIn("setAccessibleDescription", source)

    def test_state_change_refreshes_the_spoken_toggle_description(self):
        source = ast.unparse(method("_toggle"))
        self.assertIn("self._style_toggle(btn, new_val, name)", source)


if __name__ == "__main__":
    unittest.main()
