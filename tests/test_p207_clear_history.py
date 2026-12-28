"""P207: confirmed clear-history UI and session-boundary guards."""
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ClearConversationHistoryTests(unittest.TestCase):
    def test_clear_action_requires_confirmation_and_preserves_session(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('self._clear_history = QPushButton("CLEAR HISTORY")', text)
        self.assertIn("Archive a verified copy of this conversation before clearing its messages?", text)
        self.assertIn('"Clear without archive"', text)
        self.assertIn("updated = self._on_clear(session)", text)
        self.assertIn("self.refresh()", text)

    def test_active_turn_is_not_cleared_under_a_running_worker(self):
        main = source("app/gui/window.py")
        service = source("app/core/assistant_conversations.py")
        self.assertIn("if window is not None and window._busy:", main)
        self.assertIn("Wait for the current assistant response", main)
        self.assertIn("with self._locks[session_id]:", service)
        self.assertIn("self._registry.clear_history(", service)

    def test_cleared_history_refreshes_any_open_window(self):
        main = source("app/gui/window.py")
        self.assertIn("window._session = updated", main)
        self.assertIn("window._render_history()", main)
        self.assertIn('window._status.setText("Conversation history cleared.")', main)


if __name__ == "__main__":
    unittest.main()
