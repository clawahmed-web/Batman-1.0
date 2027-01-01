"""Checking an update bundle before it lands: what it is, whether it is intact, what it would change.

`core.component_update` can verify a bundle file by file, plan what it would replace, and apply it
with the replaced files kept in `old/`. Nothing in the interface could reach any of it, so an update
could only be applied by hand.

This screen does the half that is safe to do without a decision: it verifies the bundle, and it
shows the plan - which files are added, which are replaced, which stay, and what the bundle does not
carry. It does not apply anything. Applying replaces files on the machine, so the screen says
plainly that it stops at the plan, and the person decides with the plan in front of them.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QVBoxLayout)

from core import component_update


class UpdateScreen(QDialog):
    """Verify an update bundle and say what it would change. It changes nothing."""

    def __init__(self, *, target=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("CHECK AN UPDATE")
        self.setMinimumWidth(640)
        if target is None:
            from core import paths
            target = paths.app_dir()
        self.target = Path(target)
        self._bundle = None
        self._plan = None

        layout = QVBoxLayout(self)

        head = QLabel("Point this at an update bundle and it checks every file against the record "
                      "inside it, then says what would be added, replaced or left alone. It does "
                      "not apply the update: that replaces files, and it is not done from here.")
        head.setWordWrap(True)
        layout.addWidget(head)

        row = QHBoxLayout()
        self._choose = QPushButton("CHOOSE AN UPDATE BUNDLE...")
        self._choose.setAccessibleName("Choose an update bundle folder")
        self._choose.clicked.connect(self._choose_bundle)
        row.addWidget(self._choose)
        layout.addLayout(row)

        self._verdict = QLabel("")
        self._verdict.setWordWrap(True)
        self._verdict.setAccessibleName("Whether the bundle is intact")
        layout.addWidget(self._verdict)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMinimumHeight(220)
        self._detail.setAccessibleName("What the update would change")
        layout.addWidget(self._detail)

        close_btn = QPushButton("CLOSE")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _choose_bundle(self) -> dict:
        folder = QFileDialog.getExistingDirectory(self, "Which update bundle?")
        if not folder:
            return {"ok": False, "cancelled": True}
        return self.check(folder)

    def check(self, folder) -> dict:
        """Verify the bundle and show the plan, or say why it cannot be trusted."""
        try:
            verified = component_update.verify_bundle(folder)
        except component_update.ComponentError as exc:
            self._verdict.setText(f"Refused: {exc}")
            self._detail.clear()
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._verdict.setText(f"Refused: {exc}")
            self._detail.clear()
            return {"ok": False, "error": str(exc)}

        self._bundle = verified
        if not verified["ok"]:
            self._verdict.setText(
                f"Refused: {verified['files']} file(s) in the record, "
                f"{len(verified['missing'])} missing and {len(verified['changed'])} changed. "
                f"Nothing was touched.")
            self._detail.setPlainText("\n".join(
                [f"missing: {name}" for name in verified["missing"]]
                + [f"changed: {name}" for name in verified["changed"]]))
            return {"ok": False, "verified": verified}

        self._verdict.setText(
            f"Intact: {verified['name'] or verified['component']} "
            f"{verified['version']}, {verified['files']} file(s), every one the size and digest "
            f"the bundle says.")
        try:
            update_plan = component_update.plan(self.target, folder)
        except component_update.ComponentError as exc:
            self._verdict.setText(f"Intact, but it cannot be applied: {exc}")
            self._detail.clear()
            return {"ok": False, "verified": verified, "error": str(exc)}
        self._plan = update_plan
        self._detail.setPlainText(self.describe(update_plan))
        return {"ok": True, "verified": verified, "plan": update_plan}

    @staticmethod
    def describe(update_plan: dict) -> str:
        """The plan in the words a person reads before deciding."""
        lines = [
            f"component: {update_plan['component']}",
            f"version: {update_plan.get('from_version') or '(not installed)'} -> "
            f"{update_plan['to_version']}",
            f"added: {len(update_plan['added'])}",
            f"replaced: {len(update_plan['replaced'])}",
            f"unchanged: {len(update_plan['unchanged'])}",
        ]
        if update_plan.get("absent"):
            lines.append(f"stays as it is, not carried by this bundle: {len(update_plan['absent'])}")
        for path in update_plan["replaced"][:10]:
            lines.append(f"  replace {path}")
        if len(update_plan["replaced"]) > 10:
            lines.append(f"  ... and {len(update_plan['replaced']) - 10} more replaced")
        for path in update_plan["added"][:10]:
            lines.append(f"  add     {path}")
        if len(update_plan["added"]) > 10:
            lines.append(f"  ... and {len(update_plan['added']) - 10} more added")
        lines.append("")
        lines.append("Nothing has been applied. Applying replaces files, and it is not done "
                     "from this screen.")
        return "\n".join(lines)

    def verdict(self) -> str:
        return self._verdict.text()

    def detail(self) -> str:
        return self._detail.toPlainText()

    def plan(self) -> dict | None:
        return self._plan
