"""The character in the corner while results open in front of it.

Ahmed asked for this in his own words: when the assistant answers a search, the character he chose
- avatar or hologram - shrinks and sits in the right corner of the screen, stays there, and the
result pages open in front of it with text and pictures, and he can move between them and clear
them.

So this is two things side by side and one rule between them: the character is small, in the
corner, and it does not grow back when pages open or close - it is the frame, not another page.
The pages are the thing that changes: a title, the text, a picture if there is one, one page at a
time, and a way to go to the next one or clear them all.

What it does not pretend to do: it does not draw a 3D avatar. The panel shows the character's
picture when one is given and its name when it is not, and the 3D rendering stays where it already
lives, in the avatar studio. A missing or unreadable picture leaves the name rather than a broken
box, because a broken box in the corner is worse than a name.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from core.i18n import t
from gui.theme import current_palette

CORNER_WIDTH = 170
CORNER_HEIGHT = 210


@dataclass
class Page:
    """One result page: a title, the text, and a picture if there is one."""

    title: str
    text: str = ""
    image: str = ""

    def __post_init__(self):
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("a page says what it is about")


class CornerCompanion(QDialog):
    """The character in the right corner, and the result pages in front of it."""

    def __init__(self, *, character="", picture="", pages=(), avatar=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("corner.title"))
        # Ahmed, 31 Dec: the tabs open in his real browser, so the character has to stay visible
        # over that window - it is the frame the pages are opened from, not something the browser
        # covers. Always-on-top is what makes that true instead of hopeful.
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self._pages = [page if isinstance(page, Page) else Page(**page) for page in (pages or ())]
        self._index = 0 if self._pages else -1
        self._character = str(character or "")

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(8, 8, 8, 8)

        self._front = QWidget()
        self._front_layout = QVBoxLayout(self._front)
        self._title = QLabel("")
        self._title.setWordWrap(True)
        heading = self._title.font()
        heading.setBold(True)
        heading.setPointSize(max(11, heading.pointSize() + 2))
        self._title.setFont(heading)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._body = QLabel("")
        self._body.setWordWrap(True)
        self._body.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._scroll.setWidget(self._body)
        self._scroll.setMinimumHeight(90)
        self._picture = QLabel("")
        self._picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._front_layout.addWidget(self._title)
        self._front_layout.addWidget(self._picture)
        self._front_layout.addWidget(self._scroll, 1)

        controls = QHBoxLayout()
        self._next_button = QPushButton(t("corner.next"))
        self._next_button.clicked.connect(self.next_page)
        self._clear_button = QPushButton(t("corner.clear"))
        self._clear_button.clicked.connect(self.clear_pages)
        controls.addWidget(self._next_button)
        controls.addWidget(self._clear_button)
        self._front_layout.addLayout(controls)

        self._layout.addWidget(self._front, 1)

        self._corner = QWidget()
        self._corner.setFixedSize(CORNER_WIDTH, CORNER_HEIGHT)
        corner_layout = QVBoxLayout(self._corner)
        corner_layout.setContentsMargins(0, 0, 0, 0)
        self._avatar = QLabel("")
        self._avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._avatar.setFixedSize(CORNER_WIDTH, CORNER_HEIGHT - 40)
        self._name = QLabel(self._character)
        self._name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # The character itself when the caller can hand it over: same widget, same renderer, just
        # small in this window. A picture of the character is the fallback, and the screen says
        # which one is showing so nobody has to guess.
        self._real_avatar = avatar
        if avatar is not None:
            avatar.setFixedSize(CORNER_WIDTH, CORNER_HEIGHT - 40)
            avatar.setParent(self._corner)
            avatar.show()
            corner_layout.addWidget(avatar)
            self._avatar.setVisible(False)
        else:
            corner_layout.addWidget(self._avatar)
        corner_layout.addWidget(self._name)
        self._set_picture(picture)
        self._layout.addWidget(self._corner, 0, Qt.AlignmentFlag.AlignRight
                               | Qt.AlignmentFlag.AlignTop)

        self._apply_palette()
        self._render()

    # -- colour ------------------------------------------------------------
    def _apply_palette(self) -> None:
        """Wear the interface's colours, so changing the accent changes this window too.

        Ahmed, 31 Dec: the corner window looked the same whatever colour the interface was, because
        it used plain Qt styling and no palette at all. The stylesheet is built from the palette's
        own hex values, which is also what lets gui.theme.retheme_all_widgets rewrite it live when
        the accent changes - it replaces those exact strings in every widget's stylesheet.
        """
        c = current_palette()
        self.setStyleSheet(
            f"QDialog {{ background: {c['BG']}; border: 1px solid {c['BORDER_A']}; }}"
            f"QLabel {{ color: {c['TEXT']}; }}"
            f"QScrollArea {{ border: 1px solid {c['BORDER_A']}; background: {c['PANEL']}; }}"
            f"QPushButton {{ color: {c['TEXT']}; background: {c['PRI_GHO']};"
            f" border: 1px solid {c['PRI']}; padding: 4px 10px; }}"
            f"QPushButton:hover {{ background: {c['PRI_DIM']}; color: {c['WHITE']}; }}"
        )
        title = self._title.font()
        title.setBold(True)
        self._title.setFont(title)

    # -- the picture in the corner -----------------------------------------
    def _set_picture(self, picture) -> None:
        path = Path(picture) if picture else None
        if path is not None and path.is_file():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                self._avatar.setPixmap(pixmap.scaled(CORNER_WIDTH, CORNER_HEIGHT - 40,
                                                     Qt.AspectRatioMode.KeepAspectRatio,
                                                     Qt.TransformationMode.SmoothTransformation))
                return
        self._avatar.setText(self._character or t("corner.no_character"))

    # -- the pages in front ------------------------------------------------
    def _render(self) -> None:
        if self._index < 0 or not self._pages:
            self._title.setText(t("corner.no_pages"))
            self._body.setText("")
            self._picture.setPixmap(QPixmap())
            self._picture.setText("")
            return
        page = self._pages[self._index]
        self._title.setText(page.title)
        self._body.setText(page.text)
        image = Path(page.image) if page.image else None
        if image is not None and image.is_file():
            pixmap = QPixmap(str(image))
            if not pixmap.isNull():
                self._picture.setPixmap(pixmap.scaled(420, 260,
                                                      Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))
                return
        self._picture.setPixmap(QPixmap())
        self._picture.setText("")

    def next_page(self) -> int:
        if not self._pages:
            return -1
        self._index = (self._index + 1) % len(self._pages)
        self._render()
        return self._index

    def clear_pages(self) -> None:
        """Close the pages; the character stays in its corner, where it was."""
        self._pages = []
        self._index = -1
        self._render()

    # -- what the window can be asked --------------------------------------
    def pages(self) -> list:
        return [{"title": page.title, "text": page.text, "image": page.image}
                for page in self._pages]

    def showing(self) -> int:
        return self._index

    def showing_real_avatar(self) -> bool:
        """True when the character itself is in this window, not a picture of it."""
        return self._real_avatar is not None

    def corner_size(self) -> tuple:
        return (self._corner.width(), self._corner.height())

    def corner_picture(self) -> str:
        return "picture" if self._avatar.pixmap() and not self._avatar.pixmap().isNull() \
            else self._avatar.text()

    def title_text(self) -> str:
        return self._title.text()

    def body_text(self) -> str:
        return self._body.text()
