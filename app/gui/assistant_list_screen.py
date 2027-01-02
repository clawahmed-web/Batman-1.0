"""The assistants that exist: every name, every id, and the character each one speaks in.

Creating an assistant already has one way in - the "+" beside the assistant selector in the
window's header, which opens the dialog with the Persona preset and the saved Persona library.
That path is the richer one, and a second, weaker way to make an assistant would be a duplicate
Ahmed would have to tell apart. So this screen does not create anything.

What the header cannot show is the whole list: a dropdown hides every assistant except the one it
is sitting on, and it shows names but not ids. This is that view, read only on purpose, and it
says where creating is done so nobody looks for it here.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QLabel, QListWidget, QPlainTextEdit, QPushButton,
                             QVBoxLayout)

from PyQt6.QtCore import Qt

from core import assistant_profiles, i18n
from core.i18n import t

from gui.bidi import align_text_box


class AssistantListScreen(QDialog):
    """Every assistant in the registry, read only, with the character each one carries."""

    def __init__(self, registry_path=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet, fit_wrapped_text
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("assistants.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(660)
        if registry_path is None:
            from core.paths import config_dir
            registry_path = Path(config_dir()) / "batman_profiles.json"
        self.path = Path(registry_path)
        self._profiles: dict = {}

        layout = QVBoxLayout(self)

        head = QLabel(t("assistants.head"))
        head.setAccessibleName(t("assistants.head_accessible"))
        fit_wrapped_text(head, 620)
        layout.addWidget(head)

        self._list = QListWidget()
        self._list.setAccessibleName(t("assistants.list_accessible"))
        self._list.setMinimumHeight(180)
        self._list.currentRowChanged.connect(self._show_character)
        layout.addWidget(self._list)

        self._detail = QPlainTextEdit()
        align_text_box(self._detail)
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(150)
        self._detail.setAccessibleName(t("assistants.character_accessible"))
        layout.addWidget(self._detail)

        close_btn = QPushButton(t("assistants.close"))
        close_btn.setAccessibleName(t("assistants.close_accessible"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    # -- reading -----------------------------------------------------------
    def refresh(self) -> int:
        """Fill the list from the registry, and say why if it cannot be read."""
        self._list.clear()
        try:
            self._profiles = assistant_profiles.load_profiles(self.path)
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            self._profiles = {}
            self._detail.setPlainText(f"the assistants cannot be read: {exc}")
            return 0
        for profile in self._profiles.values():
            self._list.addItem(f"{profile.display_name} · {profile.id}")
        if self._profiles:
            self._list.setCurrentRow(0)
        else:
            self._detail.setPlainText("the registry holds no assistants")
        return len(self._profiles)

    def _show_character(self, row: int) -> None:
        if row < 0 or row >= len(self._profiles):
            return
        profile = list(self._profiles.values())[row]
        self._detail.setPlainText(
            f"{profile.display_name} ({profile.id})\n\n{profile.persona}")

    # -- what a caller can ask ---------------------------------------------
    def assistants(self) -> list[str]:
        return [self._list.item(index).text() for index in range(self._list.count())]

    def detail(self) -> str:
        return self._detail.toPlainText()

    def creates_anything(self) -> bool:
        """False: creating lives in the window header, and this screen is a view."""
        return False
