"""P205: explicit, local-only conversation export guards."""
import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ConversationExportTests(unittest.TestCase):
    def test_export_requires_explicit_file_picker_and_selection(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn("QFileDialog.getSaveFileName(", text)
        self.assertIn("session = self._selected_session()", text)
        self.assertIn("if not path:", text)

    def test_export_writes_utf8_and_does_not_send_transcript_to_a_provider(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('Path(path).write_text("\\n".join(lines), encoding="utf-8", newline="\\n")', text)
        self.assertIn("for message in session.messages:", text)
        export_body = text.split("def _export_selected(self):", 1)[1].split("def _delete_selected(self):", 1)[0]
        self.assertNotIn("self._service.respond", export_body)
        self.assertNotIn("requests.", export_body)

    def test_export_control_is_accessibly_named(self):
        text = source("app/gui/assistant_conversations.py")
        self.assertIn('self._export.setAccessibleName("Export selected conversation")', text)


if __name__ == "__main__":
    unittest.main()
