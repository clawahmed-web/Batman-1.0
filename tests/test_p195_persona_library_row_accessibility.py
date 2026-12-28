"""P195: Persona Library list rows and operation status remain accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DIALOG = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "PersonaLibraryDialog"
)


def method(name):
    return next(
        node for node in DIALOG.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PersonaLibraryRowAccessibilityTests(unittest.TestCase):
    def test_saved_persona_rows_publish_name_and_safe_summary_metadata(self):
        refresh = ast.unparse(method("_refresh_list"))
        self.assertIn("AccessibleTextRole", refresh)
        self.assertIn("AccessibleDescriptionRole", refresh)
        self.assertIn("persona.name", refresh)
        self.assertIn("persona.description", refresh)
        self.assertIn("persona.source_preset_id", refresh)
        self.assertIn("does not change the assistant avatar", refresh)
        self.assertNotIn("persona.instructions", refresh)

    def test_status_helper_updates_both_visible_text_and_accessible_description(self):
        helper = ast.unparse(method("_set_status"))
        self.assertIn("self.status_label.setText(text)", helper)
        self.assertIn("self.status_label.setAccessibleDescription(description or text)", helper)

    def test_status_label_updates_are_centralized(self):
        source = ast.unparse(DIALOG)
        self.assertEqual(source.count("self.status_label.setText("), 1)
        self.assertIn("def _set_status", source)

    def test_persona_load_and_selection_status_uses_accessible_helper(self):
        load = ast.unparse(method("_load_selected"))
        self.assertIn("self._set_status", load)
        self.assertIn("SAVED", load)
        self.assertIn("self._refresh_linked_assistant_controls()", load)

    def test_import_save_delete_and_detach_outcomes_use_accessible_helper(self):
        for name in ("_import_builtin_preset", "_save_persona",
                     "_delete_persona", "_detach_linked_assistants", "_new_persona"):
            with self.subTest(method=name):
                source = ast.unparse(method(name))
                self.assertIn("self._set_status", source)

    def test_status_helper_does_not_expose_persona_instruction_payloads(self):
        helper = ast.unparse(method("_set_status"))
        self.assertNotIn("instructions", helper)
        self.assertNotIn("persona.", helper)


if __name__ == "__main__":
    unittest.main()
