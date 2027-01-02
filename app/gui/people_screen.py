"""Who else is on this machine, and the wall that keeps each person's things apart.

`core.multi_user` already keeps every person in their own folder, refuses a path that belongs to
someone else, and takes a person off the machine by moving their folder into ``old/``. What was
missing was a place to do any of it: until now the module had no door in the app.

This screen is that door, and it only does what the module allows:

* it lists the people on this machine with the folder each one owns and a short fingerprint of
  what is in it, so a leak across people would be visible;
* adding, switching and taking a person off all go through ``core.multi_user``, and the person
  switching is the click on this screen - not something the app does by itself;
* a refusal is said the way a person reads it, in the interface language, and nothing is written
  when the module refuses;
* "check the wall" asks the module to hand over another person's folder and shows the refusal.

Every word on this screen comes from the sentence table (`core.i18n`), and the sheet is the same
dark one the other separate screens wear, so it does not read as a different program.
"""
from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from core import multi_user as people
from core.i18n import current as ui_language
from core.i18n import t

#: What the module's reason becomes for the person reading it. The module says why in its own
#: words for whoever reads the code; a person gets a sentence saying what happened and what did
#: not, and the sentence is in the interface language.
_REFUSALS = (
    ("short lower-case letters", "people.refused_id"),
    ("has a name", "people.refused_name"),
    ("already here", "people.refused_exists"),
    ("no such user", "people.refused_missing"),
    ("belongs to someone else", "people.refused_wall"),
)


def _sentence_for(exc: Exception, fallback: str) -> str:
    """The sentence for a refusal: the reason's own sentence, or the plain one when it is new."""
    reason = str(exc)
    for needle, key in _REFUSALS:
        if needle in reason:
            return t(key)
    return t(fallback)


def default_root() -> Path:
    """Where the people on this machine live: one folder each under the config directory."""
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "batman" / "users"


class PeopleScreen(QDialog):
    """The people on this machine, and a way to add, switch and take one off."""

    def __init__(self, root=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        from gui.theme import C

        self.setWindowTitle(t("people.title"))
        self.setStyleSheet(dark_sheet())
        if ui_language() == "ar":
            # An Arabic screen that reads left to right is a second way of looking foreign.
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(820, 640)
        self.store = people.Users(Path(root) if root is not None else default_root())
        self._rows: list = []

        outer = QVBoxLayout(self)
        heading = QLabel(t("people.intro"))
        heading.setWordWrap(True)
        outer.addWidget(heading)

        self.current_label = QLabel("")
        outer.addWidget(self.current_label)

        self.people_box = QWidget()
        self.people_layout = QVBoxLayout(self.people_box)
        self.people_layout.setContentsMargins(0, 0, 0, 0)
        self.people_layout.setSpacing(6)
        self.people_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.people_box)
        # The scroll area's own viewport is a widget of its own and paints the system's light
        # background unless it is told otherwise - the list then sits in a white box inside a
        # dark screen. Both the viewport and the box inside it get the panel colour.
        scroll.setStyleSheet(f"QScrollArea {{ border: 1px solid {C.BORDER_A}; "
                             f"background: {C.PANEL}; }}")
        scroll.viewport().setStyleSheet(f"background: {C.PANEL};")
        self.people_box.setStyleSheet(f"background: {C.PANEL};")
        outer.addWidget(scroll, 1)

        add_row = QHBoxLayout()
        self.id_field = QLineEdit()
        self.id_field.setPlaceholderText(t("people.id_hint"))
        self.name_field = QLineEdit()
        self.name_field.setPlaceholderText(t("people.name_hint"))
        add_button = QPushButton(t("people.add"))
        add_button.clicked.connect(self._on_add)
        add_row.addWidget(self.id_field)
        add_row.addWidget(self.name_field)
        add_row.addWidget(add_button)
        outer.addLayout(add_row)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(34)
        outer.addWidget(self.status)

        self.refresh()

    # -- what the screen shows --------------------------------------------
    def refresh(self) -> None:
        for row in self._rows:
            row.setParent(None)
        self._rows = []
        everyone = self.store.list()
        current = self.store.current()
        if current is None:
            self.current_label.setText(t("people.current_none"))
        else:
            self.current_label.setText(t("people.current", name=current.name, id=current.id))
        if not everyone:
            empty = QLabel(t("people.empty"))
            self.people_layout.addWidget(empty)
            self._rows.append(empty)
        for user in everyone:
            self._rows.append(self._build_row(user, current))

    def _build_row(self, user, current) -> QWidget:
        row = QWidget()
        row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        line = QVBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(2)
        here = t("people.in_use") if current is not None and current.id == user.id else ""
        title = QLabel(t("people.row", name=user.name, id=user.id, here=here))
        line.addWidget(title)
        folder = QLabel(t("people.folder", path=self.store.folder(user.id)))
        folder.setWordWrap(True)
        line.addWidget(folder)
        fingerprint = QLabel(t("people.fingerprint", value=self._fingerprint(user.id)))
        line.addWidget(fingerprint)
        buttons = QHBoxLayout()
        use = QPushButton(t("people.use"))
        use.clicked.connect(lambda _=False, uid=user.id: self.switch_to(uid))
        take_off = QPushButton(t("people.take_off"))
        take_off.clicked.connect(lambda _=False, uid=user.id: self.remove_person(uid))
        buttons.addWidget(use)
        buttons.addWidget(take_off)
        buttons.addStretch(1)
        line.addLayout(buttons)
        self.people_layout.addWidget(row)
        return row

    def _fingerprint(self, user_id: str) -> str:
        try:
            return self.store.digest(user_id)[:12]
        except people.UserError as exc:
            return _sentence_for(exc, "people.refused_generic")

    # -- what the person can do -------------------------------------------
    def add_person(self, user_id: str, name: str) -> bool:
        try:
            user = self.store.add(people.User(user_id.strip(), name.strip()))
        except people.UserError as exc:
            self.status.setText(_sentence_for(exc, "people.add_refused"))
            return False
        self.status.setText(t("people.added", name=user.name, id=user.id))
        self.refresh()
        return True

    def switch_to(self, user_id: str) -> bool:
        try:
            user = self.store.switch(user_id, by_person=True)
        except people.UserError as exc:
            self.status.setText(_sentence_for(exc, "people.switch_refused"))
            return False
        self.status.setText(t("people.switched", name=user.name, id=user.id))
        self.refresh()
        return True

    def remove_person(self, user_id: str) -> bool:
        try:
            destination = self.store.remove(user_id)
        except people.UserError as exc:
            self.status.setText(_sentence_for(exc, "people.take_off_refused"))
            return False
        self.status.setText(t("people.took_off", path=destination))
        self.refresh()
        return True

    def wall_check(self, user_id: str) -> str:
        """Ask the module to hand over someone else's folder, and say what it answered."""
        others = [user for user in self.store.list() if user.id != user_id]
        if not others:
            answer = t("people.wall_nobody")
            self.status.setText(answer)
            return answer
        try:
            self.store.assert_owner(user_id, self.store.folder(others[0].id))
        except people.UserError as exc:
            answer = _sentence_for(exc, "people.wall_refused")
            self.status.setText(answer)
            return answer
        answer = t("people.wall_leaked")
        self.status.setText(answer)
        return answer

    def _on_add(self) -> None:
        self.add_person(self.id_field.text(), self.name_field.text())
