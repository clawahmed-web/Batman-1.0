"""Checking an avatar file before trusting it: what it is, and everything wrong with it.

`core.avatar_export` writes a GLB and reads one back with `check_avatar`, which names what a rig
would miss - a bad magic, a truncated file, a mesh with no positions, a skin whose joints are not
nodes. Nothing in the interface could reach it, so a model could be imported and never checked.

This screen points the checker at a file the person chooses and answers with the file's shape and
the list of what is wrong, or the one line that says nothing is. It only reads.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QFileDialog, QLabel, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from core import avatar_export


class AvatarCheckScreen(QDialog):
    """An avatar file, checked, before anything is built on it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("CHECK AN AVATAR FILE")
        self.setMinimumWidth(640)

        layout = QVBoxLayout(self)

        head = QLabel("A glTF file opens in a viewer and still drives nothing: the rig is what makes "
                      "it an avatar. This reads the file back and names everything a rig would "
                      "miss - the magic, the lengths, the mesh, the joints. It changes nothing.")
        head.setWordWrap(True)
        layout.addWidget(head)

        self._choose = QPushButton("CHOOSE AN AVATAR FILE...")
        self._choose.setAccessibleName("Choose an avatar file to check")
        self._choose.setAccessibleDescription(
            "Read a .vrm or .glb file and list everything wrong with it. Nothing is changed.")
        self._choose.clicked.connect(self._choose_file)
        layout.addWidget(self._choose)

        self._verdict = QLabel("")
        self._verdict.setWordWrap(True)
        self._verdict.setAccessibleName("Whether the avatar file is usable")
        layout.addWidget(self._verdict)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMinimumHeight(200)
        self._detail.setAccessibleName("Everything wrong with the avatar file")
        layout.addWidget(self._detail)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _choose_file(self) -> dict:
        name, _ = QFileDialog.getOpenFileName(self, "Which avatar file?", str(Path.home()),
                                              "Avatars (*.vrm *.glb *.gltf);;All files (*)")
        if not name:
            return {"ok": False, "cancelled": True}
        return self.check(name)

    def check(self, path) -> dict:
        """Read one file and say what it is and what is wrong with it."""
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            self._verdict.setText(f"Cannot read that file: {exc}")
            self._detail.clear()
            return {"ok": False, "error": str(exc)}

        problems = avatar_export.check_avatar(data)
        size = len(data)
        if problems:
            self._verdict.setText(f"{size} bytes, and {len(problems)} thing(s) wrong - "
                                  f"do not build on it until they are answered.")
            self._detail.setPlainText("\n".join(f"- {problem}" for problem in problems))
            return {"ok": False, "problems": problems, "bytes": size}

        self._verdict.setText(f"{size} bytes, and nothing is wrong with it: the header, the lengths "
                              f"and the mesh all hold.")
        self._detail.clear()
        return {"ok": True, "problems": [], "bytes": size}

    def verdict(self) -> str:
        return self._verdict.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
