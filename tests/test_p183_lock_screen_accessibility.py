"""P183: lock-screen content and unlock controls expose accessible context."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "lock_screen.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
LOCK_SCREEN = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "LockScreen"
)


def method(name):
    return next(
        node for node in LOCK_SCREEN.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class LockScreenAccessibilityTests(unittest.TestCase):
    def test_screen_and_primary_content_have_accessible_names(self):
        for label in (
            "BATMAN security lock screen", "Application lock status",
            "Lock screen heading", "Lock screen visual", "Lock screen message",
        ):
            with self.subTest(label=label):
                self.assertIn(label, SOURCE)

    def test_licence_fallback_is_named_and_secret_entry_is_masked(self):
        for label in (
            "Unlock using licence key", "Licence key",
            "Submit licence key", "Licence key validation result",
        ):
            with self.subTest(label=label):
                self.assertIn(label, SOURCE)
        key_setup = ast.unparse(method("__init__"))
        self.assertIn("EchoMode.Password", key_setup)
        self.assertIn("Input is hidden while typing", key_setup)
        self.assertIn("Check the entered licence key", key_setup)

    def test_dynamic_lock_message_and_tone_are_exposed(self):
        on_show = ast.unparse(method("_on_show"))
        self.assertIn("setAccessibleDescription", on_show)
        self.assertIn("Status tone", on_show)
        self.assertIn("self._line.text()", on_show)

    def test_unlock_result_is_announced_without_changing_unlock_logic(self):
        attempt = ast.unparse(method("_try_key"))
        self.assertIn("unlock_with_licence", attempt)
        self.assertIn("setAccessibleDescription", attempt)
        self.assertIn("self._key_msg.show()", attempt)
        self.assertIn("self._key.clear()", attempt)


if __name__ == "__main__":
    unittest.main()
