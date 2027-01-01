"""Reading a log file back and naming every line that still carries what it must not.

The rule is in `core.log_guard`: a prompt, a conversation, a memory, a password or a key never
reaches a log, a crash report or analytics. The module can prove it two ways - it cleans every
record on the way out, and `verify` reads a file back and names the lines that are still dirty.

The cleaning was reachable; the proof was not. This screen runs the proof on a file the person
chooses and answers in one of three ways: the file is clean, the file has lines that carry
something they should not, or the file could not be read. It never shows the secret itself - the
checker reports a line number and what kind of thing was found, and the screen prints exactly that.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QVBoxLayout)

from core import log_guard


class LogCheckScreen(QDialog):
    """Point at a log file and see whether anything got into it that should not have."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("CHECK A LOG FILE")
        self.setMinimumWidth(620)

        layout = QVBoxLayout(self)

        head = QLabel("Every log line the app writes goes through a cleaner first: a prompt, a "
                      "conversation, a memory, a password or a key is not written, and a secret "
                      "shape in any other field is replaced by what kind of thing it was. This "
                      "reads a log file back and names the lines that are still dirty - it shows "
                      "the line number and the kind, never the value.")
        head.setWordWrap(True)
        layout.addWidget(head)

        row = QHBoxLayout()
        self._choose = QPushButton("CHOOSE A LOG FILE...")
        self._choose.setAccessibleName("Choose a log file to check")
        self._choose.clicked.connect(self._choose_file)
        row.addWidget(self._choose)
        layout.addLayout(row)

        self._verdict = QLabel("")
        self._verdict.setWordWrap(True)
        self._verdict.setAccessibleName("Whether the log is clean")
        layout.addWidget(self._verdict)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMinimumHeight(180)
        self._detail.setAccessibleName("The lines that are still dirty")
        layout.addWidget(self._detail)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _choose_file(self) -> dict:
        name, _ = QFileDialog.getOpenFileName(self, "Which log file?", str(Path.home()),
                                              "Logs (*.log *.jsonl *.json *.txt);;All files (*)")
        if not name:
            return {"ok": False, "cancelled": True}
        return self.check(name)

    def check(self, path) -> dict:
        """Run the checker and say which of the three answers this is."""
        try:
            problems = log_guard.verify(path)
        except log_guard.LogGuardError as exc:
            self._verdict.setText(f"Cannot check: {exc}")
            self._detail.clear()
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._verdict.setText(f"Cannot check: {exc}")
            self._detail.clear()
            return {"ok": False, "error": str(exc)}

        if not problems:
            self._verdict.setText("Clean: every line went through the cleaner, and nothing in it "
                                  "carries a prompt, a conversation, a password or a key.")
            self._detail.clear()
            return {"ok": True, "problems": []}

        self._verdict.setText(f"{len(problems)} line(s) still carry something they should not.")
        self._detail.setPlainText("\n".join(
            f"line {item['line']}: {item['why']}" for item in problems))
        return {"ok": False, "problems": problems}

    def verdict(self) -> str:
        return self._verdict.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
