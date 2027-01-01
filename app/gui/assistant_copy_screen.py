"""Copy one assistant's settings to another, with every difference settled by name first.

`core.assistant_control` could copy settings and stop at a conflict, and `core.assistant_settings`
can now build the mapping it works on - but no screen joined them, so copying settings between
assistants was code with no path. This is the path.

The flow is the module's own rule, not a shortcut: a key the two assistants disagree about is shown
as a question with the two values, and nothing is copied until the person picks one. Nothing is
overwritten silently, and the screen says which keys a copy actually touches.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                             QWidget)

from core import assistant_control, assistant_settings
from core.i18n import t


class AssistantCopyScreen(QDialog):
    """Pick two assistants, settle what differs, then copy."""

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("copy.title"))
        self.setMinimumWidth(560)
        self._settings = settings if settings is not None else assistant_settings.snapshot()
        layout = QVBoxLayout(self)

        pick = QHBoxLayout()
        self._source = QComboBox()
        self._target = QComboBox()
        for profile_id, name in assistant_settings.assistants():
            self._source.addItem(name, profile_id)
            self._target.addItem(name, profile_id)
        if self._target.count() > 1:
            self._target.setCurrentIndex(1)
        pick.addWidget(QLabel(t("copy.from")))
        pick.addWidget(self._source)
        pick.addWidget(QLabel(t("copy.to")))
        pick.addWidget(self._target)
        layout.addLayout(pick)

        self._keys = QLabel("")
        self._keys.setWordWrap(True)
        layout.addWidget(self._keys)

        self._conflicts = QWidget()
        self._rows = QVBoxLayout(self._conflicts)
        layout.addWidget(self._conflicts)

        self._result = QLabel("")
        self._result.setWordWrap(True)
        layout.addWidget(self._result)

        copy_btn = QPushButton(t("copy.do"))
        copy_btn.setAccessibleName("Copy the settings that do not differ")
        copy_btn.clicked.connect(self.copy)
        layout.addWidget(copy_btn)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self._source.currentIndexChanged.connect(self.refresh)
        self._target.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def pair(self) -> tuple:
        return self._source.currentData(), self._target.currentData()

    def refresh(self) -> dict:
        while self._rows.count():
            item = self._rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        source, target = self.pair()
        self._keys.setText(t("copy.keys") + ": " + ", ".join(assistant_settings.KEYS))
        if source == target:
            self._result.setText(t("copy.same"))
            return {"ok": False, "conflicts": 0}
        try:
            differing = assistant_settings.conflicts(self._settings, source, target)
        except assistant_control.ControlError as exc:
            self._result.setText(str(exc))
            return {"ok": False, "conflicts": 0}
        for key in differing:
            self._rows.addWidget(self._conflict_row(source, target, key))
        self._result.setText(t("copy.no_conflicts") if not differing else "")
        return {"ok": True, "conflicts": len(differing)}

    def _conflict_row(self, source: str, target: str, key: str) -> QWidget:
        holder = QWidget()
        line = QHBoxLayout(holder)
        source_value = self._settings.get(source, {}).get(key)
        target_value = self._settings.get(target, {}).get(key)
        label = QLabel(f"<b>{key}</b>: {source_value} → {target_value}")
        label.setWordWrap(True)
        line.addWidget(label, 1)
        for choice, text in (("source", t("copy.keep_source")), ("target", t("copy.keep_target"))):
            button = QPushButton(text)
            button.setAccessibleName(f"{choice} value for {key}")
            button.clicked.connect(lambda _=False, k=key, c=choice, s=source, tt=target:
                                   self.settle(s, tt, k, c))
            line.addWidget(button)
        return holder

    def settle(self, source: str, target: str, key: str, choice: str) -> None:
        """Settle one difference by name, exactly as core.assistant_control does it."""
        assistant_control.resolve_conflict(self._settings, source, target, key, choice)
        self._result.setText(t("copy.settled") + f": {key}")
        self.refresh()

    def copy(self) -> dict:
        source, target = self.pair()
        if source == target:
            self._result.setText(t("copy.same"))
            return {"ok": False}
        try:
            done = assistant_control.copy_settings(self._settings, source, target)
        except assistant_control.ControlError as exc:
            self._result.setText(f"{t('copy.refused')}: {exc}")
            return {"ok": False, "error": str(exc)}
        written = assistant_settings.apply(self._settings, target)
        self._result.setText(f"{t('copy.done')}: " + ", ".join(done["copied"]) +
                             f" — {t('copy.written')}: " + ", ".join(written["written"]))
        return {"ok": True, "copied": done["copied"], "written": written["written"]}
