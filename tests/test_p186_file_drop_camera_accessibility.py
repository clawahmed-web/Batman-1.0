"""P186: file drop and camera preview surfaces expose useful accessible state."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "widgets.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def cls(name):
    return next(
        node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name == name
    )


def method(name, owner):
    return next(
        node for node in owner.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class FileDropAndCameraAccessibilityTests(unittest.TestCase):
    def test_file_drop_target_has_instructions_and_selected_item_summary(self):
        zone = cls("FileDropZone")
        init = ast.unparse(method("__init__", zone))
        selected = ast.unparse(method("_set_file", zone))
        cleared = ast.unparse(method("clear_file", zone))
        self.assertIn("Attach a file or project folder", init)
        self.assertIn("File drop target", init)
        self.assertIn("Drop a file or folder here", init)
        self.assertIn("FocusPolicy.StrongFocus", init)
        keys = ast.unparse(method("keyPressEvent", zone))
        self.assertIn("Key_Return", keys)
        self.assertIn("Key_Enter", keys)
        self.assertIn("Key_Space", keys)
        self.assertIn("self._browse()", keys)
        self.assertIn("selected.name", selected)
        self.assertIn("self._folder_files", selected)
        self.assertIn("setAccessibleDescription", selected)
        self.assertIn("No file or folder selected", cleared)

    def test_drag_over_and_cancel_states_are_exposed(self):
        zone = cls("FileDropZone")
        enter = ast.unparse(method("dragEnterEvent", zone))
        leave = ast.unparse(method("dragLeaveEvent", zone))
        self.assertIn("A file is over the drop target", enter)
        self.assertIn("File drag cancelled", leave)

    def test_camera_preview_and_dismiss_control_are_named(self):
        preview = cls("_CameraPreview")
        source = ast.unparse(preview)
        for label in (
            "Camera capture preview", "Visual input preview heading",
            "Close camera capture preview", "Captured camera image",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("closes automatically after six seconds", source)

    def test_camera_frame_description_tracks_dimensions_without_copying_image_data(self):
        show = ast.unparse(method("show_frame", cls("_CameraPreview")))
        self.assertIn("px.width()", show)
        self.assertIn("px.height()", show)
        self.assertIn("setAccessibleDescription", show)
        self.assertNotIn("base64", show.lower())


if __name__ == "__main__":
    unittest.main()
