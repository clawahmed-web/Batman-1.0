"""The screen a person answers on, before anything happens on their computer.

The rule this screen exists for: the model asks, the person decides. Nothing else in the
app calls ``Machine.agree`` - only the button on this dialog does - so there is no path
where the assistant agrees to its own action.

It shows one line in the words the action was written in: what it does, where, and why,
plus the source and checksum when it is a download. Then three buttons: agree, refuse, and
stop the whole loop.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from core import device_action


class DeviceApproval(QDialog):
    """One action, one question, three answers."""

    def __init__(self, action: device_action.Action, parent=None):
        super().__init__(parent)
        self.setWindowTitle("باتمان — طلب إذن")
        self.setMinimumWidth(520)
        self.action = action
        self.answer = "reject"
        layout = QVBoxLayout(self)

        line = QLabel(device_action.describe(action))
        line.setWordWrap(True)
        layout.addWidget(line)

        for key, label in (("name", "الملف"), ("size", "الحجم"), ("source", "المصدر"),
                           ("sha256", "البصمة")):
            value = action.detail.get(key)
            if value:
                row = QLabel(f"{label}: {value}")
                row.setWordWrap(True)
                layout.addWidget(row)

        agree = QPushButton("موافقة")
        agree.clicked.connect(lambda: self._answer("approve"))
        layout.addWidget(agree)

        refuse = QPushButton("رفض")
        refuse.clicked.connect(lambda: self._answer("reject"))
        layout.addWidget(refuse)

        stop = QPushButton("وقّف الحلقة")
        stop.clicked.connect(lambda: self._answer("stop"))
        layout.addWidget(stop)

    def _answer(self, answer: str) -> None:
        self.answer = answer
        self.accept()

    def ask(self) -> str:
        """Show the screen and come back with the answer the person gave."""
        self.exec()
        return self.answer


def ask_person(action: device_action.Action, parent=None) -> str:
    """The callable the loop is given: it can only return what a person chose."""
    return DeviceApproval(action, parent).ask()


def decide(machine, action, parent=None) -> dict:
    """Show the screen, record the answer, and hand the record back."""
    return machine.decide(action, ask_person(action, parent))
