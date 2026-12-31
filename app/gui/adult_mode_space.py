"""The private space screen: where you are, what is open, and where the data goes.

Every part of the mode so far is a module with its own tests and no place on screen that shows
them together. This is that place, and it is deliberately a screen of indicators rather than of
controls: the mode state, the lock state, the character and the world in use, the sessions that
belong to this space, the memories with their scopes, and whether what is happening stays on the
machine or leaves it.

The screen holds no rules of its own. What it shows comes from the caller - the mode's own state,
the character and world lists, the sessions, the memories - so the rules stay in the modules that
were tested, and the screen cannot disagree with them. While the mode is locked it shows the lock
and nothing else, because a locked screen that still lists session names is a leak with a lock on
the door.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit, QPushButton,
    QVBoxLayout,
)

from core import adult_mode
from core.i18n import t


class AdultModeSpace(QDialog):
    """One screen that says where the person is in the mode and what is there."""

    def __init__(self, *, characters=(), worlds=(), sessions=(), memories=(), local=True,
                 profile_id="", export_folder=None, toolbox=None, on_lock=None,
                 on_leave=None, trail_path=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.space_title"))
        self.setMinimumWidth(560)
        self._layout = QVBoxLayout(self)
        self._lock_label = None
        self._lists = {}
        self._buttons = []
        self._on_lock = on_lock
        self._on_leave = on_leave
        self._toolbox = toolbox
        self._profile = profile_id
        self._export_folder = Path(export_folder) if export_folder else None
        self._export_phrase = None
        self._export_state = None
        self._memory_rows = []
        self._memory_buttons = {}
        self._tools_state = None
        self._tool_name = None
        self._tool_scope = None
        self._tools_open = None
        self._tools_log = None
        self._trail_path = trail_path
        self._audit_button = None
        self._audit_screen = None

        if not adult_mode.is_unlocked():
            self._lock_label = QLabel(t("adult_mode.space_locked"))
            self._lock_label.setWordWrap(True)
            self._layout.addWidget(self._lock_label)
            return

        self._state = QLabel(t("adult_mode.space_open"))
        self._layout.addWidget(self._state)

        self._direction = QLabel(
            t("adult_mode.space_local") if local else t("adult_mode.space_cloud"))
        self._layout.addWidget(self._direction)

        self._add_list("characters", t("adult_mode.space_characters"), [str(item) for item in characters])
        self._add_list("worlds", t("adult_mode.space_worlds"), [str(item) for item in worlds])
        self._add_list("sessions", t("adult_mode.space_sessions"), [str(item) for item in sessions])
        if profile_id:
            memories, counts = self._memories_of(profile_id)
            self._counts_label = QLabel(self._counts_line(counts))
            self._layout.addWidget(self._counts_label)
        self._memory_rows = [dict(item) for item in memories]
        self._add_list("memories", t("adult_mode.space_memories"),
                       [self._memory_line(item) for item in memories])
        if profile_id:
            self._build_memory_buttons()

        if toolbox is not None:
            self._build_tools()
        if trail_path is not None:
            self._build_audit()

        row = QHBoxLayout()
        for label, handler in ((t("adult_mode.space_lock"), self._lock_clicked),
                               (t("adult_mode.space_leave"), self._leave_clicked)):
            button = QPushButton(label)
            button.clicked.connect(handler)
            row.addWidget(button)
            self._buttons.append(button)
        self._layout.addLayout(row)

    def _build_audit(self) -> None:
        """The trail is one press away: the module that reads it is not a library on a shelf."""
        self._audit_button = QPushButton(t("adult_mode.audit_open"))
        self._audit_button.clicked.connect(self.open_audit)
        self._layout.addWidget(self._audit_button)

    def open_audit(self) -> bool:
        """Open the screen that reads the trail. Returns whether it opened."""
        if self._trail_path is None:
            return False
        from gui.audit_screen import AuditScreen
        self._audit_screen = AuditScreen(trail_path=self._trail_path, parent=self)
        self._audit_screen.show()
        return True

    def audit_rows(self) -> str:
        return "" if self._audit_screen is None else self._audit_screen.rows_text()

    def _build_tools(self) -> None:
        """The tools of this session: off until the person opens one, and what was tried."""
        self._layout.addWidget(QLabel(t("adult_mode.space_tools")))
        self._tools_state = QLabel(self._tools_line())
        self._tools_state.setWordWrap(True)
        self._layout.addWidget(self._tools_state)

        opening = QHBoxLayout()
        self._tool_name = QLineEdit()
        self._tool_name.setPlaceholderText(t("adult_mode.space_tool_name"))
        self._tool_scope = QLineEdit()
        self._tool_scope.setPlaceholderText(t("adult_mode.space_tool_scope"))
        self._tools_open = QPushButton(t("adult_mode.space_tool_open"))
        self._tools_open.clicked.connect(self.open_tool)
        for widget in (self._tool_name, self._tool_scope, self._tools_open):
            opening.addWidget(widget)
        self._layout.addLayout(opening)

        self._tools_log = QPlainTextEdit()
        self._tools_log.setReadOnly(True)
        self._tools_log.setFixedHeight(90)
        self._tools_log.setPlainText(self._audit_text())
        self._layout.addWidget(self._tools_log)

    def _tools_line(self) -> str:
        if self._toolbox is None:
            return ""
        open_now = self._toolbox.available()
        return (t("adult_mode.space_tools_off") if not open_now
                else t("adult_mode.space_tools_open", tools=", ".join(open_now)))

    def _audit_text(self) -> str:
        if self._toolbox is None:
            return ""
        rows = self._toolbox.audit()[-6:]
        return "\n".join(f"{row['decision']}: {row['tool']} — {row['why']}" for row in rows)

    def open_tool(self) -> bool:
        """The person opens exactly one tool, for one scope. The screen never opens it itself."""
        if self._toolbox is None or self._tools_state is None:
            return False
        name = self._tool_name.text().strip()
        scope = self._tool_scope.text().strip()
        try:
            self._toolbox.grant(name, purpose=t("adult_mode.space_tool_purpose"), scope=scope,
                                by="person")
        except Exception as exc:
            self._tools_state.setText(f"{t('adult_mode.space_tools_refused')}: {exc}")
            return False
        self._tools_state.setText(self._tools_line())
        self._tools_log.setPlainText(self._audit_text())
        return True

    def _add_list(self, name: str, heading: str, rows) -> None:
        label = QLabel(heading)
        listing = QListWidget()
        listing.addItems(rows)
        self._layout.addWidget(label)
        self._layout.addWidget(listing)
        self._lists[name] = listing

    def _build_memory_buttons(self) -> None:
        """The person's own handling of a memory: pin it, correct it, take it out, put it back."""
        row = QHBoxLayout()
        self._memory_edit = QLineEdit()
        self._memory_edit.setPlaceholderText(t("adult_mode.space_memory_edit_hint"))
        row.addWidget(self._memory_edit)
        for name, label, handler in (
                ("pin", t("adult_mode.space_memory_pin"), self.pin_memory),
                ("unpin", t("adult_mode.space_memory_unpin"), self.unpin_memory),
                ("edit", t("adult_mode.space_memory_edit"), self.edit_memory),
                ("delete", t("adult_mode.space_memory_delete"), self.delete_memory),
                ("restore", t("adult_mode.space_memory_restore"), self.restore_memory)):
            button = QPushButton(label)
            button.clicked.connect(handler)
            row.addWidget(button)
            self._memory_buttons[name] = button
        self._layout.addLayout(row)

        if self._export_folder is not None:
            exporting = QHBoxLayout()
            self._export_phrase = QLineEdit()
            self._export_phrase.setPlaceholderText(t("adult_mode.space_export_hint"))
            exporting.addWidget(self._export_phrase)
            button = QPushButton(t("adult_mode.space_export"))
            button.clicked.connect(self.export_memories)
            exporting.addWidget(button)
            self._layout.addLayout(exporting)
            self._export_state = QLabel("")
            self._export_state.setWordWrap(True)
            self._layout.addWidget(self._export_state)

    def export_memories(self) -> bool:
        """Exporting leaves the app, so it happens only after the person types the phrase."""
        from core import memory_view, sensitive_action

        if self._export_folder is None or self._export_state is None:
            return False
        typed = self._export_phrase.text().strip() if self._export_phrase is not None else ""
        try:
            exported = memory_view.export(self._profile)
            gate = sensitive_action.Gate()
            confirmation = gate.confirm(exported.action, phrase=typed, by_person=True)
            target = self._export_folder / "memories.json"
            memory_view.save(exported, path=target, gate=gate, confirmation=confirmation)
        except Exception as exc:
            self._export_state.setText(f"{t('adult_mode.space_export_refused')}: {exc}")
            return False
        self._export_state.setText(t("adult_mode.space_export_done", path=str(target)))
        return True

    def export_state(self) -> str:
        return self._export_state.text() if self._export_state is not None else ""

    def selected_memory(self):
        """The memory the person has selected, as the memory module gave it."""
        listing = self._lists.get("memories")
        if listing is None or not self._memory_rows:
            return None
        index = listing.currentRow()
        if index < 0 or index >= len(self._memory_rows):
            return None
        return self._memory_rows[index]

    def _refresh_memories(self) -> None:
        rows, counts = self._memories_of(self._profile)
        self._memory_rows = rows
        listing = self._lists.get("memories")
        if listing is not None:
            listing.clear()
            listing.addItems([self._memory_line(item) for item in rows])
        self._counts_label.setText(self._counts_line(counts))

    def _memory_action(self, action, **kwargs) -> bool:
        chosen = self.selected_memory()
        if chosen is None:
            return False
        try:
            action(chosen["id"], profile_id=self._profile, **kwargs)
        except Exception:
            return False
        self._refresh_memories()
        return True

    def pin_memory(self) -> bool:
        from core import memory_view
        return self._memory_action(memory_view.pin, on=True)

    def unpin_memory(self) -> bool:
        from core import memory_view
        return self._memory_action(memory_view.pin, on=False)

    def edit_memory(self) -> bool:
        from core import memory_view
        text = self._memory_edit.text().strip() if self._memory_edit is not None else ""
        if not text:
            return False
        return self._memory_action(memory_view.edit, text=text, by_person=True)

    def delete_memory(self) -> bool:
        from core import memory_view
        return self._memory_action(memory_view.delete)

    def restore_memory(self) -> bool:
        from core import memory_view
        return self._memory_action(memory_view.restore)

    @staticmethod
    def _memories_of(profile_id: str) -> tuple:
        """The memories as the memory module shows them, and how many are in each scope."""
        from core import memory_view

        rows = memory_view.view(profile_id)
        counts = memory_view.scopes(profile_id)
        return rows, counts

    def _store_rows(self, rows) -> None:
        self._memory_rows = rows

    @staticmethod
    def _counts_line(counts: dict) -> str:
        parts = [f"{scope}: {values['live']}" for scope, values in counts.items()]
        return t("adult_mode.space_memory_counts") + " — " + ", ".join(parts)

    @staticmethod
    def _memory_line(item) -> str:
        if isinstance(item, dict):
            scope = item.get("scope", "")
            text = item.get("text", "")
            return f"{scope}: {text}" if scope else str(text)
        return str(item)

    def _lock_clicked(self) -> None:
        if callable(self._on_lock):
            self._on_lock()

    def _leave_clicked(self) -> None:
        if callable(self._on_leave):
            self._on_leave()

    # -- what the screen is showing, for the caller and for a test -------------
    def lists(self) -> dict:
        return {name: [widget.item(index).text() for index in range(widget.count())]
                for name, widget in self._lists.items()}

    def direction(self) -> str:
        return self._direction.text() if hasattr(self, "_direction") else ""

    def state(self) -> str:
        return self._state.text() if hasattr(self, "_state") else ""

    def tools_state(self) -> str:
        return self._tools_state.text() if self._tools_state is not None else ""

    def tools_log(self) -> str:
        return self._tools_log.toPlainText() if self._tools_log is not None else ""
