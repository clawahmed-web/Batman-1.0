"""What this machine can carry, and every feature that would be switched off, with its reason.

`core.lite_mode` could classify a machine and say why each feature goes off, and no screen showed
it - the matrix row stayed open for exactly that. SETUP > THIS MACHINE is that screen: the class,
the numbers it was decided from, the features that would go off with the reason for each, and the
honest line that the app does not enforce the decision yet.

Nothing here is estimated. The memory and the cores are read from the machine; the GPU is reported
as not known when nothing said otherwise, because a quiet "no GPU" would change the class.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from core import machine_spec
from core.i18n import t


class MachineScreen(QDialog):
    """The machine, the class it falls in, and what that would switch off."""

    def __init__(self, data=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("machine.title"))
        self.setMinimumWidth(560)
        self._reader = data
        layout = QVBoxLayout(self)

        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        self._summary.setAccessibleName("Machine class summary")
        layout.addWidget(self._summary)

        self._body = QPlainTextEdit()
        self._body.setReadOnly(True)
        self._body.setAccessibleName("What would be switched off, and why")
        self._body.setAccessibleDescription(
            "Each feature that this machine's class would switch off, with the reason, and each "
            "feature that stays on with what it costs.")
        self._body.setMinimumHeight(240)
        layout.addWidget(self._body)

        self._note = QLabel("")
        self._note.setWordWrap(True)
        layout.addWidget(self._note)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def refresh(self) -> dict:
        try:
            reader = self._reader
            snapshot = reader() if callable(reader) else reader
            decided = machine_spec.report(snapshot)
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            self._summary.setText(t("machine.unreadable"))
            self._body.setPlainText(str(exc))
            self._note.setText("")
            return {"ok": False, "error": str(exc)}
        machine = decided["machine"]
        self._summary.setText(
            f"{t('machine.class')}: {decided['class']} — {machine['memory_gb']} GB, "
            f"{machine['cores']} cores")
        lines = []
        if decided["off"]:
            lines.append(t("machine.off"))
            for feature, reason in decided["off"].items():
                lines.append(f"  {feature}: {reason}")
            lines.append("")
        if decided["on"]:
            lines.append(t("machine.on"))
            for feature, note in decided["on"].items():
                lines.append(f"  {feature}: {note}")
        self._body.setPlainText("\n".join(lines))
        self._note.setText(decided["gpu_note"] + ". " + decided["enforced_note"] + ".")
        return {"ok": True, "class": decided["class"], "off": len(decided["off"])}
