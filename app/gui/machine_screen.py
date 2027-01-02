"""What this machine can carry, and every feature that would be switched off, with its reason.

`core.lite_mode` could classify a machine and say why each feature goes off, and no screen showed
it - the matrix row stayed open for exactly that. SETUP > THIS MACHINE is that screen: the class,
the numbers it was decided from, the features that would go off with the reason for each, and the
honest line that the app does not enforce the decision yet.

Nothing here is estimated. The memory and the cores are read from the machine; the GPU is reported
as not known when nothing said otherwise, because a quiet "no GPU" would change the class.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextOption
from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from core import i18n, machine_spec
from core.i18n import lookup, t
from gui.bidi import isolate


#: The three classes, by key. A key built from a value is a key the word gate cannot check.
_GRADE_KEYS = {"lite": "machine.grade.lite", "standard": "machine.grade.standard",
               "full": "machine.grade.full"}


def _feature(name: str) -> str:
    """The feature's own name in the user's language, and the identifier when the table has none."""
    return lookup(f"machine.feature.{name}") or isolate(name)


def _keyed(keys: dict, feature: str, english: str) -> str:
    """The reason in the user's language when the module gave a key, its own sentence otherwise."""
    entry = (keys or {}).get(feature)
    if not entry:
        return english
    return t(entry["key"], **dict(entry.get("values") or {}))


class MachineScreen(QDialog):
    """The machine, the class it falls in, and what that would switch off."""

    #: The list is as tall as what is in it, between a floor and a ceiling, like the other screens.
    MIN_BODY = 100
    MAX_BODY = 320

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("machine.title"))
        self._rtl = i18n.current() == "ar"
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self._rtl
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(560)
        self._reader = data
        layout = QVBoxLayout(self)

        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        self._summary.setAccessibleName(t("machine.summary_accessible"))
        layout.addWidget(self._summary)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName(t("machine.body_accessible"))
        self._body.setAccessibleDescription(t("machine.body_description"))
        self._body.setMinimumHeight(self.MIN_BODY)
        # A long reason wraps onto the next line instead of running off the right edge: the words
        # are what the person is reading, and a horizontal scrollbar hides half of them.
        self._body.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self._body.document().setDefaultTextOption(
            QTextOption(Qt.AlignmentFlag.AlignRight if self._rtl else Qt.AlignmentFlag.AlignLeft))
        layout.addWidget(self._body)

        self._note = QLabel("")
        self._note.setWordWrap(True)
        layout.addWidget(self._note)

        close_btn = QPushButton(t("machine.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def _fit_body(self) -> None:
        """Give the list the height of its own content, between the two limits."""
        width = (self._body.viewport().width() or self._body.width()
                 or max(200, self.width() - 40))
        usable = max(60, width - 8)
        metrics = self._body.fontMetrics()
        rows = 0
        for line in (self._body.toPlainText().splitlines() or [""]):
            rows += 1 + metrics.horizontalAdvance(line) // usable
        margin = int(self._body.document().documentMargin())
        wanted = (rows + 1) * metrics.lineSpacing() + 2 * margin + 10
        height = max(self.MIN_BODY, min(wanted, self.MAX_BODY))
        if self._body.height() != height:
            self._body.setFixedHeight(height)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit_body()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._fit_body()

    def refresh(self) -> dict:
        try:
            reader = self._reader
            snapshot = reader() if callable(reader) else reader
            decided = machine_spec.report(snapshot)
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            self._summary.setText(t("machine.unreadable"))
            self._body.setPlainText(str(exc))
            self._note.setText("")
            self._fit_body()
            return {"ok": False, "error": str(exc)}
        machine = decided["machine"]
        self._summary.setText(t("machine.summary", grade=t(_GRADE_KEYS.get(decided["class"],
                                                                          "machine.grade.standard")),
                                memory=machine["memory_gb"], cores=machine["cores"]))
        lines = []
        if decided["off"]:
            lines.append(t("machine.off"))
            for feature, reason in decided["off"].items():
                lines.append("  " + t("machine.line", feature=_feature(feature),
                                      reason=_keyed(decided["off_keys"], feature, reason)))
            lines.append("")
        if decided["on"]:
            lines.append(t("machine.on"))
            for feature, note in decided["on"].items():
                lines.append("  " + t("machine.line", feature=_feature(feature),
                                      reason=_keyed(decided["on_keys"], feature, note)))
        self._body.setPlainText("\n".join(lines))
        self._note.setText(t("machine.note",
                             gpu=t(decided.get("gpu_note_key") or "machine.gpu_reported"),
                             enforced=t(decided.get("enforced_note_key") or "machine.not_enforced")))
        self._fit_body()
        return {"ok": True, "class": decided["class"], "off": len(decided["off"])}
