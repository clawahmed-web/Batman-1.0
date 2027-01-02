"""The rule about logs can be run, not just trusted: the screen checks a file and names the lines.

core.log_guard cleans every record and can verify a file back. Only the cleaning was reachable.
This screen runs the verification and answers with one of three things - clean, dirty with the line
numbers, or could not be read - and it never prints the secret it found: the checker reports a line
and a kind, and the screen prints that.

The tests hold the honesty of all three answers, and that the secret never appears in what the
screen shows.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import log_guard

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; log-check installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class CheckingALog(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.log_check_screen import LogCheckScreen
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.screen = LogCheckScreen()

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def write(self, lines) -> Path:
        path = self.folder / "batman.log"
        path.write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")
        return path

    def test_a_log_written_through_the_cleaner_is_reported_clean(self):
        logger = log_guard.Logger()
        logger.write("turn", prompt="what is my password", answer="hello")
        path = self.folder / "clean.log"
        path.write_text("\n".join(record.line() for record in logger.written) + "\n",
                        encoding="utf-8")

        result = self.screen.check(path)

        self.assertTrue(result["ok"], result)
        self.assertIn("Clean", self.screen.verdict())

    def test_a_log_with_a_prompt_written_in_the_clear_is_named_by_line(self):
        path = self.write([{"event": "turn", "prompt": "my card number is 4111"}])

        result = self.screen.check(path)

        self.assertFalse(result["ok"])
        self.assertIn("1 line", self.screen.verdict())
        self.assertIn("line 1", self.screen.detail())

    def test_a_secret_shape_in_an_ordinary_field_is_found_too(self):
        path = self.write([{"event": "call", "url": "https://example.test/?api_key=abc123secret"}])

        result = self.screen.check(path)

        self.assertFalse(result["ok"])
        self.assertIn("carries a secret", self.screen.detail())

    def test_the_secret_itself_never_appears_in_what_the_screen_shows(self):
        secret = "sk-live-abcdefghijklmnopqrstuvwxyz"
        path = self.write([{"event": "call", "note": f"Authorization: Bearer {secret}"}])

        self.screen.check(path)

        shown = self.screen.verdict() + self.screen.detail()
        self.assertNotIn(secret, shown)
        self.assertTrue(shown.strip(), "the screen said nothing at all")

    def test_a_file_that_is_not_a_log_says_so_instead_of_passing(self):
        path = self.folder / "notes.txt"
        path.write_text("just some words\n", encoding="utf-8")

        result = self.screen.check(path)

        self.assertFalse(result["ok"])
        self.assertIn("not a log line", self.screen.detail())

    def test_a_path_that_is_not_there_is_an_answer_not_a_crash(self):
        result = self.screen.check(self.folder / "missing.log")

        self.assertFalse(result["ok"])
        self.assertIn("Cannot check", self.screen.verdict())


if __name__ == "__main__":
    unittest.main()
