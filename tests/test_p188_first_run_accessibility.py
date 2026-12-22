"""P188: first-run setup controls expose meaningful accessibility metadata."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
SETUP = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "SetupOverlay")
INIT = next(node for node in SETUP.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
SELECT = next(node for node in SETUP.body if isinstance(node, ast.FunctionDef) and node.name == "_sel")


class FirstRunAccessibilityTests(unittest.TestCase):
    def test_setup_surface_and_credential_path_are_named(self):
        self.assertIn('self.setAccessibleName("BATMAN first-run setup")', SOURCE)
        self.assertIn('self._key_input.setAccessibleName("Gemini API key")', SOURCE)
        self.assertIn("The value is hidden while typing", SOURCE)
        self.assertIn("Leave this empty to use the local-model option", SOURCE)

    def test_both_setup_completion_paths_have_explicit_names(self):
        self.assertIn('init_btn.setAccessibleName("Initialize BATMAN")', SOURCE)
        self.assertIn('local_btn.setAccessibleName("Continue without API key using a local model")', SOURCE)
        self.assertIn('self.done.emit("", self._sel_os)', SOURCE)

    def test_operating_system_choices_are_named_and_expose_selected_state(self):
        init_source = ast.get_source_segment(SOURCE, INIT)
        select_source = ast.get_source_segment(SOURCE, SELECT)
        self.assertIn("btn.setAccessibleName", init_source)
        self.assertIn("btn.setCheckable(True)", init_source)
        self.assertIn("self._sel(detected)", init_source)
        self.assertIn("btn.setChecked(k == key)", select_source)
        self.assertIn("Selected", select_source)
        self.assertIn("Not selected", select_source)

    def test_first_run_copy_uses_batman_product_identity(self):
        self.assertIn("Configure BATMAN before first boot.", SOURCE)
        self.assertNotIn("Configure J.A.R.V.I.S. before first boot.", SOURCE)


if __name__ == "__main__":
    unittest.main()
