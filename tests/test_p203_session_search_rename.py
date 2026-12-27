"""P203: conversation search and rename UI integration guards."""
import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ConversationSearchRenameTests(unittest.TestCase):
    def test_registry_exposes_profile_scoped_rename(self):
        text = source("app/core/assistant_sessions.py")
        tree = ast.parse(text)
        methods = {
            node.name for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        self.assertIn("rename", methods)
        self.assertIn('row["title"] = title', text)
        self.assertIn('row["profile_id"] != profile_id', text)

    def test_hub_search_filters_only_the_selected_profiles_sessions(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('self._search.setAccessibleName("Search conversations")', text)
        self.assertIn('query not in session.title.casefold()', text)
        self.assertIn('list_sessions(profile_id=profile_id)', text)

    def test_rename_updates_open_window_and_keeps_profile_scope(self):
        hub = source("app/gui/assistant_conversations.py")
        main = source("app/gui/window.py")
        self.assertIn("self._registry.rename(", hub)
        self.assertIn("on_rename=self._refresh_assistant_conversation_title", main)
        self.assertIn("window._heading.setText", main)

    def test_history_can_open_before_provider_is_configured(self):
        main = source("app/gui/window.py")
        dialog = source("app/gui/assistant_conversations.py")
        self.assertIn("service_factory=self._get_assistant_conversation_service", main)
        self.assertIn("if self._service is None:", dialog)
        self.assertIn("self._service = self._service_factory()", dialog)

    def test_search_and_rename_controls_have_accessible_names(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('setAccessibleName("Search conversations")', text)
        self.assertIn('setAccessibleName("Rename selected conversation")', text)


if __name__ == "__main__":
    unittest.main()
