"""P192: custom-painted HUD panel headings and codes are exposed semantically."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "widgets.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "HoloPanel"
)


def method(name):
    return next(
        node for node in PANEL.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class HoloPanelAccessibilityTests(unittest.TestCase):
    def test_initialization_publishes_the_painted_title_and_code(self):
        init = ast.unparse(method("__init__"))
        self.assertLess(init.index("self._title, self._code"), init.index("_refresh_accessibility_metadata"))
        self.assertIn("self._refresh_accessibility_metadata()", init)

    def test_metadata_helper_uses_heading_as_name_and_code_as_description(self):
        helper = method("_refresh_accessibility_metadata")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class AccessibleStub:
            def setAccessibleName(self, value):
                self.name = value

            def setAccessibleDescription(self, value):
                self.description = value

        namespace = {}
        exec(compile(module, "widgets.py", "exec"), namespace)
        panel = AccessibleStub()
        panel._title = "PERSONA LIBRARY"
        panel._code = "P-089"
        namespace["_refresh_accessibility_metadata"](panel)
        self.assertEqual(panel.name, "PERSONA LIBRARY")
        self.assertEqual(panel.description, "PERSONA LIBRARY Panel code: P-089.")

    def test_empty_title_and_code_have_nonempty_fallback_metadata(self):
        helper = method("_refresh_accessibility_metadata")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class AccessibleStub:
            def setAccessibleName(self, value):
                self.name = value

            def setAccessibleDescription(self, value):
                self.description = value

        namespace = {}
        exec(compile(module, "widgets.py", "exec"), namespace)
        panel = AccessibleStub()
        panel._title = " "
        panel._code = ""
        namespace["_refresh_accessibility_metadata"](panel)
        self.assertEqual(panel.name, "HUD panel")
        self.assertIn("No heading is set", panel.description)
        self.assertIn("No panel code is set", panel.description)

    def test_runtime_title_and_code_changes_refresh_accessibility_metadata(self):
        for name in ("set_title", "set_code"):
            with self.subTest(method=name):
                source = ast.unparse(method(name))
                self.assertIn("_refresh_accessibility_metadata()", source)
                self.assertIn("self.update()", source)

    def test_code_flash_and_custom_panel_body_remain_unchanged(self):
        code = ast.unparse(method("set_code"))
        self.assertIn("self._flash_code()", code)
        init = ast.unparse(method("__init__"))
        self.assertIn("self.body = QVBoxLayout(self)", init)
        self.assertIn("self.body.setContentsMargins", init)


if __name__ == "__main__":
    unittest.main()
