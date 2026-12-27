"""P206: session capacity feedback and creation failure guards."""
import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


class SessionCapacityFeedbackTests(unittest.TestCase):
    def test_registry_exposes_thread_safe_capacity_metrics(self):
        text = source("app/core/assistant_sessions.py")
        tree = ast.parse(text)
        props = {
            node.name for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, ast.FunctionDef)
            if any(isinstance(dec, ast.Name) and dec.id == "property" for dec in node.decorator_list)
        }
        self.assertIn("capacity", props)
        self.assertIn("total_sessions", props)
        self.assertIn("with self._lock:", text)

    def test_hub_displays_usage_and_disables_new_at_capacity(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('self._capacity_status.setAccessibleName("Conversation storage capacity")', text)
        self.assertIn('self._registry.total_sessions}/{self._registry.capacity}', text)
        self.assertIn("self._new.setEnabled(", text)
        self.assertIn("self._registry.total_sessions < self._registry.capacity", text)
        self.assertIn("and not self._storage_blocked", text)

    def test_capacity_errors_are_shown_without_crashing_the_hub(self):
        text = source("app/gui/assistant_conversations.py")
        body = text.split("def _create(self):", 1)[1].split("def _open_selected", 1)[0]
        self.assertIn("except (KeyError, ValueError, RuntimeError) as exc:", body)
        self.assertIn('QMessageBox.warning(', body)
        self.assertIn("self.refresh()", body)


if __name__ == "__main__":
    unittest.main()
