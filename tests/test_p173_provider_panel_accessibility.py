"""P173: provider configuration controls expose useful accessibility metadata."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "providers_panel.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "ProvidersOverlay"
)


def method(name):
    return next(
        node for node in PANEL.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )


class ProviderPanelAccessibilityTests(unittest.TestCase):
    def test_panel_and_primary_actions_have_accessible_names_and_descriptions(self):
        for value in (
            "Engine and providers settings", "Save and apply provider settings",
            "Close provider settings", "Provider configuration options",
            "Provider configuration summary",
        ):
            with self.subTest(value=value):
                self.assertIn(value, SOURCE)
        self.assertIn("Reconnect the conversation only if its active engine settings changed", SOURCE)

    def test_engine_mode_cards_expose_both_name_and_explanation(self):
        node = method("_mode_card")
        calls = [
            ast.unparse(n) for n in ast.walk(node)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        ]
        self.assertTrue(any(".setAccessibleName(" in call for call in calls))
        self.assertTrue(any(".setAccessibleDescription(" in call for call in calls))
        self.assertIn("body", ast.unparse(node))

    def test_dynamic_provider_fields_receive_field_specific_metadata(self):
        node = method("_fields_into")
        source = ast.unparse(node)
        self.assertIn("Provider setting:", source)
        self.assertIn("f.label", source)
        self.assertIn("w.setAccessibleDescription", source)
        self.assertIn("f.hint", source)
        self.assertIn("f.required", source)
        self.assertIn("w.lineEdit().setAccessibleName", source)
        self.assertIn("w.lineEdit().setAccessibleDescription", source)

    def test_provider_actions_and_status_are_contextual(self):
        node = method("_fields_into")
        source = ast.unparse(node)
        for value in (
            "Test {decl.get('label', pid)}",
            "Refresh {decl.get('label', pid)} models or voices",
            "Show advanced ",
            "Hide advanced ",
            "Install {decl.get('label', pid)} dependency",
            "Provider status: {decl.get('label', pid)}",
        ):
            with self.subTest(value=value):
                self.assertIn(value, source)

    def test_background_and_coding_provider_selectors_are_named(self):
        for value in (
            "Background requests provider",
            "Background requests provider priority",
            "Coding assistant provider",
        ):
            with self.subTest(value=value):
                self.assertIn(value, SOURCE)
        self.assertIn("Choose the language model used for document reading", SOURCE)
        self.assertIn("Choose the language model used to plan, write and repair", SOURCE)


if __name__ == "__main__":
    unittest.main()
