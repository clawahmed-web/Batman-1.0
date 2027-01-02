"""The status board, on a screen, built from what the app actually knows.

core.status_board could say what the app, the assistants, the devices and the machine are doing,
and no screen showed it. SETUP > STATUS is that screen: the six sections, each with its own facts,
a section with no source named as missing rather than shown empty, and a summary that counts what
answered instead of pretending everything is fine.

Nothing here is estimated. A number on this screen came from the module that owns it.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from PyQt6.QtCore import Qt

from core import status_sources
from core.i18n import current as ui_language
from core.i18n import source_strings
from core.i18n import t

#: The words the board's own modules write in English, and the sentence each one becomes. A
#: section's reason that is not here is a technical message from the module that failed, and it is
#: shown as it came - translating a library's error would hide what went wrong.
KNOWN_SENTENCES = {
    "no source for this section": "status.no_source",
    "the source returned {type}, not a mapping": "status.not_a_mapping",
}

#: What a section's facts are called when they are shown. A name that is not here is shown as it
#: came from the module, so a new fact is visible instead of silently renamed.
FIELD_NAMES = {
    "count": "status.field.count",
    "active": "status.field.active",
    "model": "status.field.model",
    "provider": "status.field.provider",
    "url": "status.field.url",
    "used": "status.field.used",
    "total": "status.field.total",
}


def _sentence(key: str, fallback: str, **values) -> str:
    """The sentence for `key` when the table has it, and `fallback` when it does not."""
    if key in source_strings():
        return t(key, **values)
    return fallback

from gui.bidi import align_text_box


class StatusScreen(QDialog):
    """What the app, the assistants, the models and the machine are doing right now."""

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        if ui_language() == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setWindowTitle(t("status.title"))
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)

        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        self._summary.setAccessibleName(t("status.summary_accessible"))
        layout.addWidget(self._summary)

        self._body = QPlainTextEdit()
        align_text_box(self._body)
        self._body.setReadOnly(True)
        self._body.setAccessibleName(t("status.sections_accessible"))
        self._body.setAccessibleDescription(t("status.sections_description"))
        self._body.setMinimumHeight(260)
        layout.addWidget(self._body)

        refresh = QPushButton(t("status.refresh"))
        refresh.setAccessibleName(t("status.refresh_accessible"))
        refresh.clicked.connect(self.refresh)
        layout.addWidget(refresh)

        close_btn = QPushButton(t("status.close"))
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
        body = collected["board"]
        self._summary.setText(self._summary_sentence(body))
        lines = []
        for name, section in (body.get("sections") or {}).items():
            title = _sentence(f"status.section.{name}", name.upper())
            state = section.get("status", "")
            word = _sentence(f"status.state.{state}", state) if state else ""
            lines.append(f"{title} — {word}")
            reason = section.get("reason")
            if reason:
                lines.append("  " + self._reason_sentence(reason))
            for key, value in (section.get("data") or {}).items():
                label = _sentence(FIELD_NAMES.get(key, ""), key) if key in FIELD_NAMES else key
                lines.append(f"  {label}: {value}")
            lines.append("")
        self._body.setPlainText("\n".join(lines).strip())
        return {"ok": True, "summary": self._summary_sentence(body)}

    def _summary_sentence(self, body: dict) -> str:
        """How many sections answered, in the interface language, from the board's own counts."""
        reported = len(body.get("reported") or [])
        total = body.get("total") or 0
        unknown = body.get("unknown") or []
        if not unknown:
            return _sentence("status.summary_all", f"All {total} sections reported.", total=total)
        names = ", ".join(_sentence(f"status.section.{name}", name) for name in unknown)
        return _sentence("status.summary_some",
                         f"{reported} of {total} sections reported; unknown: {names}.",
                         reported=reported, total=total, unknown=names)

    def _reason_sentence(self, reason: str) -> str:
        """A reason a person can read: the board's own sentence, or the module's message as it is."""
        if reason in KNOWN_SENTENCES:
            return _sentence(KNOWN_SENTENCES[reason], reason)
        if reason.startswith("the source returned ") and reason.endswith(", not a mapping"):
            kind = reason[len("the source returned "):-len(", not a mapping")]
            return _sentence("status.not_a_mapping",
                             reason, type=kind)
        return reason
