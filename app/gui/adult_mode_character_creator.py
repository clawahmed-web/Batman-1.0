"""The character creator: an adult character with a fixed identity.

The screen writes through ``core.adult_mode_characters``, so the rules hold here
too: the age is a number and it must be 18 or more, the traits, motives and
knowledge limits are required, and a character is archived rather than deleted.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QLabel, QLineEdit, QPushButton, QTextEdit, QVBoxLayout,
)

from core import adult_mode
from core import adult_mode_characters as characters
from core.i18n import t


def _lines(text: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in (text or "").splitlines() if line.strip())


def _relations(text: str) -> dict[str, str]:
    pairs = {}
    for line in _lines(text):
        name, _, kind = line.partition(":")
        pairs[name.strip()] = kind.strip()
    return pairs


class AdultModeCharacterCreator(QDialog):
    """Create or change one character."""

    def __init__(self, profile_id: str = "explicit-jarvis", parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.character_title"))
        self.setMinimumWidth(640)
        self._profile = profile_id
        self._layout = QVBoxLayout(self)
        self._locked = None
        self._existing = None
        if not adult_mode.is_unlocked():
            self._locked = QLabel(t("adult_mode.character_locked"))
            self._locked.setWordWrap(True)
            self._layout.addWidget(self._locked)
            return
        self._build()

    def _build(self) -> None:
        self._layout.addWidget(QLabel(t("adult_mode.character_existing")))
        self._existing = QComboBox()
        self.refresh()
        self._layout.addWidget(self._existing)

        for key, label in (("_id", "character_id"), ("_name", "character_name"),
                           ("_age", "character_age"), ("_role", "character_role"),
                           ("_speech", "character_speech")):
            self._layout.addWidget(QLabel(t(f"adult_mode.{label}")))
            field = QLineEdit()
            setattr(self, key, field)
            self._layout.addWidget(field)

        for key, label in (("_traits", "character_traits"), ("_motives", "character_motives"),
                           ("_limits", "character_limits"), ("_relations", "character_relations")):
            self._layout.addWidget(QLabel(t(f"adult_mode.{label}")))
            field = QTextEdit()
            field.setFixedHeight(60)
            setattr(self, key, field)
            self._layout.addWidget(field)

        self._layout.addWidget(QLabel(t("adult_mode.character_arc")))
        self._arc = QLineEdit()
        self._layout.addWidget(self._arc)

        self._save = QPushButton(t("adult_mode.character_save"))
        self._save.clicked.connect(self.save)
        self._layout.addWidget(self._save)

        self._archive = QPushButton(t("adult_mode.character_archive"))
        self._archive.clicked.connect(self.archive_current)
        self._layout.addWidget(self._archive)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMinimumHeight(80)
        self._layout.addWidget(self._log, 1)

    def refresh(self) -> None:
        self._existing.clear()
        for item in characters.characters():
            self._existing.addItem(item.name, item.id)

    def save(self) -> bool:
        if self._log is None:
            return False
        try:
            age = int(self._age.text().strip())
        except (TypeError, ValueError):
            self._log.setPlainText(f"{t('adult_mode.character_refused')}: "
                                   f"{t('adult_mode.character_age_needed')}")
            return False
        try:
            item = characters.Character(
                id=self._id.text().strip().lower(),
                name=self._name.text().strip(),
                age_years=age,
                role=self._role.text().strip(),
                profile_id=self._profile,
                traits=_lines(self._traits.toPlainText()),
                motives=_lines(self._motives.toPlainText()),
                speech_style=self._speech.text().strip(),
                knowledge_limits=_lines(self._limits.toPlainText()),
                relations=_relations(self._relations.toPlainText()),
                arc=self._arc.text().strip(),
            )
        except Exception as exc:
            self._log.setPlainText(f"{t('adult_mode.character_refused')}: {exc}")
            return False
        characters.save(item)
        self.refresh()
        self._log.setPlainText(t("adult_mode.character_saved"))
        return True

    def archive_current(self) -> bool:
        if self._log is None or self._existing.count() == 0:
            return False
        characters.archive(self._existing.currentData())
        self.refresh()
        self._log.setPlainText(t("adult_mode.character_archived"))
        return True
