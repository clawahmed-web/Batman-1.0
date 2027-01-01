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
    QLineEdit, QListWidget,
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

    def __init__(self, *, character="", picture="", pages=(), avatar=None, asker=None, parent=None):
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

        # The results as a list you can press, so the page in front is a choice and not only a
        # queue: pressing a title shows that page.
        self._index_list = QListWidget()
        self._index_list.setMaximumHeight(84)
        self._index_list.setAccessibleName("Result pages")
        self._index_list.currentRowChanged.connect(self.show_page)
        self._front_layout.addWidget(self._index_list)

        controls = QHBoxLayout()
        self._next_button = QPushButton(t("corner.next"))
        self._next_button.clicked.connect(self.next_page)
        self._clear_button = QPushButton(t("corner.clear"))
        self._clear_button.clicked.connect(self.clear_pages)
        controls.addWidget(self._next_button)
        controls.addWidget(self._clear_button)
        self._front_layout.addLayout(controls)

        # A question about the page in front. The asker is handed in by the caller, so this panel
        # never reaches for a model on its own and a test can answer for it.
        self._asker = asker
        self._question = QLineEdit()
        self._question.setPlaceholderText(t("corner.ask_here"))
        self._question.setAccessibleName("Ask about this page")
        self._ask_button = QPushButton(t("corner.ask"))
        self._ask_button.setAccessibleName("Ask about the page in front")
        self._ask_button.setEnabled(callable(asker))
        if not callable(asker):
            self._ask_button.setToolTip(t("corner.no_model"))
        self._ask_button.clicked.connect(self.ask_about_page)
        ask_row = QHBoxLayout()
        ask_row.addWidget(self._question, 1)
        ask_row.addWidget(self._ask_button)
        self._front_layout.addLayout(ask_row)
        self._answer = QLabel("")
        self._answer.setWordWrap(True)
        self._answer.setAccessibleName("Answer about this page")
        self._front_layout.addWidget(self._answer)

        # Which tab holds this result, and a way to put it in front of the character. Ahmed asked
        # for the results to open in front of the small character: a real tab somewhere else in the
        # browser is not "in front of it" unless the corner says where it is and can bring it back.
        self._notice = QLabel("")
        self._notice.setWordWrap(True)
        self._notice.setAccessibleName("Where the result is open")
        self._notice.setVisible(False)
        self._front_layout.addWidget(self._notice)
        self._show_tab_button = QPushButton(t("corner.show_tab"))
        self._show_tab_button.setAccessibleName("Bring the tab holding this result to the front")
        self._show_tab_button.setVisible(False)
        self._show_tab_button.clicked.connect(self.show_noticed_tab)
        self._front_layout.addWidget(self._show_tab_button)
        self._notice_tab = ""
        self._on_show_tab = None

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
        self._fill_index()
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
            # The result list and the question box were plain Qt widgets, so they came out white on
            # a dark panel. They wear the palette like everything else here.
            f"QListWidget {{ color: {c['TEXT']}; background: {c['PANEL']};"
            f" border: 1px solid {c['BORDER_A']}; }}"
            f"QListWidget::item:selected {{ background: {c['PRI_DIM']}; color: {c['WHITE']}; }}"
            f"QLineEdit {{ color: {c['TEXT']}; background: {c['PANEL']};"
            f" border: 1px solid {c['BORDER_A']}; padding: 3px 6px; }}"
            f"QLineEdit:focus {{ border: 1px solid {c['PRI']}; }}"
        )
        # The page body is a label inside a scroll area, and a label keeps its own background unless
        # it is told: it was drawing a white block on the dark panel.
        self._body.setStyleSheet(f"background: {c['PANEL']}; color: {c['TEXT']};"
                                 f" border: none;")
        self._scroll.viewport().setStyleSheet(f"background: {c['PANEL']};")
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
        # No picture: say that, rather than repeating the name the label below already carries -
        # the character's name appeared twice in the corner, which reads as a drawing fault.
        self._avatar.setText(t("corner.no_picture"))

    # -- the pages in front ------------------------------------------------
    def _fill_index(self) -> None:
        """The titles, once, so a press on one shows that page."""
        self._index_list.blockSignals(True)
        self._index_list.clear()
        for page in self._pages:
            self._index_list.addItem(page.title)
        if 0 <= self._index < len(self._pages):
            self._index_list.setCurrentRow(self._index)
        self._index_list.blockSignals(False)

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

    def show_page(self, index: int) -> int:
        """Show one page by its place in the list, or refuse an index that is not there."""
        if not self._pages:
            return -1
        if not isinstance(index, int) or index < 0 or index >= len(self._pages):
            return self._index
        self._index = index
        if self._index_list.currentRow() != index:
            self._index_list.blockSignals(True)
            self._index_list.setCurrentRow(index)
            self._index_list.blockSignals(False)
        self._render()
        return self._index

    def current_page(self):
        if 0 <= self._index < len(self._pages):
            return self._pages[self._index]
        return None

    def ask_about_page(self, question: str = "") -> dict:
        """Ask about the page in front, and show the answer or the reason there is none."""
        from core import page_qa

        page = self.current_page()
        if page is None:
            return {"ok": False, "answer": "", "error": t("corner.no_page")}
        text = question or self._question.text()
        try:
            result = page_qa.ask(self._asker, text, page)
        except page_qa.PageQuestionError as exc:
            self._answer.setText(str(exc))
            return {"ok": False, "answer": "", "error": str(exc)}
        self._answer.setText(t("corner.asking") if result.get("pending")
                             else (result["answer"] or result["error"]))
        return result

    def notice(self, text: str, tab_id: str = "", on_show_tab=None) -> None:
        """Say where the result is open, and offer to bring that tab to the front.

        The callback is handed in by the caller so this window never drives a browser itself: the
        screen says what is true and the window decides what a click does.
        """
        self._notice_tab = str(tab_id or "")
        self._on_show_tab = on_show_tab if callable(on_show_tab) else None
        self._notice.setText(str(text or ""))
        self._notice.setVisible(bool(str(text or "").strip()))
        self._show_tab_button.setVisible(bool(self._notice_tab) and self._on_show_tab is not None)
        self._apply_palette()

    def notice_text(self) -> str:
        return self._notice.text()

    def noticed_tab(self) -> str:
        return self._notice_tab

    def show_noticed_tab(self) -> dict:
        """Ask the caller to bring the tab it named to the front."""
        if not self._notice_tab or self._on_show_tab is None:
            return {"ok": False, "why": "no tab to show"}
        try:
            self._on_show_tab(self._notice_tab)
        except Exception as exc:                        # noqa: BLE001 — the corner says why
            self._notice.setText(f"The tab was not brought to the front: {exc}")
            return {"ok": False, "why": str(exc)}
        self._notice.setText(f"Brought to the front: tab {self._notice_tab}")
        return {"ok": True, "tab": self._notice_tab}

    def show_answer(self, text: str) -> None:
        """Land an answer that arrived from a worker thread."""
        self._answer.setText(str(text or ""))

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
