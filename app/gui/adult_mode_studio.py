"""The mode's studio: its world, its cast, one turn at a time, and an export.

The screen holds no logic of its own beyond wiring: the world and cast come from
the mode's own records, a turn goes through ``core.adult_mode_turns`` (so the
provider rules and the measurement apply), and an export goes through
``core.adult_mode_export``. While the mode is locked the screen shows nothing but
the lock.
"""
from __future__ import annotations

import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QTextEdit, QVBoxLayout,
)

from core import adult_mode
from core import adult_mode_characters as characters
from core import adult_mode_export as export
from core import adult_mode_modes as modes
from core import adult_mode_story as story
from core import adult_mode_turns as turns
from core import adult_mode_world as worlds
from core.i18n import t


class AdultModeStudio(QDialog):
    """The mode's own screen; it never shows a normal-mode conversation."""

    def __init__(self, backend=None, profile_id: str = "explicit-jarvis", parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.studio_title"))
        self.setMinimumWidth(620)
        self._backend = backend
        self._profile = profile_id
        self._session_id = ""
        self._layout = QVBoxLayout(self)
        self._locked = None
        self._worlds = None
        self._cast = None
        self._mode = None
        self._turn = None
        self._log = None
        if not adult_mode.is_unlocked():
            self._locked = QLabel(t("adult_mode.studio_locked"))
            self._locked.setWordWrap(True)
            self._layout.addWidget(self._locked)
            return
        self._build()

    # ── screen ───────────────────────────────────────────────────────────────
    def _build(self) -> None:
        self._layout.addWidget(QLabel(t("adult_mode.studio_world")))
        self._worlds = QComboBox()
        for item in worlds.worlds():
            self._worlds.addItem(item.name, item.id)
        self._layout.addWidget(self._worlds)

        self._layout.addWidget(QLabel(t("adult_mode.studio_cast")))
        self._cast = QListWidget()
        for item in characters.characters():
            row = QListWidgetItem(item.name)
            row.setData(Qt.ItemDataRole.UserRole, item.id)
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            row.setCheckState(Qt.CheckState.Unchecked)
            self._cast.addItem(row)
        self._cast.setMaximumHeight(120)
        self._layout.addWidget(self._cast)

        # Whose character is the person's. Default is "I play myself": in this studio the person
        # types their own line and the assistant answers as the cast, so claiming a character for
        # them without asking would refuse every turn. The control rule only applies once they say.
        self._layout.addWidget(QLabel(t("adult_mode.studio_play_as")))
        self._play_as = QComboBox()
        self._play_as.addItem(t("adult_mode.studio_play_self"), "")
        for item in characters.characters():
            self._play_as.addItem(item.name, item.id)
        self._layout.addWidget(self._play_as)

        self._layout.addWidget(QLabel(t("adult_mode.studio_mode")))
        self._mode = QComboBox()
        for item in modes.modes():
            self._mode.addItem(f"{item['name']} / {item['name_ar']}", item["id"])
        self._layout.addWidget(self._mode)

        self._turn = QTextEdit()
        self._turn.setPlaceholderText(t("adult_mode.studio_turn"))
        self._turn.setFixedHeight(80)
        self._layout.addWidget(self._turn)

        self._send = QPushButton(t("adult_mode.studio_send"))
        self._send.clicked.connect(self.send_turn)
        self._layout.addWidget(self._send)

        self._export = QPushButton(t("adult_mode.studio_export"))
        self._export.clicked.connect(self.export_story)
        self._layout.addWidget(self._export)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setMinimumHeight(180)
        self._layout.addWidget(self._log, 1)

    # ── actions ──────────────────────────────────────────────────────────────
    def chosen_characters(self) -> list[str]:
        if self._cast is None:
            return []
        chosen = []
        for index in range(self._cast.count()):
            row = self._cast.item(index)
            if row.checkState() == Qt.CheckState.Checked:
                chosen.append(row.data(Qt.ItemDataRole.UserRole))
        return chosen

    def _ensure_session(self) -> str:
        if self._session_id:
            return self._session_id
        cast = self.chosen_characters()
        if not cast or self._worlds is None or self._worlds.count() == 0:
            return ""
        world_id = self._worlds.currentData()
        session_id = f"studio-{int(time.time())}"
        story.create(session_id=session_id, profile_id=self._profile,
                     world_id=world_id, character_ids=tuple(cast))
        self._session_id = session_id
        # Record the character the person said is theirs, when they said one. Recording nothing is
        # a real answer: it means "I play myself", and the control rule stays off rather than
        # guessing whose turn is whose.
        chosen = self._play_as.currentData() if getattr(self, "_play_as", None) is not None else ""
        if chosen:
            try:
                story.set_person_character(session_id, chosen)
            except Exception as exc:                # noqa: BLE001 — a session without it still opens
                print(f"[STUDIO] could not record the person's character: {exc}")
        return session_id

    def send_turn(self) -> bool:
        if self._log is None or self._backend is None:
            return False
        session_id = self._ensure_session()
        cast = self.chosen_characters()
        if not session_id or not cast:
            self._log.setPlainText(t("adult_mode.studio_need_character"))
            return False
        text = self._turn.toPlainText().strip()
        if not text:
            return False
        result = turns.take_turn(self._backend, session_id=session_id, character_id=cast[0],
                                 user_text=text, model_id="studio")
        if not result["ok"]:
            self._log.setPlainText(f"{t('adult_mode.studio_failed')}: {result['error']}")
            return False
        self._turn.clear()
        self._log.setPlainText(result["reply"])
        return True

    def export_story(self) -> str:
        if self._log is None:
            return ""
        if not self._session_id:
            self._log.setPlainText(t("adult_mode.studio_need_character"))
            return ""
        path = export.export(self._session_id)
        self._log.setPlainText(f"{t('adult_mode.studio_exported')}: {path}")
        return str(path)
