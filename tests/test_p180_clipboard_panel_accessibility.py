"""P180: clipboard quick actions expose meaningful names and safe text-preview behavior."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "ClipboardPanel"
)


def method(name):
    return next(
        node for node in PANEL.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class ClipboardPanelAccessibilityTests(unittest.TestCase):
    def test_panel_header_preview_and_dismiss_action_are_named(self):
        source = ast.unparse(PANEL)
        for label in (
            "Clipboard quick actions", "Clipboard text detected",
            "Copied text preview", "Dismiss clipboard quick actions",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("without sending the copied text", source)

    def test_each_quick_action_explains_what_is_sent_to_the_assistant(self):
        source = ast.unparse(PANEL)
        # The implementation builds the four names from each visible label,
        # so assert the format contract rather than searching for rendered values.
        self.assertIn("label.title()", source)
        self.assertIn("copied text", source)
        self.assertIn("setAccessibleName", source)
        for detail in (
            "English translation", "concise summary",
            "ask for an explanation", "grammar and spelling corrections",
        ):
            with self.subTest(detail=detail):
                self.assertIn(detail, source)

    def test_trigger_keeps_existing_empty_text_guard_and_excerpt_limit(self):
        source = ast.unparse(method("_trigger"))
        self.assertIn("if self._clip_text", source)
        self.assertIn("self._clip_text[:800]", source)
        self.assertIn("self.action_requested.emit", source)

    def test_preview_remains_short_and_panel_auto_dismisses(self):
        show = ast.unparse(method("show_clipboard"))
        init = ast.unparse(method("__init__"))
        self.assertIn("text[:58]", show)
        self.assertIn("self._dismiss_timer.start(8000)", show)
        self.assertIn("self._dismiss_timer.setSingleShot(True)", init)


if __name__ == "__main__":
    unittest.main()
