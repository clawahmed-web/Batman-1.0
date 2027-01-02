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

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit,
                             QPushButton, QVBoxLayout)

from core import component_update, i18n
from core.i18n import t


class UpdateScreen(QDialog):
    """Verify an update bundle and say what it would change. It changes nothing."""

    def __init__(self, *, target=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("update.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(640)
        if target is None:
            from core import paths
            target = paths.app_dir()
        self.target = Path(target)
        self._bundle = None
        self._plan = None

        layout = QVBoxLayout(self)

        head = QLabel(t("update.head"))
        head.setWordWrap(True)
        layout.addWidget(head)

        row = QHBoxLayout()
        self._choose = QPushButton(t("update.choose"))
        self._choose.setAccessibleName(t("update.choose_accessible"))
        self._choose.clicked.connect(self._choose_bundle)
        row.addWidget(self._choose)
        layout.addLayout(row)

        self._verdict = QLabel("")
        self._verdict.setWordWrap(True)
        self._verdict.setAccessibleName(t("update.verdict_accessible"))
        layout.addWidget(self._verdict)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setMinimumHeight(220)
        self._detail.setAccessibleName(t("update.detail_accessible"))
        if i18n.current() == "ar":
            # The plan is one line per fact, each starting with a file path - a right-to-left
            # paragraph would reverse the path against its label, so only the alignment moves.
            option = self._detail.document().defaultTextOption()
            option.setAlignment(Qt.AlignmentFlag.AlignRight)
            option.setTextDirection(Qt.LayoutDirection.LeftToRight)
            self._detail.document().setDefaultTextOption(option)
        layout.addWidget(self._detail)

        close_btn = QPushButton(t("update.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

    def _choose_bundle(self) -> dict:
        folder = QFileDialog.getExistingDirectory(self, t("update.choose_title"))
        if not folder:
            return {"ok": False, "cancelled": True}
        return self.check(folder)

    def check(self, folder) -> dict:
        """Verify the bundle and show the plan, or say why it cannot be trusted."""
        try:
            verified = component_update.verify_bundle(folder)
        except component_update.ComponentError as exc:
            self._verdict.setText(t("update.refused", error=str(exc)))
            self._detail.clear()
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._verdict.setText(t("update.refused", error=str(exc)))
            self._detail.clear()
            return {"ok": False, "error": str(exc)}

        self._bundle = verified
        if not verified["ok"]:
            self._verdict.setText(
                t("update.refused_counts", files=verified["files"],
                  missing=len(verified["missing"]), changed=len(verified["changed"])))
            self._detail.setPlainText("\n".join(
                [t("update.missing_line", name=name) for name in verified["missing"]]
                + [t("update.changed_line", name=name) for name in verified["changed"]]))
            return {"ok": False, "verified": verified}

        self._verdict.setText(
            t("update.intact", name=verified["name"] or verified["component"],
              version=verified["version"], files=verified["files"]))
        try:
            update_plan = component_update.plan(self.target, folder)
        except component_update.ComponentError as exc:
            self._verdict.setText(t("update.intact_no_apply", error=str(exc)))
            self._detail.clear()
            return {"ok": False, "verified": verified, "error": str(exc)}
        self._plan = update_plan
        self._detail.setPlainText(self.describe(update_plan))
        return {"ok": True, "verified": verified, "plan": update_plan}

    @staticmethod
    def describe(update_plan: dict) -> str:
        """The plan in the words a person reads before deciding."""
        lines = [
            t("update.plan_component", component=update_plan["component"]),
            t("update.plan_version",
              from_version=update_plan.get("from_version") or t("update.not_installed"),
              to_version=update_plan["to_version"]),
            t("update.plan_added", count=len(update_plan["added"])),
            t("update.plan_replaced", count=len(update_plan["replaced"])),
            t("update.plan_unchanged", count=len(update_plan["unchanged"])),
        ]
        if update_plan.get("absent"):
            lines.append(t("update.plan_absent", count=len(update_plan["absent"])))
        for path in update_plan["replaced"][:10]:
            lines.append(t("update.plan_replace_line", path=path))
        if len(update_plan["replaced"]) > 10:
            lines.append(t("update.plan_more_replaced", count=len(update_plan["replaced"]) - 10))
        for path in update_plan["added"][:10]:
            lines.append(t("update.plan_add_line", path=path))
        if len(update_plan["added"]) > 10:
            lines.append(t("update.plan_more_added", count=len(update_plan["added"]) - 10))
        lines.append("")
        lines.append(t("update.plan_nothing_applied"))
        return "\n".join(lines)

    def verdict(self) -> str:
        return self._verdict.text()

    def detail(self) -> str:
        return self._detail.toPlainText()

    def plan(self) -> dict | None:
        return self._plan
