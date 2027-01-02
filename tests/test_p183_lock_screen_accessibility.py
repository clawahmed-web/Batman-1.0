"""P183: lock-screen content and unlock controls expose accessible context."""
import ast
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
# This suite reads the sentence table as well as the source, and the workflow that runs it does
# not set PYTHONPATH - so the app is put on the path here rather than depending on the runner.
if str(ROOT / "app") not in sys.path:
    sys.path.insert(0, str(ROOT / "app"))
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
        # The sentences moved into the sentence table when the screen was translated, so this
        # asks the two questions that still matter: the key exists, and the screen uses it.
        from core.i18n import source_strings

        strings = source_strings()
        for key in ("ui.lock.window_title", "ui.lock.status_accessible",
                    "ui.lock.heading_accessible", "ui.lock.visual_accessible",
                    "ui.lock.message_accessible"):
            with self.subTest(key=key):
                self.assertIn(key, strings)
                self.assertIn(f"setAccessibleName(t('{key}'))", ast.unparse(TREE))

    def test_licence_fallback_is_named_and_secret_entry_is_masked(self):
        from core.i18n import source_strings

        strings = source_strings()
        for key in ("ui.lock.other_way_accessible", "ui.lock.key_accessible",
                    "ui.lock.submit_accessible", "ui.lock.result_accessible"):
            with self.subTest(key=key):
                self.assertIn(key, strings)
                self.assertIn(f"setAccessibleName(t('{key}'))", ast.unparse(TREE))
        key_setup = ast.unparse(method("__init__"))
        self.assertIn("EchoMode.Password", key_setup)
        self.assertIn("setAccessibleDescription(t('ui.lock.key_description'))", key_setup)
        self.assertIn("Input is hidden while typing", strings["ui.lock.key_description"])


if __name__ == "__main__":
    unittest.main()
