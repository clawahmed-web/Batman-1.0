"""What a plugin is allowed to ask for, and whether a folder is one the app will load.

The matrix asks for a developer console and there was none: the capability vocabulary lived in
`core.capabilities`, the manifest rules lived in `core.plugin_sdk`, and a person writing a plugin
had to read both to find out why their folder was refused.

This screen shows the two things that answer that. Every capability, what it allows, and whether it
needs a person's approval before a plugin may use it. And a folder checker: point it at a plugin and
it says what the manifest is, or the first thing wrong with it, in the same words the loader would.

It reads. It never writes, and it never switches a plugin on - the folder is not changed by being
looked at, which is checked in the suite.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QVBoxLayout)

from core import capabilities, plugin_sdk


class DeveloperConsole(QDialog):
    """The capability vocabulary, and a checker for a plugin folder."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("DEVELOPER CONSOLE")
        self.setMinimumWidth(640)

        layout = QVBoxLayout(self)

        head = QLabel("What a plugin may ask for. A capability marked APPROVAL stops the plugin "
                      "until a person agrees to it, and a manifest that asks for one without "
                      "saying so is refused.")
        head.setWordWrap(True)
        layout.addWidget(head)

        self._capabilities = QPlainTextEdit()
        self._capabilities.setReadOnly(True)
        self._capabilities.setMinimumHeight(200)
        self._capabilities.setAccessibleName("Capabilities a plugin may ask for")
        layout.addWidget(self._capabilities)

        row = QHBoxLayout()
        self._check = QPushButton("CHECK A PLUGIN FOLDER...")
        self._check.setAccessibleName("Check a plugin folder")
        self._check.setAccessibleDescription(
            "Read a plugin folder's manifest and say what it is, or the first thing wrong with it. "
            "Nothing in the folder is changed.")
        self._check.clicked.connect(self._choose_and_check)
        row.addWidget(self._check)
        layout.addLayout(row)

        self._verdict = QPlainTextEdit()
        self._verdict.setReadOnly(True)
        self._verdict.setFixedHeight(120)
        self._verdict.setAccessibleName("What the folder check answered")
        layout.addWidget(self._verdict)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.list_capabilities()

    def list_capabilities(self) -> str:
        """Every capability, whether it needs approval, and the tools that declare it.

        The list is inverted from core.capabilities.TOOLS, so it answers the question a plugin
        author actually has: if I ask for this, who else asks for it, and does it stop me?
        """
        rows = []
        for capability in sorted(capabilities.CAPABILITIES):
            users = sorted(tool for tool, needs in capabilities.TOOLS.items()
                           if capability in needs)
            flag = "APPROVAL" if capability in capabilities.DANGEROUS else "plain"
            rows.append(f"{capability:<16} {flag:<9} {', '.join(users) or '(no tool declares it)'}")
        text = "\n".join(rows) if rows else "the capability list is empty"
        self._capabilities.setPlainText(text)
        return text

    def _choose_and_check(self) -> dict:
        folder = QFileDialog.getExistingDirectory(self, "Which plugin folder?")
        if not folder:
            return {"ok": False, "cancelled": True}
        return self.check(folder)

    def check(self, folder) -> dict:
        """Read one plugin folder and say what it is, or the first thing wrong with it."""
        path = Path(folder)
        try:
            manifest = plugin_sdk.validate(path)
        except plugin_sdk.PluginError as exc:
            self._verdict.setPlainText(f"Refused: {exc}")
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._verdict.setPlainText(f"Refused: {exc}")
            return {"ok": False, "error": str(exc)}
        lines = [f"OK  {manifest['name']} {manifest['version']}",
                 f"entry: {manifest['entry']}",
                 f"description: {manifest['description']}",
                 "capabilities: " + ", ".join(manifest.get("capabilities") or []),
                 f"approval required: {'yes' if manifest.get('approval') else 'no'}"]
        self._verdict.setPlainText("\n".join(lines))
        return {"ok": True, "manifest": manifest}

    def capabilities_text(self) -> str:
        return self._capabilities.toPlainText()

    def verdict(self) -> str:
        return self._verdict.toPlainText()
