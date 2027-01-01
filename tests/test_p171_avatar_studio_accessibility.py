"""P171: Avatar Studio controls expose useful assistive-technology metadata."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DIALOG = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "AvatarCreatorDialog"
)
METHOD = next(
    node for node in DIALOG.body
    if isinstance(node, ast.FunctionDef)
    and node.name == "_apply_accessibility_metadata"
)
MODULE = ast.Module(body=[METHOD], type_ignores=[])
ast.fix_missing_locations(MODULE)
NAMESPACE = {}
exec(compile(MODULE, "avatar_creator.py", "exec"), NAMESPACE)


class AccessibleStub:
    def setAccessibleName(self, value):
        self.name = value

    def setAccessibleDescription(self, value):
        self.description = value


class AvatarStudioAccessibilityTests(unittest.TestCase):
    def test_every_avatar_studio_control_gets_a_name_and_description(self):
        names = (
            "profile", "expression", "body_shape", "face_shape", "hair_style",
            "outfit", "height_scale", "shoulder_scale", "waist_scale",
            "musculature", "hair_color", "eye_color", "skin_color",
            "outfit_color", "save_appearance_button", "install_button",
            "open_button", "import_button", "export_button", "delete_button",
            "preview_button",
            "use_button", "model_status", "status", "progress",
            "view_face_button", "view_upper_button", "view_full_button",
            "reset_appearance_button", "copy_target", "copy_appearance_button",
            "profile_state",
        )
        dialog = SimpleNamespace(**{name: AccessibleStub() for name in names})
        NAMESPACE["_apply_accessibility_metadata"](dialog)
        for name in names:
            with self.subTest(control=name):
                widget = getattr(dialog, name)
                self.assertTrue(widget.name)
                self.assertTrue(widget.description)

    def test_profile_scoped_and_local_only_actions_are_described(self):
        self.assertIn("only for the selected assistant profile", SOURCE)
        self.assertIn("locally installed avatar creator", SOURCE)
        self.assertIn("selected assistant's saved full-body avatar", SOURCE)

    def test_avatar_studio_metadata_is_applied_before_initial_refresh(self):
        source = SOURCE
        call = source.index("self._apply_accessibility_metadata()")
        refresh = source.index("self._refresh()", call)
        self.assertLess(call, refresh)


if __name__ == "__main__":
    unittest.main()
