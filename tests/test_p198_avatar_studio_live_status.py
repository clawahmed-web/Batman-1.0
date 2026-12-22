"""P198: Avatar Studio operation and installation status stay accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DIALOG = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "AvatarCreatorDialog"
)


def method(name):
    return next(
        node for node in DIALOG.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class AvatarStudioLiveStatusTests(unittest.TestCase):
    def test_status_helper_updates_visible_text_and_accessible_description(self):
        helper = method("_set_accessible_status")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class LabelStub:
            def setText(self, value):
                self.text = value

            def setAccessibleDescription(self, value):
                self.description = value

        namespace = {}
        exec(compile(module, "avatar_creator.py", "exec"), namespace)
        label = LabelStub()
        namespace["_set_accessible_status"](label, "VRM imported successfully")
        self.assertEqual(label.text, "VRM imported successfully")
        self.assertEqual(label.description, "VRM imported successfully")
        namespace["_set_accessible_status"](label, "Saved", "The selected profile's appearance was saved.")
        self.assertEqual(label.description, "The selected profile's appearance was saved.")

    def test_operation_and_model_status_updates_are_centralized(self):
        source = ast.unparse(DIALOG)
        self.assertEqual(source.count("self.status.setText("), 0)
        self.assertEqual(source.count("self.model_status.setText("), 0)
        self.assertIn("_set_accessible_status(self.status", source)
        self.assertIn("_set_accessible_status(self.model_status", source)

    def test_initial_refresh_does_not_overwrite_an_existing_operation_result(self):
        source = ast.unparse(method("_refresh"))
        self.assertIn("if not self.status.text()", source)
        self.assertLess(source.index("if not self.status.text()"),
                        source.index("_set_accessible_status"))

    def test_indeterminate_and_determinate_install_progress_are_described(self):
        install = ast.unparse(method("_install_pack"))
        progress = ast.unparse(method("_on_progress"))
        self.assertIn("total download size is not available", install.lower())
        self.assertIn("percent complete", progress)
        self.assertIn("self.progress.value()", progress)

    def test_install_success_and_failure_update_accessible_status(self):
        installed = ast.unparse(method("_on_installed"))
        failed = ast.unparse(method("_on_failed"))
        self.assertIn("100 percent complete", installed)
        self.assertIn("_set_accessible_status(self.status", installed)
        self.assertIn("_set_accessible_status(self.status", failed)
        self.assertIn("Avatar creator installation failed", failed)

    def test_profile_scoped_vrm_metadata_uses_accessible_status_helper(self):
        refresh = ast.unparse(method("_refresh_profile"))
        self.assertIn("_set_accessible_status(self.model_status", refresh)
        self.assertIn("No full-body VRM imported", refresh)
        self.assertIn("meshes", refresh)

    def test_preview_import_and_appearance_outcomes_use_accessible_status(self):
        for name in ("_save_appearance", "_save_expression", "_open_creator",
                     "_import_vrm", "_preview_model"):
            with self.subTest(method=name):
                self.assertIn("_set_accessible_status(self.status", ast.unparse(method(name)))


if __name__ == "__main__":
    unittest.main()
