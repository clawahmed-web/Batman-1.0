"""The world builder: a world's places, factions, laws, timeline and scene.

The screen writes through ``core.adult_mode_world``, so the rules hold here too: a
scene cannot happen in a place the world does not have, and a world is archived
rather than deleted. While the mode is locked the screen shows only the lock.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QLabel, QLineEdit, QPushButton, QTextEdit, QVBoxLayout,
)

from core import adult_mode
from core import adult_mode_world as worlds
from core.i18n import t


def _lines(text: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in (text or "").splitlines() if line.strip())


def _timeline(text: str) -> tuple[dict, ...]:
    entries = []
    for line in _lines(text):
        when, _, what = line.partition("|")
        entries.append({"when": when.strip(), "what": what.strip()})
    return tuple(entries)


class AdultModeWorldBuilder(QDialog):
    """Build or change one world."""

    def __init__(self, profile_id: str = "explicit-jarvis", parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.world_title"))
        self.setMinimumWidth(640)
        self._profile = profile_id
        self._layout = QVBoxLayout(self)
        self._locked = None
        self._existing = None
        if not adult_mode.is_unlocked():
            self._locked = QLabel(t("adult_mode.world_locked"))
            self._locked.setWordWrap(True)
            self._layout.addWidget(self._locked)
            return
        self._build()

    def _build(self) -> None:
        self._layout.addWidget(QLabel(t("adult_mode.world_existing")))
        self._existing = QComboBox()
        self.refresh()
        self._layout.addWidget(self._existing)

        self._layout.addWidget(QLabel(t("adult_mode.world_id")))
        self._id = QLineEdit()
        self._id.setPlaceholderText("salt-coast")
        self._layout.addWidget(self._id)

        self._layout.addWidget(QLabel(t("adult_mode.world_name")))
        self._name = QLineEdit()
        self._layout.addWidget(self._name)

        self._layout.addWidget(QLabel(t("adult_mode.world_locations")))
        self._locations = QTextEdit()
        self._locations.setFixedHeight(70)
        self._layout.addWidget(self._locations)

        self._layout.addWidget(QLabel(t("adult_mode.world_factions")))
        self._factions = QTextEdit()
        self._factions.setFixedHeight(60)
        self._layout.addWidget(self._factions)

        self._layout.addWidget(QLabel(t("adult_mode.world_laws")))
        self._laws = QTextEdit()
        self._laws.setFixedHeight(60)
        self._layout.addWidget(self._laws)

        self._layout.addWidget(QLabel(t("adult_mode.world_timeline")))
        self._timeline_box = QTextEdit()
        self._timeline_box.setFixedHeight(60)
        self._timeline_box.setPlaceholderText(t("adult_mode.world_timeline_hint"))
        self._layout.addWidget(self._timeline_box)

        self._save = QPushButton(t("adult_mode.world_save"))
        self._save.clicked.connect(self.save)
        self._layout.addWidget(self._save)

        self._archive = QPushButton(t("adult_mode.world_archive"))
        self._archive.clicked.connect(self.archive_current)
        self._layout.addWidget(self._archive)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMinimumHeight(90)
        self._layout.addWidget(self._log, 1)

    def refresh(self) -> None:
        self._existing.clear()
        for item in worlds.worlds():
            self._existing.addItem(item.name, item.id)

    def save(self) -> bool:
        """Store the world, or say why it cannot be stored."""
        if self._log is None:
            return False
        try:
            item = worlds.World(
                id=self._id.text().strip().lower(),
                name=self._name.text().strip(),
                profile_id=self._profile,
                locations=_lines(self._locations.toPlainText()),
                factions=_lines(self._factions.toPlainText()),
                laws=_lines(self._laws.toPlainText()),
                timeline=_timeline(self._timeline_box.toPlainText()),
            )
        except Exception as exc:
            self._log.setPlainText(f"{t('adult_mode.world_refused')}: {exc}")
            return False
        worlds.save(item)
        self.refresh()
        self._log.setPlainText(t("adult_mode.world_saved"))
        return True

    def archive_current(self) -> bool:
        if self._log is None or self._existing.count() == 0:
            return False
        worlds.archive(self._existing.currentData())
        self.refresh()
        self._log.setPlainText(t("adult_mode.world_archived"))
        return True
