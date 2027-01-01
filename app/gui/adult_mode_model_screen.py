"""The model screen: what a model is, what the machine can run, and the agreement.

Nothing is downloaded here. The screen lists the registered models with their size
and licence, shows what this machine suggests, and records the user's agreement for
a file that is already on the machine and matches its checksum.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QLabel, QLineEdit, QPushButton, QTextEdit, QVBoxLayout,
)

from core import adult_mode
from core import adult_mode_consent as consent
from core import adult_mode_hardware as hardware
from core import adult_mode_models as models
from core.i18n import t


class AdultModeModelScreen(QDialog):
    """Choose a model, see what it is, and agree to it — or nothing at all."""

    def __init__(self, profile_id: str = "explicit-jarvis", parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("adult_mode.models_title"))
        self.setMinimumWidth(620)
        self._profile = profile_id
        self._layout = QVBoxLayout(self)
        self._locked = None
        self._models = None
        self._path = None
        self._agree = None
        self._log = None
        if not adult_mode.is_unlocked():
            self._locked = QLabel(t("adult_mode.models_locked"))
            self._locked.setWordWrap(True)
            self._layout.addWidget(self._locked)
            return
        self._build()

    def _build(self) -> None:
        self._layout.addWidget(QLabel(t("adult_mode.models_registered")))
        self._models = QComboBox()
        for entry in models.entries():
            self._models.addItem(
                f"{entry.file_name} — {entry.license} — {entry.size_bytes} B", entry.id
            )
        self._layout.addWidget(self._models)

        self._layout.addWidget(QLabel(t("adult_mode.models_machine")))
        self._machine = QTextEdit()
        self._machine.setReadOnly(True)
        self._machine.setFixedHeight(150)
        self._machine.setPlainText(
            "\n".join(f"{row['name']}: {row['value']}" for row in hardware.describe())
        )
        self._layout.addWidget(self._machine)

        self._layout.addWidget(QLabel(t("adult_mode.models_file")))
        self._path = QLineEdit()
        self._path.setPlaceholderText(t("adult_mode.models_file_hint"))
        self._layout.addWidget(self._path)

        self._agree = QPushButton(t("adult_mode.models_agree"))
        self._agree.clicked.connect(self.agree)
        self._layout.addWidget(self._agree)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMinimumHeight(120)
        self._layout.addWidget(self._log, 1)

    def chosen(self):
        if self._models is None or self._models.count() == 0:
            return None
        wanted = self._models.currentData()
        for entry in models.entries():
            if entry.id == wanted:
                return entry
        return None

    def agree(self) -> bool:
        """Adopt and record the agreement, only for a file that matches its entry."""
        if self._log is None:
            return False
        entry = self.chosen()
        if entry is None:
            self._log.setPlainText(t("adult_mode.models_none"))
            return False
        typed = self._path.text().strip()
        if not typed:
            self._log.setPlainText(t("adult_mode.models_need_file"))
            return False
        try:
            approved = models.adopt(entry, Path(typed))
        except Exception as exc:
            self._log.setPlainText(f"{t('adult_mode.models_refused')}: {exc}")
            return False
        consent.record(approved, profile_id=self._profile)
        self._log.setPlainText(t("adult_mode.models_agreed"))
        return True

    def agreed(self) -> bool:
        entry = self.chosen()
        return bool(entry) and consent.accepted(entry)
