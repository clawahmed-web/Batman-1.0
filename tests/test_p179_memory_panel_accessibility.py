"""P179: saved memory viewer exposes profile-scoped facts and removal actions accessibly."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MEMORY = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MemoryOverlay"
)


def method(name):
    return next(
        node for node in MEMORY.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class MemoryPanelAccessibilityTests(unittest.TestCase):
    def test_panel_and_profile_header_are_named(self):
        source = ast.unparse(MEMORY)
        self.assertIn("Assistant memory viewer", source)
        self.assertIn("Memory for", source)
        self.assertIn("currently active assistant profile only", source)
        self.assertIn("Close assistant memory viewer", source)

    def test_privacy_storage_and_empty_state_are_exposed(self):
        source = ast.unparse(method("_rebuild"))
        self.assertIn("Memory storage and privacy summary", source)
        self.assertIn("No saved memory facts", source)
        self.assertIn("local storage location", source)
        self.assertIn("active assistant profile has no saved memory facts", source)

    def test_each_fact_exposes_value_category_date_and_scoped_remove_action(self):
        source = ast.unparse(method("_rebuild"))
        for label in (
            "Saved memory facts", "Saved fact:", "Saved memory value:",
            "Memory category and update date for",
            "Forget saved memory fact",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("Remove the saved fact", source)
        self.assertIn("for this assistant profile", source)

    def test_rebuild_uses_active_profile_and_forget_is_category_scoped(self):
        source = ast.unparse(method("_rebuild"))
        self.assertIn("profile = runtime_profile()", source)
        self.assertIn("memory_review_snapshot(profile.id)", source)
        self.assertIn("rows = snapshot['facts']", source)
        self.assertIn("sessions = snapshot['sessions']", source)
        forget = ast.unparse(method("_forget"))
        self.assertIn("delete_reviewed_memory_fact(profile_id, category, key, fingerprint)", forget)
        self.assertIn("QMessageBox.question", forget)


if __name__ == "__main__":
    unittest.main()
