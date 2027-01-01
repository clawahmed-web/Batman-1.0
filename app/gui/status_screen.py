"""The status board, on a screen, built from what the app actually knows.

core.status_board could say what the app, the assistants, the devices and the machine are doing,
and no screen showed it. SETUP > STATUS is that screen: the six sections, each with its own facts,
a section with no source named as missing rather than shown empty, and a summary that counts what
answered instead of pretending everything is fine.

Nothing here is estimated. A number on this screen came from the module that owns it.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from core import status_sources
from core.i18n import t


class StatusScreen(QDialog):
    """What the app, the assistants, the models and the machine are doing right now."""

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("status.title"))
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)

        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        self._summary.setAccessibleName("Status summary")
        layout.addWidget(self._summary)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName("Status sections")
        self._body.setAccessibleDescription(
            "Every section of the status board with the facts its own module reported, and the "
            "reason for any section that has no source.")
        self._body.setMinimumHeight(260)
        layout.addWidget(self._body)

        refresh = QPushButton(t("status.refresh"))
        refresh.setAccessibleName("Refresh the status board")
        refresh.clicked.connect(self.refresh)
        layout.addWidget(refresh)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self._collector = data
        self.refresh()

    def refresh(self) -> dict:
        """Read the board again and draw it. A collector that fails is said, not hidden."""
        try:
            collected = status_sources.read(self._collector)
        except Exception as exc:                        # noqa: BLE001 — the screen stays usable
            self._summary.setText(t("status.could_not_read"))
            self._body.setPlainText(str(exc))
            return {"ok": False, "error": str(exc)}
        self._summary.setText(collected["summary"])
        lines = []
        for name, section in (collected["board"].get("sections") or {}).items():
            lines.append(f"{name.upper()} — {section.get('status', '')}")
            if section.get("reason"):
                lines.append(f"  {section['reason']}")
            for key, value in (section.get("data") or {}).items():
                lines.append(f"  {key}: {value}")
            lines.append("")
        self._body.setPlainText("\n".join(lines).strip())
        return {"ok": True, "summary": collected["summary"]}
