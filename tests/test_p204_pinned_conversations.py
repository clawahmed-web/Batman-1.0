"""P204: pinned conversation controls and ordering guards."""
import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


class PinnedConversationTests(unittest.TestCase):
    def test_registry_pinning_is_validated_and_profile_scoped(self):
        text = source("app/core/assistant_sessions.py")
        tree = ast.parse(text)
        names = {
            node.name for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, ast.FunctionDef)
        }
        self.assertIn("set_pinned", names)
        self.assertIn('row["pinned"] = pinned', text)
        self.assertIn('row["profile_id"] != profile_id', text)

    def test_registry_sorts_pinned_conversations_before_recent_unpinned(self):
        text = source("app/core/assistant_sessions.py")
        self.assertIn('key=lambda item: (not item.pinned, -item.updated_at)', text)
        self.assertIn('pinned=bool(row.get("pinned", False))', text)

    def test_hub_has_accessible_pin_and_unpin_control(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('self._pin = QPushButton("PIN")', text)
        self.assertIn('self._pin.setAccessibleName(', text)
        self.assertIn("self._registry.set_pinned(", text)
        self.assertIn('pin_mark = "★ " if session.pinned else ""', text)


if __name__ == "__main__":
    unittest.main()
