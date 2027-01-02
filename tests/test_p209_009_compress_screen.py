"""history_compress reaches a screen, and the screen never folds what it cannot keep.

The two things this suite protects: a short conversation is not folded for nothing, and the originals
are written to an archive before a summary exists.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import history_compress

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; compress-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def conversation(count):
    return [{"role": "user" if index % 2 == 0 else "assistant",
             "content": f"line {index} of the conversation"} for index in range(count)]


class ConversionTests(unittest.TestCase):
    """Pure: a stored message becomes a turn, and nothing is invented."""

    def test_messages_become_turns_with_their_speaker(self):
        turns = history_compress.turns_from_messages(conversation(3))
        self.assertEqual([turn.speaker for turn in turns], ["user", "assistant", "user"])
        self.assertEqual(turns[0].text, "line 0 of the conversation")

    def test_an_empty_message_is_not_a_turn(self):
        turns = history_compress.turns_from_messages([{"role": "user", "content": "  "},
                                                      {"role": "user", "content": "real"}])
        self.assertEqual(len(turns), 1)

    def test_no_facts_are_invented(self):
        turns = history_compress.turns_from_messages(conversation(2))
        self.assertEqual([turn.facts for turn in turns], [(), ()])


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    def screen(self, count, on_summary=None):
        from gui.compress_screen import CompressScreen

        qt_app()
        folder = Path(tempfile.mkdtemp())
        return CompressScreen(messages=conversation(count),
                              archive_path=folder / "archive.json",
                              on_summary=on_summary)

    def test_a_short_conversation_is_not_folded(self):
        screen = self.screen(4)
        self.assertIsNone(screen.fold())
        self.assertTrue(screen.headline())
        screen.close()

    def test_a_long_conversation_folds_and_archives_the_originals(self):
        saved = []
        screen = self.screen(24, on_summary=saved.append)
        summary = screen.fold()
        self.assertIsNotNone(summary)
        self.assertEqual(summary.original_count, 24)
        self.assertEqual(len(summary.kept), 10)
        self.assertTrue(Path(summary.archive).is_file())
        self.assertEqual(len(saved), 1)
        screen.close()

    def test_the_preview_says_what_would_change_before_it_does(self):
        screen = self.screen(24)
        self.assertIn("24", screen.headline())
        screen.close()


@NEEDS_QT
class ReachableTests(unittest.TestCase):
    def test_the_setup_drawer_offers_the_button(self):
        import inspect

        qt_app()
        from gui import window as window_module

        source = inspect.getsource(window_module.MainWindow._build_quick_drawer)
        self.assertIn("COMPRESS THIS CONVERSATION", source)
        self.assertIn("self._open_compress", source)

    def test_the_opener_builds_the_screen(self):
        from PyQt6.QtWidgets import QWidget
        from gui import window as window_module

        qt_app()

        class Log:
            def append_log(self, text):
                pass

        class Stub(QWidget):
            def __init__(self):
                super().__init__()
                self._log = Log()
                self._compress_screen = None
                self._assistant_session_registry = None

        stub = Stub()
        window_module.MainWindow._open_compress(stub)
        self.assertIsNotNone(stub._compress_screen)
        stub._compress_screen.close()
        stub.close()


if __name__ == "__main__":
    unittest.main()
