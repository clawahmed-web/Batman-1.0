"""The story reader: the story as it stands, with checkpoints, branches and export.

The screen reads and changes a session only through ``core.adult_mode_story`` and
``core.adult_mode_export``, so a branch keeps the original and an export leaves the
session alone. While the mode is locked the screen shows only the lock.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QLabel, QLineEdit, QPushButton, QTextEdit, QVBoxLayout,
)

from core import adult_mode
from core import adult_mode_export as export
from core import adult_mode_story as story
from core.i18n import t


class AdultModeStoryReader(QDialog):
    """Read one session, mark it, branch it, or take it out."""

    def __init__(self, profile_id: str = "explicit-jarvis", parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.reader_title"))
        self.setMinimumWidth(700)
        self._profile = profile_id
        self._layout = QVBoxLayout(self)
        self._locked = None
        self._sessions = None
        self._session_id = ""
        if not adult_mode.is_unlocked():
            self._locked = QLabel(t("adult_mode.reader_locked"))
            self._locked.setWordWrap(True)
            self._layout.addWidget(self._locked)
            return
        self._build()

    def _build(self) -> None:
        self._layout.addWidget(QLabel(t("adult_mode.reader_sessions")))
        self._sessions = QComboBox()
        self.refresh()
        self._sessions.currentIndexChanged.connect(self.show_current)
        self._layout.addWidget(self._sessions)

        self._story = QTextEdit()
        self._story.setReadOnly(True)
        self._story.setMinimumHeight(260)
        self._layout.addWidget(self._story, 1)

        self._layout.addWidget(QLabel(t("adult_mode.reader_checkpoint")))
        self._label = QLineEdit()
        self._layout.addWidget(self._label)
        self._mark = QPushButton(t("adult_mode.reader_mark"))
        self._mark.clicked.connect(self.mark)
        self._layout.addWidget(self._mark)

        self._layout.addWidget(QLabel(t("adult_mode.reader_branch")))
        self._branch_id = QLineEdit()
        self._branch_id.setPlaceholderText("s-1-b")
        self._layout.addWidget(self._branch_id)
        self._branch = QPushButton(t("adult_mode.reader_branch_button"))
        self._branch.clicked.connect(self.branch)
        self._layout.addWidget(self._branch)

        self._export = QPushButton(t("adult_mode.reader_export"))
        self._export.clicked.connect(self.export_current)
        self._layout.addWidget(self._export)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setFixedHeight(70)
        self._layout.addWidget(self._log)
        self.show_current()

    def refresh(self) -> None:
        self._sessions.clear()
        for item in story.sessions(self._profile):
            self._sessions.addItem(item.id, item.id)

    def current_session(self):
        wanted = self._sessions.currentData() if self._sessions is not None else None
        if not wanted:
            return None
        try:
            return story.load(wanted)
        except story.StoryError:
            return None

    def show_current(self) -> None:
        if self._story is None:
            return
        session = self.current_session()
        if session is None:
            self._story.setPlainText(t("adult_mode.reader_empty"))
            self._session_id = ""
            return
        self._session_id = session.id
        lines = []
        for message in session.messages:
            who = t("adult_mode.reader_you") if message["role"] == "user" else (
                t("adult_mode.reader_narrator") if message["role"] == "narrator"
                else t("adult_mode.reader_character"))
            lines.append(f"{who}: {message['text']}")
        self._story.setPlainText("\n\n".join(lines) or t("adult_mode.reader_empty"))

    def mark(self) -> bool:
        if self._log is None or not self._session_id:
            return False
        label = self._label.text().strip()
        if not label:
            self._log.setPlainText(t("adult_mode.reader_need_label"))
            return False
        story.checkpoint(self._session_id, label)
        self._label.clear()
        self._log.setPlainText(t("adult_mode.reader_marked"))
        return True

    def branch(self) -> bool:
        if self._log is None or not self._session_id:
            return False
        label = self._label.text().strip()
        new_id = self._branch_id.text().strip().lower()
        if not label or not new_id:
            self._log.setPlainText(t("adult_mode.reader_need_branch"))
            return False
        try:
            story.rewrite(self._session_id, checkpoint_label=label, new_session_id=new_id)
        except Exception as exc:
            self._log.setPlainText(f"{t('adult_mode.reader_refused')}: {exc}")
            return False
        self.refresh()
        self._log.setPlainText(t("adult_mode.reader_branched"))
        return True

    def export_current(self) -> str:
        if self._log is None or not self._session_id:
            return ""
        try:
            path = export.export(self._session_id)
        except Exception as exc:
            self._log.setPlainText(f"{t('adult_mode.reader_refused')}: {exc}")
            return ""
        self._log.setPlainText(f"{t('adult_mode.studio_exported')}: {path}")
        return str(path)
