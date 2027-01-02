"""Checking the assistant's last answer against what the person said it must do.

`core.quality_eval` could score an answer against a case and name what was missing or said that should
not be; nothing ever asked it. Ahmed's rule of 31 Dec makes that a fault, so this is its reachable end:
SETUP > CHECK THE LAST ANSWER scores the last reply in the conversation against the cases the person
keeps in `quality_cases.json`.

It does not invent a case. With no cases file the screen says so and shows the shape the file takes,
because a score against a case nobody wrote measures nothing.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QVBoxLayout,
)

from core import i18n, quality_eval
from core.i18n import count_form, t
from gui.bidi import align_text_box, isolate

#: How many cases there are, in the form the number takes. A key built by joining strings is a key
#: the word gate cannot check, so the four are named here in full.
FOUND_KEYS = {
    "one": "quality.found.one",
    "two": "quality.found.two",
    "few": "quality.found.few",
    "many": "quality.found.many",
}


class QualityScreen(QDialog):
    """One answer, one case, and what the case says about the answer."""

    def __init__(self, *, cases_path=None, answer: str = "", parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("quality.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(560)
        self._path = Path(cases_path) if cases_path else None
        self._answer = str(answer or "")
        self._cases = []
        self._score = None

        layout = QVBoxLayout(self)
        self._headline = QLabel("")
        self._headline.setWordWrap(True)
        layout.addWidget(self._headline)

        self._picker = QComboBox()
        layout.addWidget(self._picker)

        self._detail = QPlainTextEdit()
        self._detail.setReadOnly(True)
        self._detail.setFixedHeight(180)
        align_text_box(self._detail)
        layout.addWidget(self._detail)

        add = QHBoxLayout()
        self._new_name = QLineEdit()
        self._new_name.setPlaceholderText(t("quality.case_name_hint"))
        self._new_name.setAccessibleName(t("quality.case_name"))
        self._new_points = QLineEdit()
        self._new_points.setPlaceholderText(t("quality.points_hint"))
        self._new_points.setAccessibleName(t("quality.points"))
        self._new_forbidden = QLineEdit()
        self._new_forbidden.setPlaceholderText(t("quality.forbidden_hint"))
        self._new_forbidden.setAccessibleName(t("quality.forbidden_words"))
        self._add = QPushButton(t("quality.add"))
        self._add.setAccessibleName(t("quality.add_name"))
        self._add.setAccessibleDescription(t("quality.add_description"))
        self._add.clicked.connect(self.add_case_from_fields)
        for widget in (self._new_name, self._new_points, self._new_forbidden, self._add):
            add.addWidget(widget)
        layout.addLayout(add)

        row = QHBoxLayout()
        self._check = QPushButton(t("quality.check"))
        self._check.clicked.connect(self.check)
        self._reload = QPushButton(t("quality.reload"))
        self._reload.clicked.connect(self.load)
        self._close = QPushButton(t("quality.close"))
        self._close.clicked.connect(self.accept)
        for button in (self._check, self._reload, self._close):
            row.addWidget(button)
        layout.addLayout(row)

        self.load()

    # -- the cases ---------------------------------------------------------
    def load(self) -> int:
        """Read the cases file again and fill the picker. Returns how many cases there are."""
        self._picker.clear()
        self._cases = []
        if self._path is None:
            self._headline.setText(t("quality.no_path"))
            return 0
        try:
            self._cases = quality_eval.load_cases(self._path)
        except quality_eval.QualityError as exc:
            self._headline.setText(t("quality.bad_file") + ": " + isolate(str(exc)))
            return 0
        if not self._cases:
            self._headline.setText(t("quality.no_cases", path=isolate(self._path)))
            return 0
        for case in self._cases:
            self._picker.addItem(case.name)
        self._headline.setText(t(FOUND_KEYS[count_form(len(self._cases))],
                                 count=len(self._cases)))
        return len(self._cases)

    def add_case_from_fields(self) -> dict:
        """Take what is typed above and write it into the cases file, or say why not."""
        return self.add_case(self._new_name.text(), self._new_points.text(),
                             self._new_forbidden.text())

    def add_case(self, name: str, points: str, forbidden: str = "") -> dict:
        """Add one case to the file, with the same validation a hand-written file gets.

        The file is the source of truth: this reads it, refuses a name that is already there, and
        writes the whole list back atomically. A case that fails validation writes nothing.
        """
        if self._path is None:
            self._detail.setPlainText(t("quality.no_path"))
            return {"ok": False, "error": "no cases file to write to"}
        split = [part.strip() for part in str(points or "").split("|")]
        try:
            case = quality_eval.Case(
                name=str(name or "").strip(),
                points=tuple(part for part in split if part),
                forbidden=tuple(part.strip() for part in str(forbidden or "").split("|")
                                if part.strip()))
            quality_eval.add_case(self._path, case)
        except quality_eval.QualityError as exc:
            self._detail.setPlainText(t("quality.not_saved", why=isolate(str(exc))))
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._detail.setPlainText(t("quality.not_saved", why=isolate(str(exc))))
            return {"ok": False, "error": str(exc)}
        self.load()
        index = self._picker.findText(case.name)
        if index >= 0:
            self._picker.setCurrentIndex(index)
        self._new_name.clear()
        self._new_points.clear()
        self._new_forbidden.clear()
        self._detail.setPlainText(t("quality.saved", name=isolate(case.name),
                                    path=isolate(self._path)))
        return {"ok": True, "name": case.name, "path": str(self._path)}

    # -- the check ---------------------------------------------------------
    def check(self):
        """Score the answer against the chosen case, and say what it missed or should not have said."""
        if not self._cases or self._picker.currentIndex() < 0:
            return None
        case = self._cases[self._picker.currentIndex()]
        try:
            scored = quality_eval.score(case, self._answer)
        except quality_eval.QualityError as exc:
            self._detail.setPlainText(isolate(str(exc)))
            return None
        self._score = scored
        passed = scored.passed(case.threshold)
        lines = [t("quality.passed") if passed else t("quality.failed"),
                 t("quality.score_line", score=isolate(f"{scored.score:.0%}"),
                   threshold=isolate(f"{case.threshold:.0%}"))]
        if not scored.answered:
            lines.append(t("quality.no_answer"))
        if scored.missing:
            lines.append(t("quality.missing") + ": " + isolate(" | ".join(scored.missing)))
        if scored.said_forbidden:
            lines.append(t("quality.forbidden") + ": "
                         + isolate(" | ".join(scored.said_forbidden)))
        self._detail.setPlainText("\n".join(lines))
        return scored

    def score(self):
        return self._score

    def headline(self) -> str:
        return self._headline.text()

    def detail(self) -> str:
        return self._detail.toPlainText()
