"""A note in a dialog shows every word it has, or it is a screen that looks broken.

The create-assistant dialog is a fixed 440 wide and carries a four-line explanation. Qt measured
that note before it knew the width, so it asked for one line's height and drew the rest outside
itself: the dialog on screen ended at "...after reviewing their stored", with "data." cut off. The
same thing happens to any word-wrapped label built that way, so the measuring is a helper of its
own and these tests hold it to the two things that matter - the height it sets is the height the
words need, and the dialog that uses it no longer clips.
"""
from __future__ import annotations

import importlib.util
import unittest

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; dialog-note-fit installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


LONG = ("Create a separate identity, persona and memory. The new assistant appears in the "
        "selector and task panel after restart. Custom profiles can be removed later from the "
        "assistant selector after reviewing their stored data.")


class TheHelperTests(unittest.TestCase):
    """fit_wrapped_text measures the words, not one line of them."""

    @NEEDS_QT
    def test_a_long_note_is_given_more_than_one_line_of_height(self):
        qt_app()
        from PyQt6.QtWidgets import QLabel

        from gui.dialog_theme import fit_wrapped_text

        label = fit_wrapped_text(QLabel(LONG), 404)
        one_line = label.fontMetrics().height()
        self.assertGreater(label.minimumHeight(), one_line,
                           "a four-line note was given a single line's height")

    @NEEDS_QT
    def test_the_height_it_sets_is_the_height_the_words_need(self):
        qt_app()
        from PyQt6.QtCore import QRect, Qt
        from PyQt6.QtWidgets import QLabel

        from gui.dialog_theme import fit_wrapped_text

        label = QLabel(LONG)
        needed = label.fontMetrics().boundingRect(
            QRect(0, 0, 404, 100_000), Qt.TextFlag.TextWordWrap, LONG).height()
        fit_wrapped_text(label, 404)
        self.assertGreaterEqual(label.minimumHeight(), needed)

    @NEEDS_QT
    def test_a_short_note_stays_short(self):
        qt_app()
        from PyQt6.QtWidgets import QLabel

        from gui.dialog_theme import fit_wrapped_text

        short = fit_wrapped_text(QLabel("Saved."), 404)
        long_note = fit_wrapped_text(QLabel(LONG), 404)
        self.assertLess(short.minimumHeight(), long_note.minimumHeight())

    @NEEDS_QT
    def test_the_label_keeps_its_own_text(self):
        qt_app()
        from PyQt6.QtWidgets import QLabel

        from gui.dialog_theme import fit_wrapped_text

        label = fit_wrapped_text(QLabel(LONG), 404)
        self.assertEqual(label.text(), LONG)
        self.assertTrue(label.wordWrap())


class TheCreateAssistantDialogTests(unittest.TestCase):
    """The dialog that had the cut-off line now shows all of it."""

    @NEEDS_QT
    def test_the_note_is_tall_enough_for_its_own_words(self):
        qt_app()
        from gui.overlays import CreateProfileDialog

        from PyQt6.QtWidgets import QLabel

        dialog = CreateProfileDialog()
        dialog.show()
        try:
            notes = [w for w in dialog.findChildren(QLabel) if LONG[:30] in (w.text() or "")]
            self.assertEqual(len(notes), 1, "the dialog's explanation was not found")
            note = notes[0]
            # The offscreen platform lets the layout settle at any height it likes, so the
            # measurement that matters is the floor the label refuses to go below: without it the
            # dialog's minimum height came out 487 instead of 540, and the window manager honoured
            # that - which is exactly how the last line ended up outside the dialog.
            self.assertGreaterEqual(
                note.minimumHeight(), note.heightForWidth(note.width()),
                "the explanation can be squeezed below its own words - its last line is cut off")
        finally:
            dialog.close()

    @NEEDS_QT
    def test_the_dialog_still_creates_an_assistant(self):
        qt_app()
        from gui.overlays import CreateProfileDialog

        dialog = CreateProfileDialog()
        dialog.id_input.setText("scout")
        dialog.name_input.setText("SCOUT")
        dialog.show()
        try:
            self.assertEqual(dialog.values()[0], "scout")
            self.assertEqual(dialog.values()[1], "SCOUT")
        finally:
            dialog.close()
