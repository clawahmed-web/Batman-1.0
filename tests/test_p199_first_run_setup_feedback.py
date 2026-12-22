"""P199: first-run setup validation feedback is accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
SETUP = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "SetupOverlay"
)


def method(name):
    return next(
        node for node in SETUP.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class FirstRunSetupFeedbackTests(unittest.TestCase):
    def test_validation_status_label_has_a_stable_accessible_name(self):
        init = ast.unparse(method("__init__"))
        self.assertIn('setAccessibleName("First-run setup validation status")', init)
        self.assertIn("No setup validation message", init)
        self.assertIn("self._status_label.setWordWrap(True)", init)

    def test_status_helper_updates_text_and_description(self):
        helper = method("_set_setup_status")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class LabelStub:
            def setText(self, value):
                self.text = value

            def setAccessibleDescription(self, value):
                self.description = value

        namespace = {}
        exec(compile(module, "overlays.py", "exec"), namespace)
        dialog = type("Dialog", (), {})()
        dialog._status_label = LabelStub()
        namespace["_set_setup_status"](dialog, "API KEY REQUIRED", "Enter a key or use a local model.")
        self.assertEqual(dialog._status_label.text, "API KEY REQUIRED")
        self.assertEqual(dialog._status_label.description, "Enter a key or use a local model.")

    def test_empty_key_reports_error_and_returns_focus_to_key_field(self):
        source = ast.unparse(method("_submit"))
        self.assertIn("if not key", source)
        self.assertIn("_set_setup_status", source)
        self.assertIn("self._key_input.setFocus()", source)
        self.assertLess(source.index("_set_setup_status"), source.index("self._key_input.setFocus()"))
        self.assertIn("local-model option", source)

    def test_valid_key_clears_validation_state_before_emitting_setup(self):
        source = ast.unparse(method("_submit"))
        self.assertIn("_set_setup_status('',", source)
        self.assertIn("self.done.emit(key, self._sel_os)", source)
        self.assertLess(source.index("_set_setup_status('',"), source.index("self.done.emit"))

    def test_local_model_path_remains_available_without_an_api_key(self):
        init = ast.unparse(method("__init__"))
        self.assertIn("self.done.emit('', self._sel_os)", init)
        self.assertIn("Continue without API key using a local model", init)

    def test_operating_system_selection_keeps_selected_state_spoken(self):
        source = ast.unparse(method("_sel"))
        self.assertIn("setAccessibleDescription", source)
        self.assertIn("Selected", source)
        self.assertIn("Not selected", source)


if __name__ == "__main__":
    unittest.main()
