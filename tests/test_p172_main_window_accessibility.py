"""P172: the main desktop navigation and command controls are accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MAIN_WINDOW = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
)


class MainWindowAccessibilityTests(unittest.TestCase):
    def test_primary_header_and_command_controls_have_accessible_names(self):
        required = (
            "Assistant for next startup", "Open assistant tasks",
            "Open permissions manager", "Message BATMAN", "Send message",
            "Mute or unmute microphone", "Interrupt assistant response",
        )
        for label in required:
            with self.subTest(label=label):
                self.assertIn(f'setAccessibleName("{label}")', SOURCE)

    def test_quick_drawer_actions_have_explicit_spoken_labels_and_purpose(self):
        method = next(
            node for node in MAIN_WINDOW.body
            if isinstance(node, ast.FunctionDef) and node.name == "_build_quick_drawer"
        )
        helper = next(
            node for node in ast.walk(method)
            if isinstance(node, ast.FunctionDef) and node.name == "_btn"
        )
        args = [arg.arg for arg in helper.args.args]
        self.assertIn("accessible_name", args)
        self.assertIn("description", args)
        labels = (
            "Open remote control", "Create desktop shortcut",
            "Toggle BATMAN auto-start", "Customize assistant",
            "Open audio devices", "Open memory settings",
            "Open plugin manager", "Open plugin settings", "Set unlock PIN",
        )
        for label in labels:
            with self.subTest(label=label):
                self.assertIn(label, SOURCE)

    def test_daily_controls_expose_stable_accessibility_metadata(self):
        labels = (
            "Toggle fullscreen", "Toggle compact interface", "Toggle wake word",
            "Manually wake or sleep assistant", "Toggle push to talk",
            "Change HUD display style",
        )
        for label in labels:
            with self.subTest(label=label):
                self.assertIn(f'setAccessibleName("{label}")', SOURCE)

    def test_message_input_and_permission_controls_describe_effects_not_only_icons(self):
        self.assertIn("Enter a question or command for the currently active assistant", SOURCE)
        self.assertIn("Review and revoke assistant permissions", SOURCE)
        self.assertIn("Stop the active assistant's current speech or response", SOURCE)


if __name__ == "__main__":
    unittest.main()
