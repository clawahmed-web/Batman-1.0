"""P181: generic plugin settings forms expose field-specific accessibility metadata."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "PluginSettingsOverlay"
)


def method(name):
    return next(
        node for node in PANEL.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PluginSettingsAccessibilityTests(unittest.TestCase):
    def test_panel_empty_state_scroll_and_primary_actions_are_named(self):
        source = ast.unparse(PANEL)
        for label in (
            "Plugin settings", "No configurable plugins",
            "Plugin settings sections", "Save all plugin settings",
            "Close plugin settings",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)

    def test_dynamic_sections_and_fields_use_declared_plugin_and_field_names(self):
        source = ast.unparse(method("_build_section"))
        self.assertIn("Plugin settings section:", source)
        self.assertIn("setting label:", source)
        self.assertIn("w.setAccessibleName", source)
        self.assertIn("field.get('description')", source)
        self.assertIn("password", source)
        self.assertIn("Input is masked", source)

    def test_toggle_state_and_action_status_are_announced(self):
        toggle = ast.unparse(method("_style_toggle"))
        self.assertIn("is currently", toggle)
        self.assertIn("turn it", toggle)
        build = ast.unparse(method("_build_section"))
        self.assertIn("Run", build)
        self.assertIn("Plugin status:", build)
        self.assertIn("configured validation action", build)

    def test_save_and_test_results_update_status_descriptions(self):
        save = ast.unparse(method("_save_all"))
        run = ast.unparse(method("_run_action"))
        done = ast.unparse(method("_on_test_done"))
        self.assertIn("were saved successfully", save)
        self.assertIn("is running", run)
        self.assertIn("test result:", done)


if __name__ == "__main__":
    unittest.main()
