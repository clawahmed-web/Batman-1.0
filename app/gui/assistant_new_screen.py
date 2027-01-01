"""Making a new assistant: a name, an id, a character - and it says when it will be there.

The registry in `core.assistant_profiles` has held the same seven assistants since it was written,
and the matrix row for creating assistants stayed open on exactly that. This is the way in: a name,
an id and the character the assistant speaks in, saved into the same registry the app reads at
start-up.

Two rules it keeps. A display name that is already taken is refused, case-insensitively, before
anything is written - two assistants with one name cannot be told apart in a dropdown. And the
screen says plainly that a new assistant appears at the next start: the running window built its
list when it opened, and pretending otherwise would be the silent lie this project keeps fixing.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPlainTextEdit,
                             QPushButton, QVBoxLayout)

from core import assistant_profiles


class NewAssistantScreen(QDialog):
    """The assistants that exist, and the fields that make one more."""

    def __init__(self, registry_path=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("NEW ASSISTANT")
        self.setMinimumWidth(660)
        if registry_path is None:
            from core.paths import config_dir
            registry_path = Path(config_dir()) / "batman_profiles.json"
        self.path = Path(registry_path)
        self._profiles: dict = {}

        layout = QVBoxLayout(self)

        head = QLabel("Each assistant has an id, a name people see, and the character it speaks in. "
                      "A name that is already taken is refused. A new assistant appears at the "
                      "next start - the window you are in built its list when it opened.")
        head.setWordWrap(True)
        layout.addWidget(head)

        self._list = QListWidget()
        self._list.setAccessibleName("Assistants that exist")
        self._list.setMaximumHeight(120)
        layout.addWidget(self._list)

        id_row = QHBoxLayout()
        self._id = QLineEdit()
        self._id.setPlaceholderText("id (lower case, dashes)")
        self._id.setAccessibleName("New assistant id")
        self._name = QLineEdit()
        self._name.setPlaceholderText("name people see")
        self._name.setAccessibleName("New assistant display name")
        id_row.addWidget(self._id)
        id_row.addWidget(self._name)
        layout.addLayout(id_row)

        self._persona = QLineEdit()
        self._persona.setPlaceholderText("character, in one line - how it speaks and what it is for")
        self._persona.setAccessibleName("New assistant character")
        layout.addWidget(self._persona)

        self._create = QPushButton("CREATE THE ASSISTANT")
        self._create.setAccessibleName("Create the assistant")
        self._create.setAccessibleDescription(
            "Write this assistant into the registry. It appears at the next start.")
        self._create.clicked.connect(self.create_from_fields)
        layout.addWidget(self._create)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(90)
        self._detail.setAccessibleName("What creating the assistant answered")
        layout.addWidget(self._detail)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    # -- reading -----------------------------------------------------------
    def refresh(self) -> int:
        """The assistants in the registry, by name and id."""
        self._list.clear()
        try:
            self._profiles = assistant_profiles.load_profiles(self.path)
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            self._profiles = {}
            self._detail.setPlainText(f"the assistants cannot be read: {exc}")
            return 0
        for profile in self._profiles.values():
            self._list.addItem(f"{profile.display_name} · {profile.id}")
        return len(self._profiles)

    # -- writing -----------------------------------------------------------
    def create_from_fields(self) -> dict:
        return self.create(self._id.text(), self._name.text(), self._persona.text())

    def create(self, profile_id: str, display_name: str, persona: str,
               persona_ref: str = "") -> dict:
        """Add one assistant to the registry, or say why it cannot be added."""
        candidate = assistant_profiles.Profile(
            str(profile_id or "").strip(), str(display_name or "").strip(),
            str(persona or "").strip(), str(persona_ref or "").strip())
        try:
            candidate = assistant_profiles.validate_profile(candidate)
        except ValueError as exc:
            self._detail.setPlainText(f"Not created: {exc}")
            return {"ok": False, "error": str(exc)}

        profiles = dict(self._profiles or assistant_profiles.load_profiles(self.path))
        if candidate.id in profiles:
            reason = f"an assistant with the id {candidate.id!r} is already there"
            self._detail.setPlainText(f"Not created: {reason}")
            return {"ok": False, "error": reason}
        profiles[candidate.id] = candidate
        try:
            assistant_profiles.save_profiles(self.path, profiles)
        except ValueError as exc:
            self._detail.setPlainText(f"Not created: {exc}")
            return {"ok": False, "error": str(exc)}

        self.refresh()
        self._id.clear()
        self._name.clear()
        self._persona.clear()
        self._detail.setPlainText(
            f"Created {candidate.display_name} ({candidate.id}). It appears at the next start of "
            f"the app; this window keeps the list it opened with.")
        return {"ok": True, "id": candidate.id, "display_name": candidate.display_name}

    def assistants(self) -> list[str]:
        return [self._list.item(index).text() for index in range(self._list.count())]

    def detail(self) -> str:
        return self._detail.toPlainText()
