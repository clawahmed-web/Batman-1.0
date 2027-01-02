"""Who else is on this machine, and the wall that keeps each person's things apart.

`core.multi_user` already keeps every person in their own folder, refuses a path that belongs to
someone else, and takes a person off the machine by moving their folder into ``old/``. What was
missing was a place to do any of it: until now the module had no door in the app.

This screen is that door, and it only does what the module allows:

* it lists the people on this machine with the folder each one owns and a short fingerprint of
  what is in it, so a leak across people would be visible;
* adding, switching and taking a person off all go through ``core.multi_user``, and the person
  switching is the click on this screen - not something the app does by itself;
* a refusal from the module is shown as its own sentence, and nothing is written when it refuses;
* "check the wall" asks the module to hand over another person's folder and shows the refusal.
"""
from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from core import multi_user as people


def default_root() -> Path:
    """Where the people on this machine live: one folder each under the config directory."""
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "batman" / "users"


class PeopleScreen(QDialog):
    """The people on this machine, and a way to add, switch and take one off."""

    def __init__(self, root=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("People on this machine")
        self.resize(820, 640)
        self.store = people.Users(Path(root) if root is not None else default_root())
        self._rows: list = []

        outer = QVBoxLayout(self)
        heading = QLabel("Everyone on this machine has their own folder, and nothing of one "
                         "person is written into another's.")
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
        outer.addWidget(scroll, 1)

        add_row = QHBoxLayout()
        self.id_field = QLineEdit()
        self.id_field.setPlaceholderText("id, like mona")
        self.name_field = QLineEdit()
        self.name_field.setPlaceholderText("the name you call them")
        add_button = QPushButton("ADD THIS PERSON")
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
            self.current_label.setText("Nobody is signed in on this machine yet.")
        else:
            self.current_label.setText(f"Using this machine as: {current.name} ({current.id})")
        if not everyone:
            empty = QLabel("No one has been added yet. Add the first person below.")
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
        here = " (the one in use)" if current is not None and current.id == user.id else ""
        title = QLabel(f"{user.name} — {user.id}{here}")
        line.addWidget(title)
        folder = QLabel(f"folder: {self.store.folder(user.id)}")
        folder.setWordWrap(True)
        line.addWidget(folder)
        fingerprint = QLabel(f"fingerprint: {self._fingerprint(user.id)}")
        line.addWidget(fingerprint)
        buttons = QHBoxLayout()
        use = QPushButton("USE THIS PERSON")
        use.clicked.connect(lambda _=False, uid=user.id: self.switch_to(uid))
        take_off = QPushButton("TAKE OFF THIS MACHINE")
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
            return f"cannot be read: {exc}"

    # -- what the person can do -------------------------------------------
    def add_person(self, user_id: str, name: str) -> bool:
        try:
            user = self.store.add(people.User(user_id.strip(), name.strip()))
        except people.UserError as exc:
            self.status.setText(f"Not added: {exc}")
            return False
        self.status.setText(f"Added {user.name} ({user.id}) with their own folder.")
        self.refresh()
        return True

    def switch_to(self, user_id: str) -> bool:
        try:
            user = self.store.switch(user_id, by_person=True)
        except people.UserError as exc:
            self.status.setText(f"Not switched: {exc}")
            return False
        self.status.setText(f"Now using this machine as {user.name} ({user.id}).")
        self.refresh()
        return True

    def remove_person(self, user_id: str) -> bool:
        try:
            destination = self.store.remove(user_id)
        except people.UserError as exc:
            self.status.setText(f"Not taken off: {exc}")
            return False
        self.status.setText(f"Taken off this machine. Their folder is kept in {destination}.")
        self.refresh()
        return True

    def wall_check(self, user_id: str) -> str:
        """Ask the module to hand over someone else's folder, and show what it says."""
        others = [user for user in self.store.list() if user.id != user_id]
        if not others:
            answer = "There is nobody else on this machine to check the wall against."
            self.status.setText(answer)
            return answer
        try:
            self.store.assert_owner(user_id, self.store.folder(others[0].id))
        except people.UserError as exc:
            answer = f"Refused, as it should be: {exc}"
            self.status.setText(answer)
            return answer
        answer = "That folder was handed over, which should not happen."
        self.status.setText(answer)
        return answer

    def _on_add(self) -> None:
        self.add_person(self.id_field.text(), self.name_field.text())
