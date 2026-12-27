"""P194: custom assistant creation exposes the active Persona source accurately."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DIALOG = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "CreateProfileDialog"
)


def method(name):
    return next(
        node for node in DIALOG.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


def nested_function(parent, name):
    return next(
        node for node in ast.walk(parent)
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PersonaSourceAccessibilityTests(unittest.TestCase):
    def test_source_status_helper_updates_visible_text_and_spoken_description(self):
        helper = method("_set_persona_source_status")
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
        dialog.persona_source_label = LabelStub()
        namespace["_set_persona_source_status"](
            dialog, "PERSONA SOURCE: SAVED LIBRARY · ROCKY",
            "Instructions were copied from saved Persona Rocky.",
        )
        self.assertIn("ROCKY", dialog.persona_source_label.text)
        self.assertIn("saved Persona Rocky", dialog.persona_source_label.description)

    def test_initial_dialog_state_explains_custom_persona_instructions(self):
        init = ast.unparse(method("__init__"))
        self.assertIn("_set_persona_source_status", init)
        self.assertIn("editable custom Persona instructions", init)

    def test_preset_selection_reports_the_preset_name_and_editable_copy_semantics(self):
        apply = ast.unparse(nested_function(method("__init__"), "apply_selected_preset"))
        self.assertIn("_set_persona_source_status", apply)
        self.assertIn("preset_name", apply)
        self.assertIn("remain editable custom text", apply)
        self.assertIn("not linked as a saved library reference", apply)

    def test_manual_edit_clears_saved_reference_and_announces_custom_source(self):
        source = ast.unparse(method("_mark_persona_custom"))
        self.assertIn("self.selected_persona_id = ''", source)
        self.assertIn("self.selected_persona_name = ''", source)
        self.assertIn("_set_persona_source_status", source)
        self.assertIn("No built-in preset or saved library reference", source)

    def test_saved_library_selection_retains_reference_and_announces_its_identity(self):
        source = ast.unparse(method("_open_persona_library"))
        self.assertIn("self.selected_persona_id = persona.id", source)
        self.assertIn("self.selected_persona_name = persona.name", source)
        self.assertIn("_set_persona_source_status", source)
        self.assertIn("persona.id", source)
        self.assertIn("remain editable", source)

    def test_text_change_reset_occurs_before_source_specific_selection_is_restored(self):
        apply = ast.unparse(nested_function(method("__init__"), "apply_selected_preset"))
        self.assertLess(apply.index("setPlainText"), apply.index("_set_persona_source_status"))
        library = ast.unparse(method("_open_persona_library"))
        self.assertLess(library.index("setPlainText"), library.index("_set_persona_source_status"))


if __name__ == "__main__":
    unittest.main()
