"""gui/overlays.py — Panels that open over the HUD: setup, customise, plugins, confirm, audio, memory, remote.

Split out of ui.py in Mark LVII; behaviour unchanged."""
from __future__ import annotations

import json
import html
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

from PyQt6.QtCore import (
    QEasingCurve, QLineF, QMimeData, QObject, QParallelAnimationGroup, QPointF,
    QPoint, QPropertyAnimation, QRect, QRectF, QSize, QSizeF, Qt, QTimer,
    QUrl, pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QDragEnterEvent, QDropEvent, QFont,
    QFontDatabase, QKeySequence, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QInputDialog,
    QListWidget, QListWidgetItem, QMessageBox, QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QGraphicsScene, QGraphicsView, QGraphicsPixmapItem,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar, QSlider,
)

from gui.theme import (
    C,
    DEFAULT_UI_COLOR,
    _OS,
    qcol,
)

from gui.style import hud_font, scroll_css


class SetupOverlay(QWidget):
    done = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("BATMAN first-run setup")
        self.setAccessibleDescription(
            "Initial setup for BATMAN. Choose an operating system and either configure a Gemini API key or continue with a local model."
        )
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            SetupOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)

        detected = {"darwin": "mac", "windows": "windows"}.get(
            _OS.lower(), "linux"
        )
        self._sel_os = detected

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 22, 30, 22)
        layout.setSpacing(8)

        def _lbl(txt, font_size=9, bold=False, color=C.PRI,
                 align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt)
            w.setAlignment(align)
            w.setFont(hud_font(font_size,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            return w

        title = _lbl("◈  INITIALISATION REQUIRED", 13, True)
        title.setAccessibleName("First-run setup heading")
        layout.addWidget(title)
        subtitle = _lbl("Configure BATMAN before first boot.", 9, color=C.PRI_DIM)
        subtitle.setAccessibleName("First-run setup instructions")
        layout.addWidget(subtitle)
        layout.addSpacing(6)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep)
        layout.addSpacing(4)

        key_label = _lbl("GEMINI API KEY", 8, color=C.TEXT_DIM,
                         align=Qt.AlignmentFlag.AlignLeft)
        key_label.setAccessibleName("Gemini API key field label")
        layout.addWidget(key_label)
        self._key_input = QLineEdit()
        self._key_input.setAccessibleName("Gemini API key")
        self._key_input.setAccessibleDescription(
            "Optional cloud-provider credential. The value is hidden while typing. Leave this empty to use the local-model option."
        )
        self._key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._key_input.setPlaceholderText("AIza…")
        self._key_input.setFont(hud_font(10))
        self._key_input.setFixedHeight(32)
        self._key_input.setStyleSheet(f"""
            QLineEdit {{
                background: #000d12; color: {C.TEXT};
                border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px;
            }}
            QLineEdit:focus {{ border: 1px solid {C.PRI}; }}
        """)
        layout.addWidget(self._key_input)
        layout.addSpacing(12)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER};"); layout.addWidget(sep2)
        layout.addSpacing(4)

        os_label = _lbl("OPERATING SYSTEM", 8, color=C.TEXT_DIM,
                        align=Qt.AlignmentFlag.AlignLeft)
        os_label.setAccessibleName("Operating system selection heading")
        layout.addWidget(os_label)
        det_name = {"windows": "Windows", "mac": "macOS", "linux": "Linux"}[detected]
        detected_label = _lbl(f"Auto-detected: {det_name}", 8, color=C.ACC2,
                               align=Qt.AlignmentFlag.AlignLeft)
        detected_label.setAccessibleName("Detected operating system")
        detected_label.setAccessibleDescription(
            "Operating system detected automatically. You can choose a different option below."
        )
        layout.addWidget(detected_label)
        self._detected_label = detected_label

        os_row = QHBoxLayout(); os_row.setSpacing(6)
        self._os_btns: dict[str, QPushButton] = {}
        for key, label in [("windows","⊞  Windows"),("mac","  macOS"),("linux","🐧  Linux")]:
            btn = QPushButton(label)
            btn.setAccessibleName(f"Select {label.strip(' ⊞🐧')}")
            btn.setAccessibleDescription(
                f"Choose {label.strip(' ⊞🐧')} as the operating system for this BATMAN installation."
            )
            btn.setCheckable(True)
            btn.setFont(hud_font(9, QFont.Weight.Bold))
            btn.setFixedHeight(32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, k=key: self._sel(k))
            os_row.addWidget(btn)
            self._os_btns[key] = btn
        layout.addLayout(os_row)
        self._sel(detected)
        layout.addSpacing(12)

        self._status_label = _lbl(
            "", 8, color=C.RED, align=Qt.AlignmentFlag.AlignLeft
        )
        self._status_label.setAccessibleName("First-run setup validation status")
        self._status_label.setAccessibleDescription("No setup validation message.")
        self._status_label.setWordWrap(True)
        layout.addWidget(self._status_label)

        init_btn = QPushButton("▸  INITIALISE SYSTEMS")
        init_btn.setAccessibleName("Initialize BATMAN")
        init_btn.setAccessibleDescription(
            "Save the Gemini API key and operating system selection, then complete first-run setup."
        )
        init_btn.setFont(hud_font(10, QFont.Weight.Bold))
        init_btn.setFixedHeight(36)
        init_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        init_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{
                background: {C.PRI_GHO}; border: 1px solid {C.PRI};
            }}
        """)
        init_btn.clicked.connect(self._submit)
        layout.addWidget(init_btn)

        # Gemini is not required. Somebody running a model on their own machine,
        # or out of free quota, has to be able to start without a key.
        local_btn = QPushButton("NO KEY — USE A LOCAL MODEL")
        local_btn.setAccessibleName("Continue without API key using a local model")
        local_btn.setAccessibleDescription(
            "Skip cloud credentials and complete setup with a locally hosted model."
        )
        local_btn.setFont(hud_font(9, QFont.Weight.Bold))
        local_btn.setFixedHeight(30)
        local_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        local_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
        """)
        local_btn.clicked.connect(lambda: self.done.emit("", self._sel_os))
        layout.addWidget(local_btn)

    def _sel(self, key: str):
        self._sel_os = key
        pal = {"windows":(C.PRI,"#001a22"),"mac":(C.ACC2,"#1a1400"),"linux":(C.GREEN,"#001a0d")}
        for k, btn in self._os_btns.items():
            btn.setChecked(k == key)
            btn.setAccessibleDescription(
                f"{'Selected' if k == key else 'Not selected'}. Choose {k} as the operating system for this BATMAN installation."
            )
            if k == key:
                fg, bg = pal[k]
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {fg}; color: {bg};
                        border: none; border-radius: 3px; font-weight: bold;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: #000d12; color: {C.TEXT_DIM};
                        border: 1px solid {C.BORDER}; border-radius: 3px;
                    }}
                    QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
                """)

    def _set_setup_status(self, text: str, description: str | None = None) -> None:
        """Keep first-run validation feedback visible and accessible."""
        self._status_label.setText(text)
        self._status_label.setAccessibleDescription(description or text or "No setup validation message.")

    def _submit(self):
        key = self._key_input.text().strip()
        if not key:
            self._key_input.setStyleSheet(
                self._key_input.styleSheet() +
                f" QLineEdit {{ border: 1px solid {C.RED}; }}"
            )
            self._set_setup_status(
                "API KEY REQUIRED TO INITIALISE",
                "The Gemini API key is empty. Enter a key or choose the separate local-model option to continue without cloud credentials.",
            )
            self._key_input.setFocus()
            return
        self._set_setup_status("", "API key supplied. First-run setup is being submitted.")
        self.done.emit(key, self._sel_os)


class HueWheel(QWidget):
    """
    Circular colour picker. The user drags the handle (small white circle)
    around the wheel to choose from ALL hues. The filled circle in the centre
    is a live preview of the selected colour.
    """

    hue_picked    = pyqtSignal(str)   # while dragging (live)
    hue_committed = pyqtSignal(str)   # when the handle is released

    _RING = 16   # ring thickness (px)

    def __init__(self, initial_hex: str = DEFAULT_UI_COLOR, parent=None):
        super().__init__(parent)
        self.setFixedSize(148, 148)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("UI hue color wheel")
        self.setAccessibleDescription(
            "Choose the interface hue. Use Left/Right or Up/Down to adjust; hold Shift for larger steps; press Enter or Space to preview the selected color."
        )
        self._hue  = 0.53
        self._drag = False
        self.set_color(initial_hex)

    # ── API ──────────────────────────────────────────────────────────────────
    def color(self) -> str:
        return QColor.fromHsvF(self._hue, 1.0, 1.0).name()

    def set_color(self, hex_str: str):
        c = QColor((hex_str or "").strip())
        if c.isValid() and c.hsvHueF() >= 0:
            self._hue = c.hsvHueF()
            self.update()
            self._sync_accessible_description()

    def _sync_accessible_description(self):
        self.setAccessibleDescription(
            f"Current color {self.color()}. Use Left/Right or Up/Down to adjust hue; hold Shift for larger steps; press Enter or Space to commit the color."
        )

    def keyPressEvent(self, event):
        key = event.key()
        step = 10.0 / 360.0 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1.0 / 360.0
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            self._hue = (self._hue - step) % 1.0
        elif key in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            self._hue = (self._hue + step) % 1.0
        elif key == Qt.Key.Key_Home:
            self._hue = 0.0
        elif key == Qt.Key.Key_End:
            self._hue = 359.0 / 360.0
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.hue_committed.emit(self.color())
            event.accept()
            return
        else:
            super().keyPressEvent(event)
            return
        self.update()
        self._sync_accessible_description()
        self.hue_picked.emit(self.color())
        event.accept()

    # ── geometry helpers ─────────────────────────────────────────────────────
    def _ring_rect(self) -> QRectF:
        m = self._RING / 2 + 3
        return QRectF(self.rect()).adjusted(m, m, -m, -m)

    def _hue_from_pos(self, pos: QPointF) -> float:
        c  = QRectF(self.rect()).center()
        dx = pos.x() - c.x()
        dy = c.y() - pos.y()          # screen y goes down — flip to math axis
        ang = math.atan2(dy, dx)      # [-π, π], counter-clockwise
        return (ang / (2 * math.pi)) % 1.0

    # ── drawing ──────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect   = self._ring_rect()
        center = rect.center()

        grad = QConicalGradient(center, 0)
        for i in range(0, 361, 20):
            grad.setColorAt(i / 360.0, QColor.fromHsvF((i % 360) / 360.0, 1.0, 1.0))
        p.setPen(QPen(QBrush(grad), self._RING))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect)

        # centre preview circle
        preview = QColor.fromHsvF(self._hue, 1.0, 1.0)
        inner   = rect.adjusted(30, 30, -30, -30)
        p.setPen(QPen(qcol(C.BORDER_B), 1))
        p.setBrush(QBrush(preview))
        p.drawEllipse(inner)

        # draggable handle
        r   = rect.width() / 2
        ang = self._hue * 2 * math.pi
        hx  = center.x() + r * math.cos(ang)
        hy  = center.y() - r * math.sin(ang)
        p.setPen(QPen(QColor("#00060a"), 2))
        p.setBrush(QBrush(QColor("#ffffff")))
        p.drawEllipse(QPointF(hx, hy), 7.5, 7.5)
        p.end()

    # ── fare ─────────────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        self._drag = True
        self._hue  = self._hue_from_pos(e.position())
        self.update()
        self._sync_accessible_description()
        self.hue_picked.emit(self.color())

    def mouseMoveEvent(self, e):
        if self._drag:
            self._hue = self._hue_from_pos(e.position())
            self.update()
            self._sync_accessible_description()
            self.hue_picked.emit(self.color())

    def mouseReleaseEvent(self, e):
        if self._drag:
            self._drag = False
            self.hue_committed.emit(self.color())



class PersonaLibraryDialog(QDialog):
    """Manage reusable saved personas without changing assistant or avatar state."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN · PERSONA LIBRARY")
        self.setModal(True)
        self.setMinimumSize(680, 520)
        self.setAccessibleName("Persona library")
        self.setAccessibleDescription(
            "Search, create, edit, import, detach and manage reusable assistant Personas without changing avatar, voice, identity or memory."
        )
        self.setStyleSheet(f"QDialog {{ background: {C.BG}; color: {C.TEXT}; }}")
        self._persona_id = None
        self._source_preset_id = ""
        self._loaded_snapshot = None
        self.selected_persona = None
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(8)

        title = QLabel("PERSONA LIBRARY  /  SAVED CHARACTERS")
        title.setAccessibleName("Saved Persona library")
        title.setFont(hud_font(12, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        root.addWidget(title)
        note = QLabel(
            "Personas store behavior and communication style only. They do not "
            "change an assistant's avatar, voice, identity or memory."
        )
        note.setWordWrap(True)
        note.setFont(hud_font(8))
        note.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        root.addWidget(note)

        self.search_input = QLineEdit()
        self.search_input.setAccessibleName("Search saved Personas")
        self.search_input.setAccessibleDescription("Filter the saved Persona list by name.")
        self.search_input.setObjectName("searchSavedPersonas")
        self.search_input.setPlaceholderText("Search saved personas…")
        self.search_input.setStyleSheet(
            f"QLineEdit {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; padding: 5px; }}"
        )
        root.addWidget(self.search_input)

        preset_row = QHBoxLayout()
        self.preset_picker = QComboBox()
        self.preset_picker.setAccessibleName("Choose built-in Persona preset")
        self.preset_picker.setAccessibleDescription("Select a built-in Persona preset to copy into your editable library.")
        self.preset_picker.setObjectName("builtInPersonaPicker")
        self.preset_picker.addItem("IMPORT A BUILT-IN PRESET…", "")
        from core.persona_presets import list_persona_presets
        for preset in list_persona_presets():
            self.preset_picker.addItem(f"{preset.display_name} — {preset.summary}", preset.id)
        self.import_preset_button = QPushButton("COPY TO LIBRARY")
        self.import_preset_button.setAccessibleName("Copy built-in Persona to library")
        self.import_preset_button.setAccessibleDescription("Copy the selected built-in preset into the editor so it can be customized and saved.")
        self.import_preset_button.setObjectName("copyBuiltInPersona")
        self.import_preset_button.setFixedHeight(30)
        self.import_preset_button.setStyleSheet(
            f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; "
            f"border: 1px solid {C.BORDER}; padding: 4px 10px; }}"
            f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}"
        )
        preset_row.addWidget(self.preset_picker, 2)
        preset_row.addWidget(self.import_preset_button, 1)
        root.addLayout(preset_row)

        columns = QHBoxLayout()
        self.persona_list = QListWidget()
        self.persona_list.setAccessibleName("Saved Personas")
        self.persona_list.setAccessibleDescription("Select a saved Persona to view and edit its name, description and instructions.")
        self.persona_list.setObjectName("savedPersonaList")
        self.persona_list.setMinimumWidth(190)
        self.persona_list.setStyleSheet(
            f"QListWidget {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; }} "
            f"QListWidget::item:selected {{ background: {C.PRI_GHO}; color: {C.PRI}; }}"
        )
        columns.addWidget(self.persona_list, 1)

        editor = QVBoxLayout()
        self.name_input = QLineEdit()
        self.name_input.setAccessibleName("Persona name")
        self.name_input.setAccessibleDescription("Enter the display name for this saved Persona.")
        self.name_input.setObjectName("savedPersonaName")
        self.name_input.setPlaceholderText("Persona name")
        self.description_input = QLineEdit()
        self.description_input.setAccessibleName("Persona description")
        self.description_input.setAccessibleDescription("Enter an optional short summary of this Persona.")
        self.description_input.setObjectName("savedPersonaDescription")
        self.description_input.setPlaceholderText("Short description (optional)")
        self.instructions_input = QTextEdit()
        self.instructions_input.setAccessibleName("Persona behavior instructions")
        self.instructions_input.setAccessibleDescription("Edit the behavior, tone and working-style instructions saved with this Persona.")
        self.instructions_input.setObjectName("savedPersonaInstructions")
        self.instructions_input.setPlaceholderText("Describe the persona's behavior, tone and working style…")
        self.instructions_input.setAcceptRichText(False)
        self.instructions_input.setMinimumHeight(260)
        field_style = (
            f"QLineEdit, QTextEdit {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 5px; }}"
        )
        for field in (self.name_input, self.description_input, self.instructions_input):
            field.setStyleSheet(field_style)
            editor.addWidget(field)
        columns.addLayout(editor, 2)
        root.addLayout(columns, 1)

        self.status_label = QLabel("Select a saved persona or create a new one.")
        self.status_label.setAccessibleName("Persona library status")
        self.status_label.setAccessibleDescription("Reports save, selection, link and delete outcomes for the Persona library.")
        self.status_label.setWordWrap(True)
        self.status_label.setFont(hud_font(8))
        self.status_label.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        root.addWidget(self.status_label)

        actions = QHBoxLayout()
        self.new_button = QPushButton("NEW")
        self.new_button.setAccessibleName("Create new Persona")
        self.new_button.setAccessibleDescription("Clear the editor and start a new saved Persona.")
        self.new_button.setObjectName("newSavedPersona")
        self.save_button = QPushButton("SAVE")
        self.save_button.setAccessibleName("Save Persona")
        self.save_button.setAccessibleDescription("Save the current Persona name, description and behavior instructions.")
        self.save_button.setObjectName("saveSavedPersona")
        self.delete_button = QPushButton("DELETE")
        self.delete_button.setAccessibleName("Delete saved Persona")
        self.delete_button.setAccessibleDescription("Delete the selected library entry after confirmation; linked assistant instruction copies are preserved.")
        self.delete_button.setObjectName("deleteSavedPersona")
        self.detach_button = QPushButton("DETACH LINKS")
        self.detach_button.setAccessibleName("Detach linked assistants")
        self.detach_button.setAccessibleDescription("Detach assistants linked to this Persona while preserving their copied instructions.")
        self.detach_button.setObjectName("detachLinkedAssistants")
        self.detach_button.setEnabled(False)
        self.use_button = QPushButton("USE PERSONA")
        self.use_button.setAccessibleName("Use selected Persona")
        self.use_button.setAccessibleDescription("Return the selected saved Persona to the assistant profile editor.")
        self.use_button.setObjectName("useSavedPersona")
        self.close_button = QPushButton("CLOSE")
        self.close_button.setAccessibleName("Close Persona library")
        self.close_button.setAccessibleDescription("Close the saved Persona library.")
        for button in (self.new_button, self.save_button, self.delete_button,
                       self.detach_button, self.use_button, self.close_button):
            button.setFont(hud_font(8, QFont.Weight.Bold))
            button.setFixedHeight(30)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(
                f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; "
                f"border: 1px solid {C.BORDER}; padding: 4px 10px; }}"
                f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}"
            )
            actions.addWidget(button)
        root.addLayout(actions)

        self.persona_list.currentItemChanged.connect(self._load_selected)
        self.search_input.textChanged.connect(self._filter_personas)
        self.import_preset_button.clicked.connect(self._import_builtin_preset)
        self.new_button.clicked.connect(self._new_persona)
        self.save_button.clicked.connect(self._save_persona)
        self.delete_button.clicked.connect(self._delete_persona)
        self.detach_button.clicked.connect(self._detach_linked_assistants)
        self.use_button.clicked.connect(self._use_persona)
        self.close_button.clicked.connect(self.reject)
        self._refresh_list()

    def _set_status(self, text: str, description: str | None = None) -> None:
        """Keep visible Persona Library outcomes and their spoken status synchronized."""
        self.status_label.setText(text)
        self.status_label.setAccessibleDescription(description or text)

    def _filter_personas(self, query):
        query = query.casefold().strip()
        for index in range(self.persona_list.count()):
            item = self.persona_list.item(index)
            item.setHidden(bool(query) and query not in item.text().casefold())
        self._refresh_persona_filter_accessibility()

    def _refresh_persona_filter_accessibility(self) -> None:
        """Describe the live saved-Persona search result count to assistive technology."""
        total = self.persona_list.count()
        visible = sum(
            1 for index in range(total)
            if not self.persona_list.item(index).isHidden()
        )
        query = self.search_input.text().strip()
        if query:
            description = f"{visible} of {total} saved Personas match the search {query!r}."
        elif total:
            description = f"{total} saved Personas are available. Search filters the list by name."
        else:
            description = (
                "No saved Personas are available. Create a new Persona or import a built-in preset."
            )
        self.persona_list.setAccessibleDescription(description)

    def _ask_unsaved_changes(self):
        box = QMessageBox(self)
        box.setWindowTitle("Unsaved Persona Changes")
        box.setText("This Persona has unsaved changes. Save them before continuing?")
        save_button = box.addButton("SAVE", QMessageBox.ButtonRole.AcceptRole)
        discard_button = box.addButton("DISCARD", QMessageBox.ButtonRole.DestructiveRole)
        cancel_button = box.addButton("CANCEL", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save_button)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_button:
            return "save"
        if clicked is discard_button:
            return "discard"
        return "cancel"

    def _has_unsaved_changes(self):
        if self._loaded_snapshot is None:
            return bool(
                self.name_input.text().strip()
                or self.description_input.text().strip()
                or self.instructions_input.toPlainText().strip()
            )
        return self._current_snapshot() != self._loaded_snapshot

    def _current_snapshot(self):
        return (
            self.name_input.text().strip(),
            self.description_input.text().strip(),
            self.instructions_input.toPlainText().strip(),
        )

    def _guard_unsaved_changes(self):
        if not self._has_unsaved_changes():
            return True
        choice = self._ask_unsaved_changes()
        if choice == "discard":
            return True
        if choice == "save":
            return self._save_persona()
        return False

    def _import_builtin_preset(self):
        if not self._guard_unsaved_changes():
            return
        from core.persona_presets import get_persona_preset
        preset_id = self.preset_picker.currentData()
        if not preset_id:
            QMessageBox.information(self, "Choose a preset", "Select a built-in preset to copy.")
            return
        preset = get_persona_preset(preset_id)
        self._persona_id = None
        self._source_preset_id = preset.id
        self._loaded_snapshot = None
        self.name_input.setText(preset.display_name)
        self.description_input.setText(preset.summary)
        self.instructions_input.setPlainText(preset.persona)
        self._set_status(
            f"BUILT-IN COPY · {preset.display_name} · Edit it, then SAVE to create your own copy."
        )

    def _refresh_list(self, select_id=None):
        from core.persona_library import list_saved_personas
        self.persona_list.blockSignals(True)
        self.persona_list.clear()
        selected = None
        for persona in list_saved_personas():
            item = QListWidgetItem(persona.name)
            item.setData(Qt.ItemDataRole.UserRole, persona.id)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, persona.name)
            source = (
                f"built-in preset {persona.source_preset_id}"
                if persona.source_preset_id else "custom or imported library entry"
            )
            summary = persona.description.strip() or "No short description is saved."
            item.setData(
                Qt.ItemDataRole.AccessibleDescriptionRole,
                f"Saved Persona {persona.name}. {summary} Source: {source}. "
                "Select to edit its behavior instructions. Persona data does not change the assistant avatar, voice, identity or memory.",
            )
            self.persona_list.addItem(item)
            if persona.id == select_id:
                selected = item
        self.persona_list.blockSignals(False)
        if selected is not None:
            self.persona_list.setCurrentItem(selected)
        elif self.persona_list.count():
            self.persona_list.setCurrentRow(0)
        else:
            self._new_persona()
        self._refresh_persona_filter_accessibility()

    def _load_selected(self, current, _previous=None):
        if current is None:
            return
        if not self._guard_unsaved_changes():
            self.persona_list.blockSignals(True)
            self.persona_list.setCurrentItem(_previous)
            self.persona_list.blockSignals(False)
            return
        from core.persona_library import get_saved_persona
        persona = get_saved_persona(current.data(Qt.ItemDataRole.UserRole))
        self._persona_id = persona.id
        self._source_preset_id = persona.source_preset_id
        self.name_input.setText(persona.name)
        self.description_input.setText(persona.description)
        self.instructions_input.setPlainText(persona.instructions)
        self._loaded_snapshot = self._current_snapshot()
        self._set_status(
            f"SAVED · {persona.id}" +
            (f" · SOURCE: {persona.source_preset_id}" if persona.source_preset_id else "")
        )
        self._refresh_linked_assistant_controls()


    def _refresh_linked_assistant_controls(self):
        """Keep the explicit detach action scoped to the selected saved Persona."""
        if not self._persona_id:
            self.detach_button.setEnabled(False)
            return
        try:
            from core.assistant_profiles import profiles_using_persona
            linked = profiles_using_persona(self._persona_id)
        except (ValueError, OSError, RuntimeError) as exc:
            self.detach_button.setEnabled(False)
            self._set_status(f"PERSONA USAGE UNAVAILABLE · {exc}")
            return
        self.detach_button.setEnabled(bool(linked))
        if linked:
            names = ", ".join(profile.display_name for profile in linked)
            self._set_status(
                f"SAVED · {self._persona_id} · LINKED ASSISTANTS: {names}"
            )

    def _detach_linked_assistants(self):
        if not self._persona_id or not self._guard_unsaved_changes():
            return
        from core.assistant_profiles import profiles_using_persona, unlink_profiles_using_persona
        try:
            linked = profiles_using_persona(self._persona_id)
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Assistant links unavailable", str(exc))
            return
        if not linked:
            self._refresh_linked_assistant_controls()
            return
        names = ", ".join(profile.display_name for profile in linked)
        answer = QMessageBox.question(
            self, "Detach linked assistants",
            f"Detach these assistants from this saved Persona: {names}?\n\n"
            "Each assistant keeps its own saved instruction copy. "
            "No assistant identity, avatar, voice or memory will be changed.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            detached = unlink_profiles_using_persona(self._persona_id)
            self.detach_button.setEnabled(False)
            names = ", ".join(profile.display_name for profile in detached)
            self._set_status(
                f"DETACHED · {names} · COPIED INSTRUCTIONS PRESERVED"
            )
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Assistants not detached", str(exc))

    def _new_persona(self):
        if not self._guard_unsaved_changes():
            return
        self._persona_id = None
        self._source_preset_id = ""
        self._loaded_snapshot = None
        self.detach_button.setEnabled(False)
        self.persona_list.clearSelection()
        self.name_input.clear()
        self.description_input.clear()
        self.instructions_input.clear()
        self._set_status("NEW PERSONA · Save to add it to your library.")

    def _save_persona(self):
        from core.persona_library import save_persona
        try:
            saved = save_persona(
                self.name_input.text(),
                self.instructions_input.toPlainText(),
                description=self.description_input.text(),
                persona_id=self._persona_id,
                source_preset_id=self._source_preset_id,
            )
            self._loaded_snapshot = self._current_snapshot()
            self._refresh_list(saved.id)
            self._set_status(f"SAVED · {saved.name}")
            return True
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Persona not saved", str(exc))
            return False

    def _delete_persona(self):
        if not self._persona_id or not self._guard_unsaved_changes():
            return
        from core.assistant_profiles import profiles_using_persona
        try:
            linked_profiles = profiles_using_persona(self._persona_id)
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Persona usage unavailable", str(exc))
            return
        if linked_profiles:
            linked_names = ", ".join(profile.display_name for profile in linked_profiles)
            confirmation = (
                f"This Persona is linked to: {linked_names}.\n\n"
                "Deleting it will not delete or modify those assistants. "
                "Their saved instruction copies remain available as a fallback, "
                "but the deleted library entry will no longer update them."
            )
        else:
            confirmation = (
                "Delete this saved Persona? No assistant profiles currently link to it. "
                "Assistant profiles and avatars will not be changed."
            )
        answer = QMessageBox.question(
            self, "Delete saved persona",
            confirmation,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        from core.persona_library import delete_saved_persona
        try:
            delete_saved_persona(self._persona_id)
            self._persona_id = None
            self._refresh_list()
            self._set_status("PERSONA DELETED · Assistant and avatar data unchanged.")
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Persona not deleted", str(exc))

    def _use_persona(self):
        if not self._guard_unsaved_changes():
            return
        if not self._persona_id:
            QMessageBox.information(self, "Select a saved persona", "Save or select a persona before using it.")
            return
        from core.persona_library import get_saved_persona
        self.selected_persona = get_saved_persona(self._persona_id)
        self.accept()

    def reject(self):
        if not self._guard_unsaved_changes():
            return
        super().reject()


class CreateProfileDialog(QDialog):
    """Create a custom assistant identity without deleting or reusing existing IDs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN · CREATE ASSISTANT")
        self.setModal(True)
        self.setFixedWidth(440)
        self.setAccessibleName("Create assistant profile")
        self.setAccessibleDescription("Create a separate assistant profile with its own stable ID, display name and editable Persona instructions.")
        self.setStyleSheet(f"QDialog {{ background: {C.BG}; color: {C.TEXT}; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(8)

        def label(text, size=9, color=C.PRI, align=Qt.AlignmentFlag.AlignLeft):
            widget = QLabel(text)
            widget.setAlignment(align)
            widget.setFont(hud_font(size))
            widget.setStyleSheet(f"color: {color}; background: transparent;")
            return widget

        field_style = (
            f"QLineEdit {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
            f"QLineEdit:focus {{ border: 1px solid {C.PRI}; }}"
        )
        button_style = (
            f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 10px; }}"
            f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}"
        )

        title = label("NEW ASSISTANT PROFILE", 12, color=C.PRI,
                     align=Qt.AlignmentFlag.AlignLeft)
        root.addWidget(title)
        note = label(
            "Create a separate identity, persona and memory. The new assistant "
            "appears in the selector and task panel after restart. Custom profiles "
            "can be removed later from the assistant selector after reviewing their stored data.",
            8, color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft,
        )
        # The dialog is a fixed 440 wide with 18px margins: measure the note at the width it
        # will actually get, or Qt clips its last line ("...after reviewing their stored data").
        from gui.dialog_theme import fit_wrapped_text
        fit_wrapped_text(note, 440 - 36)
        root.addWidget(note)

        root.addWidget(label("STABLE PROFILE ID", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self.id_input = QLineEdit()
        self.id_input.setAccessibleName("Stable assistant profile ID")
        self.id_input.setAccessibleDescription("Enter a unique stable ID using the supported profile ID format.")
        self.id_input.setObjectName("customProfileId")
        self.id_input.setPlaceholderText("e.g. scout")
        self.id_input.setMaxLength(32)
        self.id_input.setStyleSheet(field_style)
        root.addWidget(self.id_input)

        root.addWidget(label("DISPLAY NAME", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self.name_input = QLineEdit()
        self.name_input.setAccessibleName("Assistant display name")
        self.name_input.setAccessibleDescription("Enter the display name shown for this assistant profile.")
        self.name_input.setObjectName("customProfileName")
        self.name_input.setPlaceholderText("e.g. SCOUT")
        self.name_input.setMaxLength(64)
        self.name_input.setStyleSheet(field_style)
        root.addWidget(self.name_input)

        root.addWidget(label("PERSONA PRESET", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        from core.persona_presets import list_persona_presets, get_persona_preset
        self.preset_input = QComboBox()
        self.preset_input.setAccessibleName("Assistant Persona preset")
        self.preset_input.setAccessibleDescription("Choose a built-in Persona preset or keep custom instructions.")
        self.preset_input.setObjectName("personaPreset")
        self.preset_input.addItem("Custom persona", "")
        for preset in list_persona_presets():
            self.preset_input.addItem(preset.display_name, preset.id)
        self.preset_input.setStyleSheet(field_style)
        root.addWidget(self.preset_input)

        root.addWidget(label("PERSONA / CHARACTER (EDITABLE)", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self.persona_input = QTextEdit()
        self.persona_input.setAccessibleName("Assistant Persona instructions")
        self.persona_input.setAccessibleDescription("Describe how this assistant thinks, communicates and works. The text remains editable.")
        self.persona_input.setObjectName("customProfilePersona")
        self.persona_input.setPlaceholderText(
            "Describe how this assistant thinks, communicates and works…"
        )
        self.persona_input.setAcceptRichText(False)
        self.persona_input.setFixedHeight(100)
        self.persona_input.setFont(hud_font(9))
        self.persona_input.setStyleSheet(
            f"QTextEdit {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 5px 8px; }}"
        )
        root.addWidget(self.persona_input)
        self.selected_persona_id = ""
        self.selected_persona_name = ""
        self.persona_source_label = QLabel("PERSONA SOURCE: CUSTOM TEXT")
        self.persona_source_label.setAccessibleName("Assistant Persona source status")
        self.persona_source_label.setAccessibleDescription("Shows whether the assistant instructions come from custom text, a built-in preset or the saved Persona library.")
        self.persona_source_label.setObjectName("personaSourceStatus")
        self.persona_source_label.setWordWrap(True)
        self.persona_source_label.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: transparent;"
        )
        root.addWidget(self.persona_source_label)
        self._set_persona_source_status(
            "PERSONA SOURCE: CUSTOM TEXT",
            "The assistant uses the editable custom Persona instructions currently entered in this dialog.",
        )
        self.persona_input.textChanged.connect(self._mark_persona_custom)

        def apply_selected_preset(index):
            preset_id = self.preset_input.itemData(index)
            if preset_id:
                self.persona_input.setPlainText(get_persona_preset(preset_id).persona)
                self.selected_persona_id = ""
                self.selected_persona_name = ""
                preset_name = get_persona_preset(preset_id).display_name
                self._set_persona_source_status(
                    f"PERSONA SOURCE: BUILT-IN PRESET · {preset_name} (copied as editable instructions)",
                    f"The current instructions were copied from built-in Persona preset {preset_name}. They remain editable custom text; the preset itself is not linked as a saved library reference.",
                )

        self.preset_input.currentIndexChanged.connect(apply_selected_preset)

        self.library_button = QPushButton("OPEN SAVED PERSONA LIBRARY")
        self.library_button.setAccessibleName("Open saved Persona library")
        self.library_button.setAccessibleDescription("Choose a saved Persona and copy its instructions into this new assistant profile.")
        self.library_button.setObjectName("openPersonaLibrary")
        self.library_button.setFont(hud_font(8))
        self.library_button.setFixedHeight(28)
        self.library_button.setStyleSheet(button_style)
        self.library_button.clicked.connect(self._open_persona_library)
        root.addWidget(self.library_button)

        buttons = QHBoxLayout()
        cancel = QPushButton("CANCEL")
        cancel.setAccessibleName("Cancel assistant profile creation")
        cancel.setAccessibleDescription("Close this dialog without creating the assistant profile.")
        cancel.setObjectName("cancelCreateProfile")
        cancel.clicked.connect(self.reject)
        save = QPushButton("CREATE ASSISTANT")
        save.setAccessibleName("Create assistant profile")
        save.setAccessibleDescription("Create the assistant profile using the entered stable ID, display name and Persona instructions.")
        save.setObjectName("confirmCreateProfile")
        save.clicked.connect(self.accept)
        for button in (cancel, save):
            button.setFixedHeight(30)
            button.setFont(hud_font(8))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(button_style)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        root.addLayout(buttons)

    def _set_persona_source_status(self, text: str, description: str) -> None:
        """Keep the visible Persona source and its spoken explanation in sync."""
        self.persona_source_label.setText(text)
        self.persona_source_label.setAccessibleDescription(description)

    def _mark_persona_custom(self):
        self.selected_persona_id = ""
        self.selected_persona_name = ""
        self._set_persona_source_status(
            "PERSONA SOURCE: CUSTOM TEXT",
            "The assistant uses editable custom Persona instructions. No built-in preset or saved library reference is currently selected.",
        )

    def _open_persona_library(self):
        dialog = PersonaLibraryDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_persona:
            persona = dialog.selected_persona
            self.persona_input.setPlainText(persona.instructions)
            self.preset_input.setCurrentIndex(0)
            self.selected_persona_id = persona.id
            self.selected_persona_name = persona.name
            self._set_persona_source_status(
                f"PERSONA SOURCE: SAVED LIBRARY · {persona.name} (saved reference)",
                f"The instructions were copied from saved Persona {persona.name}. Its library reference ID {persona.id} is retained with this new assistant profile; the copied instructions remain editable.",
            )

    def persona_reference(self):
        """Return the saved-library ID selected in this editor, if still selected."""
        return self.selected_persona_id

    def values(self):
        return (
            self.id_input.text().strip(),
            self.name_input.text().strip(),
            " ".join(self.persona_input.toPlainText().split()),
        )


class CustomizeOverlay(QWidget):
    """Floating overlay — edit assistant identity, persona, voice and appearance."""

    saved = pyqtSignal(str, str, str, str, str, str)   # name, user, color, Gemini voice, persona, persona_ref
    edge_voices_ready = pyqtSignal(object)
    edge_preview_done = pyqtSignal(str)
    _OW, _OH = 420, 800

    def __init__(self, assistant_name="JARVIS", user_name="",
                 ui_color=DEFAULT_UI_COLOR, voice="", persona="", persona_ref="",
                 profile_id="", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAccessibleName("Customize assistant")
        self.setAccessibleDescription(
            "Edit the active assistant name, user display name, Persona instructions, voice and interface color. Persona and avatar remain separate."
        )
        self.setStyleSheet(f"""
            CustomizeOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(8)

        def _lbl(txt, fs=9, bold=False, color=C.PRI, align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt); w.setAlignment(align)
            w.setFont(hud_font(fs,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            return w

        _fs = (f"QLineEdit {{ background: #000d12; color: {C.TEXT}; "
               f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
               f"QLineEdit:focus {{ border: 1px solid {C.PRI}; }}")

        lay.addWidget(_lbl("⚙  CUSTOMISE ASSISTANT", 12, True))
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        lay.addWidget(_lbl("ASSISTANT NAME", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self._name_input = QLineEdit(assistant_name)
        self._name_input.setAccessibleName("Assistant display name")
        self._name_input.setAccessibleDescription("Set the display name shown for the active assistant profile.")
        self._name_input.setFont(hud_font(10))
        self._name_input.setFixedHeight(32)
        self._name_input.setStyleSheet(_fs)
        lay.addWidget(self._name_input)

        lay.addSpacing(4)
        lay.addWidget(_lbl("YOUR NAME  (leave blank for default sir / efendim)", 8,
                            color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        self._user_input = QLineEdit(user_name)
        self._user_input.setAccessibleName("User display name")
        self._user_input.setAccessibleDescription("Optional name BATMAN uses when addressing you. Leave blank for the default form of address.")
        self._user_input.setPlaceholderText("e.g.  Tony   (leave blank for auto)")
        self._user_input.setFont(hud_font(10))
        self._user_input.setFixedHeight(32)
        self._user_input.setStyleSheet(_fs)
        lay.addWidget(self._user_input)

        lay.addSpacing(4)
        lay.addWidget(_lbl("PERSONA / CHARACTER STYLE", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self._persona_input = QTextEdit(persona)
        self._persona_input.setAccessibleName("Assistant Persona instructions")
        self._persona_input.setAccessibleDescription("Edit the assistant behavior, tone and working style. Persona instructions do not change the avatar, voice, identity or memory.")
        self._persona_input.setPlaceholderText(
            "Describe the assistant's character, tone and working style…"
        )
        self._persona_input.setAcceptRichText(False)
        self._persona_input.setTabChangesFocus(True)
        self._persona_input.setFont(hud_font(9))
        self._persona_input.setFixedHeight(76)
        self._persona_input.setStyleSheet(
            f"QTextEdit {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 5px 8px; }}"
            f"QTextEdit:focus {{ border: 1px solid {C.PRI}; }}"
        )
        lay.addWidget(self._persona_input)
        self.selected_persona_id = persona_ref or ""
        self.selected_persona_name = ""
        self._persona_source_label = QLabel("PERSONA SOURCE: CUSTOM TEXT")
        self._persona_source_label.setAccessibleName("Persona source status")
        self._persona_source_label.setAccessibleDescription("Shows whether the current instructions are custom text or linked to a saved Persona library entry.")
        self._persona_source_label.setWordWrap(True)
        self._persona_source_label.setStyleSheet(
            f"color: {C.TEXT_DIM}; background: transparent;"
        )
        lay.addWidget(self._persona_source_label)
        self._persona_input.textChanged.connect(self._mark_persona_custom)
        self._persona_library_btn = QPushButton("OPEN PERSONA LIBRARY")
        self._persona_library_btn.setAccessibleName("Open Persona library")
        self._persona_library_btn.setAccessibleDescription("Choose a saved Persona and copy its instructions into the active assistant profile.")
        self._persona_library_btn.setObjectName("openPersonaLibrary")
        self._persona_library_btn.setFixedHeight(26)
        self._persona_library_btn.setFont(hud_font(8))
        self._persona_library_btn.setStyleSheet(
            f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; "
            f"border: 1px solid {C.BORDER}; padding: 3px 8px; }}"
            f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}"
        )
        self._persona_library_btn.clicked.connect(self._open_persona_library)
        self._persona_unlink_btn = QPushButton("UNLINK")
        self._persona_unlink_btn.setAccessibleName("Unlink saved Persona reference")
        self._persona_unlink_btn.setAccessibleDescription("Detach the saved Persona reference while keeping the current instruction text as a safe editable copy.")
        self._persona_unlink_btn.setObjectName("unlinkPersonaReference")
        self._persona_unlink_btn.setFixedHeight(26)
        self._persona_unlink_btn.setFont(hud_font(8))
        self._persona_unlink_btn.setStyleSheet(
            f"QPushButton {{ color: {C.TEXT_DIM}; background: transparent; "
            f"border: 1px solid {C.BORDER}; padding: 3px 8px; }}"
            f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.RED}; }}"
        )
        self._persona_unlink_btn.clicked.connect(self._unlink_persona_reference)
        persona_actions = QHBoxLayout()
        persona_actions.setSpacing(6)
        persona_actions.addWidget(self._persona_library_btn, stretch=1)
        persona_actions.addWidget(self._persona_unlink_btn)
        lay.addLayout(persona_actions)
        self._persona_unlink_btn.setEnabled(bool(self.selected_persona_id))
        self._refresh_persona_source_label()

        # ── Assistant voice — Gemini prebuilt voices ─────────────────────────
        # Names are language-neutral proper nouns, so the row reads the same in
        # every locale. Selecting one and applying rebuilds the Live session.
        from memory.config_manager import AVAILABLE_VOICES, DEFAULT_VOICE
        lay.addSpacing(4)
        lay.addWidget(_lbl("PROFILE VOICE", 8, color=C.TEXT_DIM,
                            align=Qt.AlignmentFlag.AlignLeft))
        self._sel_voice   = (voice or DEFAULT_VOICE)
        if self._sel_voice not in AVAILABLE_VOICES:
            self._sel_voice = DEFAULT_VOICE
        self._voice_btns: dict[str, QPushButton] = {}
        voice_row = QHBoxLayout(); voice_row.setSpacing(4)
        for _v in AVAILABLE_VOICES:
            b = QPushButton(_v)
            b.setAccessibleName(f"Choose assistant voice {_v}")
            b.setAccessibleDescription(f"Set {_v} as the active assistant voice. Selecting a voice rebuilds the Live session when changes are applied.")
            b.setCheckable(True)
            b.setFixedHeight(28)
            b.setFont(hud_font(8, QFont.Weight.Bold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, name=_v: self._on_voice_pick(name))
            self._voice_btns[_v] = b
            voice_row.addWidget(b)
        lay.addLayout(voice_row)
        self._refresh_voice_btns()

        # ── Pipeline voice — independent Edge TTS voice for this profile ────
        self._profile_id = profile_id or ""
        self._edge_voice_saved = ""
        if self._profile_id:
            try:
                from core.profile_tts_voice_store import get_profile_tts_voice
                self._edge_voice_saved = get_profile_tts_voice(self._profile_id)
            except (OSError, RuntimeError, ValueError):
                self._edge_voice_saved = ""
        lay.addSpacing(4)
        lay.addWidget(_lbl("PIPELINE VOICE · MICROSOFT EDGE", 8,
                            color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        edge_voice_row = QHBoxLayout()
        self._edge_voice_combo = QComboBox()
        self._edge_voice_combo.setObjectName("profileEdgeTTSVoice")
        self._edge_voice_combo.addItem("Use provider default (factory default: British English)", "")
        self._edge_voice_combo.setFixedHeight(28)
        self._edge_voice_combo.setFont(hud_font(8))
        self._edge_voice_combo.setStyleSheet(
            f"QComboBox {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; padding: 3px 6px; }}"
            f"QComboBox QAbstractItemView {{ background: #000d12; color: {C.TEXT}; }}"
        )
        edge_voice_row.addWidget(self._edge_voice_combo, stretch=1)
        self._edge_preview_button = QPushButton("PREVIEW")
        self._edge_preview_button.setObjectName("previewProfileEdgeVoice")
        self._edge_preview_button.setFixedHeight(28)
        self._edge_preview_button.setFont(hud_font(7, QFont.Weight.Bold))
        self._edge_preview_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._edge_preview_button.setStyleSheet(
            f"QPushButton {{ color: {C.PRI}; background: transparent; "
            f"border: 1px solid {C.PRI_DIM}; padding: 3px 8px; }}"
            f"QPushButton:hover {{ background: {C.PRI_GHO}; border-color: {C.PRI}; }}"
            f"QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER}; }}"
        )
        self._edge_preview_button.clicked.connect(self._preview_edge_voice)
        edge_voice_row.addWidget(self._edge_preview_button)
        lay.addLayout(edge_voice_row)
        self._edge_voice_status = _lbl("Loading live voice catalogue…", 7,
                                       color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft)
        self._edge_voice_status.setObjectName("profileEdgeVoiceStatus")
        lay.addWidget(self._edge_voice_status)
        # ── The language this assistant speaks ─────────────────────────────
        # The default is named out loud: an assistant with nothing stored follows the interface's
        # language, and never another assistant's.
        from core.profile_language_store import get_profile_language
        from core.speech_languages import code as _lang_code, name as _lang_name, system_codes
        lang_hdr = QHBoxLayout()
        lang_hdr.addWidget(_lbl("ASSISTANT LANGUAGE", 8, C.TEXT_DIM))
        lay.addLayout(lang_hdr)
        self._language_combo = QComboBox()
        self._language_combo.setObjectName("profileLanguage")
        self._language_combo.setFixedHeight(28)
        self._language_combo.setFont(hud_font(8))
        self._language_combo.setStyleSheet(
            f"QComboBox {{ background: {C.PANEL}; color: {C.TEXT}; border: 1px solid {C.BORDER_A};"
            f" padding: 2px 6px; }}")
        self._language_combo.setAccessibleName("The language this assistant speaks")
        self._language_combo.setAccessibleDescription(
            "Choose the language this assistant speaks. The default follows the interface's "
            "language; an assistant never inherits another assistant's language.")
        # English is the default, and the list is the operating system's own - every language it
        # knows, not a short list of ours. A language with no voice still belongs in the list; the
        # note under it says what will actually be spoken.
        self._language_combo.addItem("English — the default", "")
        try:
            _ui = _lang_code(getattr(self, "_ui_language", "") or "")
        except Exception:                                   # noqa: BLE001 — a name is enough
            _ui = ""
        from PyQt6.QtCore import QLocale
        _rows = []
        for _code in system_codes():
            _locale = QLocale(_code)
            _label = (QLocale.languageToString(_locale.language())
                      or _lang_name(_code, _ui) or _code)
            if _label.strip().lower() in ("", "c"):
                _label = _code
            _rows.append((_label, _code))
        for _label, _code in sorted(_rows, key=lambda row: (row[0].casefold(), row[1])):
            if _code != "en":
                self._language_combo.addItem(_label, _code)
        try:
            _saved = get_profile_language(self._profile_id) if self._profile_id else ""
        except (ValueError, OSError, RuntimeError):
            _saved = ""
        self._language_saved = _saved
        self._dialect_saved = ""
        if _saved:
            from core.profile_language_store import language_of as _language_of
            _spoken = _language_of(_saved)
            if _saved != _spoken:
                self._dialect_saved = _saved
            _index = self._language_combo.findData(_spoken)
            if _index >= 0:
                self._language_combo.setCurrentIndex(_index)
            else:                                            # a code this build cannot name
                self._language_combo.addItem(_lang_name(_spoken), _spoken)
                self._language_combo.setCurrentIndex(self._language_combo.count() - 1)
        lay.addWidget(self._language_combo)

        # ── The dialect: the same language, published in more than one region ──
        # Arabic is published as ar-EG and ar-SA, and they are different voices. Choosing the
        # region is what makes "Egyptian" a real choice rather than a label on the same sound.
        self._dialect_label = _lbl("DIALECT / REGION", 8, color=C.TEXT_DIM)
        lay.addWidget(self._dialect_label)
        self._dialect_combo = QComboBox()
        self._dialect_combo.setObjectName("profileDialect")
        self._dialect_combo.setFixedHeight(28)
        self._dialect_combo.setFont(hud_font(8))
        self._dialect_combo.setStyleSheet(
            f"QComboBox {{ background: {C.PANEL}; color: {C.TEXT}; border: 1px solid {C.BORDER_A};"
            f" padding: 2px 6px; }}")
        self._dialect_combo.setAccessibleName("The dialect this assistant speaks")
        self._dialect_combo.setAccessibleDescription(
            "Choose the region this language is spoken in. Different regions are different "
            "voices, so Egyptian Arabic and Saudi Arabic do not sound the same.")
        lay.addWidget(self._dialect_combo)

        # ── The kind of voice: a man's character does not come out in a woman's voice ──
        gender_hdr = QHBoxLayout()
        gender_hdr.addWidget(_lbl("VOICE GENDER", 8, color=C.TEXT_DIM))
        lay.addLayout(gender_hdr)
        self._gender_combo = QComboBox()
        self._gender_combo.setObjectName("profileVoiceGender")
        self._gender_combo.setFixedHeight(28)
        self._gender_combo.setFont(hud_font(8))
        self._gender_combo.setStyleSheet(
            f"QComboBox {{ background: {C.PANEL}; color: {C.TEXT}; border: 1px solid {C.BORDER_A};"
            f" padding: 2px 6px; }}")
        self._gender_combo.setAccessibleName("Whether this assistant speaks with a man's or a woman's voice")
        self._gender_combo.setAccessibleDescription(
            "The character's own gender. A man's assistant is spoken by a man's voice, and the "
            "screen says so when the chosen language has no voice of that kind.")
        self._gender_combo.addItem("Not set — the voice catalogue decides", "")
        self._gender_combo.addItem("A man's voice", "male")
        self._gender_combo.addItem("A woman's voice", "female")
        try:
            from core.profile_voice_gender_store import get_profile_voice_gender
            saved_gender = get_profile_voice_gender(self._profile_id) if self._profile_id else ""
        except (ValueError, OSError, RuntimeError):
            saved_gender = ""
        self._gender_saved = saved_gender
        self._gender_combo.setCurrentIndex(max(0, self._gender_combo.findData(saved_gender)))
        lay.addWidget(self._gender_combo)

        # ── Speaking speed: a percentage away from normal, kept per assistant ──
        speed_hdr = QHBoxLayout()
        speed_hdr.addWidget(_lbl("SPEAKING SPEED", 8, color=C.TEXT_DIM))
        lay.addLayout(speed_hdr)
        self._speed_combo = QComboBox()
        self._speed_combo.setObjectName("profileSpeakingSpeed")
        self._speed_combo.setFixedHeight(28)
        self._speed_combo.setFont(hud_font(8))
        self._speed_combo.setStyleSheet(
            f"QComboBox {{ background: {C.PANEL}; color: {C.TEXT}; border: 1px solid {C.BORDER_A};"
            f" padding: 2px 6px; }}")
        self._speed_combo.setAccessibleName("How fast this assistant speaks")
        self._speed_combo.setAccessibleDescription(
            "Choose a speaking speed for this assistant. Normal is the voice's own pace; the "
            "others are a percentage slower or faster.")
        for label, value in (("Normal (the voice's own pace)", 0),
                             ("A little slower (-25%)", -25),
                             ("Slower (-50%)", -50),
                             ("A little faster (+25%)", 25),
                             ("Faster (+50%)", 50),
                             ("Much faster (+100%)", 100)):
            self._speed_combo.addItem(label, value)
        try:
            from core.profile_speech_store import get_profile_speed
            saved_speed = get_profile_speed(self._profile_id) if self._profile_id else 0
        except (ValueError, OSError, RuntimeError):
            saved_speed = 0
        speed_index = self._speed_combo.findData(saved_speed)
        self._speed_combo.setCurrentIndex(max(0, speed_index))
        self._gender_combo.currentIndexChanged.connect(
            lambda _index: self._refresh_language_note(rebuild=False))
        lay.addWidget(self._speed_combo)
        self._speed_note = _lbl(
            "Used by the Edge voice. A voice that cannot change pace speaks at its own.",
            7, color=C.TEXT_MED, align=Qt.AlignmentFlag.AlignLeft)
        self._speed_note.setObjectName("profileSpeedNote")
        self._speed_note.setWordWrap(True)
        lay.addWidget(self._speed_note)

        self._language_note = _lbl("", 7, color=C.TEXT_MED,
                                   align=Qt.AlignmentFlag.AlignLeft)
        self._language_note.setObjectName("profileLanguageNote")
        self._language_note.setWordWrap(True)
        lay.addWidget(self._language_note)
        self._language_combo.currentIndexChanged.connect(
            lambda _index: self._refresh_language_note(rebuild=True))
        self._dialect_combo.currentIndexChanged.connect(
            lambda _index: self._refresh_language_note(rebuild=False))
        self._refresh_language_note()
        self.edge_voices_ready.connect(self._populate_edge_voices)
        self.edge_preview_done.connect(self._edge_preview_finished)
        try:
            from providers.tts_edge import prefetch, voice_details
            prefetch(on_ready=lambda: self.edge_voices_ready.emit(voice_details()))
        except Exception as exc:
            self._edge_voice_status.setText(f"Voice catalogue unavailable: {type(exc).__name__}")

        # ── UI colour — colour wheel ─────────────────────────────────────────
        lay.addSpacing(4)
        clr_hdr = QHBoxLayout()
        clr_hdr.addWidget(_lbl("UI COLOUR  —  drag the handle", 8,
                               color=C.TEXT_DIM, align=Qt.AlignmentFlag.AlignLeft))
        clr_hdr.addStretch()
        df_btn = QPushButton("DEFAULT")
        df_btn.setAccessibleName("Reset interface color to default")
        df_btn.setAccessibleDescription("Restore the default interface accent color.")
        df_btn.setFixedSize(64, 20)
        df_btn.setFont(hud_font(7, QFont.Weight.Bold))
        df_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        df_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        df_btn.clicked.connect(lambda: self._set_color(DEFAULT_UI_COLOR))
        clr_hdr.addWidget(df_btn)
        lay.addLayout(clr_hdr)

        self._initial_color = (ui_color or DEFAULT_UI_COLOR).strip().lower()
        self._sel_color     = self._initial_color
        self.on_preview     = None   # callable(hex) — live preview; MainWindow wires it
        self._save_error = False  # synchronous save callback may keep this editor open

        self._wheel = HueWheel(self._sel_color)
        wheel_row = QHBoxLayout()
        wheel_row.addStretch(); wheel_row.addWidget(self._wheel); wheel_row.addStretch()
        lay.addLayout(wheel_row)
        self._wheel.hue_picked.connect(self._on_wheel_pick)
        self._wheel.hue_committed.connect(self._on_wheel_commit)

        self._hex_input = QLineEdit(self._sel_color)
        self._hex_input.setAccessibleName("Interface accent color hexadecimal value")
        self._hex_input.setAccessibleDescription("Enter a six-digit hexadecimal color such as #00d4ff. This field is the keyboard alternative to dragging the hue wheel.")
        self._hex_input.setPlaceholderText("#00d4ff   (custom hex colour)")
        self._hex_input.setFont(hud_font(10))
        self._hex_input.setFixedHeight(28)
        self._hex_input.setStyleSheet(_fs)
        self._hex_input.textEdited.connect(self._on_hex_edited)
        lay.addWidget(self._hex_input)

        lay.addSpacing(6)
        btn_row = QHBoxLayout(); btn_row.setSpacing(8)

        save_btn = QPushButton("▸  APPLY CHANGES")
        save_btn.setAccessibleName("Apply assistant customization")
        save_btn.setAccessibleDescription("Save the assistant name, user display name, Persona instructions, voice and interface color.")
        save_btn.setFixedHeight(34)
        save_btn.setFont(hud_font(9, QFont.Weight.Bold))
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(save_btn)

        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setAccessibleName("Cancel assistant customization")
        cancel_btn.setAccessibleDescription("Discard unsaved customization and restore the previous live color preview.")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setFont(hud_font(9))
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        cancel_btn.clicked.connect(self._cancel)
        btn_row.addWidget(cancel_btn)
        lay.addLayout(btn_row)

    def _refresh_persona_source_label(self):
        """Show the linked library name, or explain a stale reference safely."""
        self.selected_persona_name = ""
        if self.selected_persona_id:
            try:
                from core.persona_library import get_saved_persona
                saved = get_saved_persona(self.selected_persona_id)
                self.selected_persona_name = saved.name
                self._persona_source_label.setText(
                    f"PERSONA SOURCE: SAVED LIBRARY · {saved.name} "
                    "(updates follow the saved library entry)"
                )
            except (KeyError, ValueError, OSError, RuntimeError):
                self._persona_source_label.setText(
                    "PERSONA SOURCE: MISSING LIBRARY ENTRY · USING COPIED TEXT"
                )
        else:
            self._persona_source_label.setText("PERSONA SOURCE: CUSTOM TEXT")
        self._persona_unlink_btn.setEnabled(bool(self.selected_persona_id))

    def _unlink_persona_reference(self):
        """Keep current instructions as a safe copy while detaching the library ID."""
        self.selected_persona_id = ""
        self._refresh_persona_source_label()

    def _mark_persona_custom(self):
        self.selected_persona_id = ""
        self._refresh_persona_source_label()

    def _open_persona_library(self):
        dialog = PersonaLibraryDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_persona:
            persona = dialog.selected_persona
            self._persona_input.setPlainText(persona.instructions)
            self.selected_persona_id = persona.id
            self.selected_persona_name = persona.name
            self._refresh_persona_source_label()

    def _fill_dialects(self, code: str) -> None:
        """Fill the region list for one language, keeping the saved region when there is one."""
        self._dialect_combo.blockSignals(True)
        try:
            self._dialect_combo.clear()
            regions = []
            try:
                from providers import tts_edge
                rows = tts_edge.voice_details()
                if rows and code:
                    regions = tts_edge.regions_for(code, rows)
            except Exception:                               # noqa: BLE001 — a note is enough
                regions = []
            for tag, place in regions:
                # The stored form is the catalogue's own tag with its region in capitals
                # ("ar-EG"), which is how every voice id spells it.
                self._dialect_combo.addItem(f"{place} ({tag.upper()})", tag.upper())
            if regions:
                # The region this assistant already speaks comes back when the list is rebuilt;
                # the preferred region is only the first-time default.
                wanted = ((self._dialect_saved or "")
                          or (self._dialect_combo.currentData() or "")).upper()
                index = -1
                if wanted:
                    for position in range(self._dialect_combo.count()):
                        if (self._dialect_combo.itemData(position) or "").upper() == wanted:
                            index = position
                            break
                self._dialect_combo.setCurrentIndex(max(0, index))
                self._dialect_saved = self._dialect_combo.currentData() or ""
            has_regions = bool(regions)
            self._dialect_combo.setEnabled(has_regions)
            self._dialect_label.setEnabled(has_regions)
        finally:
            self._dialect_combo.blockSignals(False)

    def chosen_language(self) -> str:
        """What to store: the region when one is chosen, otherwise the language alone."""
        code = self._language_combo.currentData() or ""
        if not code:
            return ""
        tag = self._dialect_combo.currentData() or ""
        return tag if tag else code

    def _refresh_language_note(self, rebuild: bool = True):
        """Say which voice will speak this language, and which voice cannot follow it.

        The system voice has one language of its own and cannot be told another, so a person who
        picks Arabic and hears English would otherwise be sure the screen is broken.
        """
        code = self._language_combo.currentData() or ""
        from core.speech_languages import name as _language_name
        try:
            from providers import tts_edge
        except Exception:                                   # noqa: BLE001 — the note is enough
            tts_edge = None
        if rebuild:
            self._fill_dialects(code)
        else:
            self._dialect_saved = self._dialect_combo.currentData() or ""
        if not code:
            self._language_note.setText(
                "English, the default. The Edge voice speaks English; the system voice always "
                "speaks in its own language and cannot follow this choice.")
            return
        label = _language_name(code) or code
        chosen = self.chosen_language()
        region = ""
        place = ""
        spoken_voice = ""
        rows_known = False
        if tts_edge is not None:
            try:
                rows = tts_edge.voice_details()
                rows_known = bool(rows)
                region = (chosen or "").lower() if "-" in (chosen or "") else tts_edge.preferred_locale(code)
                place = tts_edge.region_name(region) if region else ""
                wanted_gender = self._gender_combo.currentData() or ""
                spoken_voice = (tts_edge.voice_for_language(chosen or code, rows, wanted_gender)
                                if rows else "")
            except Exception:                               # noqa: BLE001 — the note still helps
                spoken_voice = ""
        # An unnamed region is not said twice ("CY-GB (CY-GB)").
        where = ""
        if place:
            where = (f" · ({region.upper()})" if place.upper() == region.upper()
                     else f" · {place} ({region.upper()})")
        if spoken_voice:
            gender_word = ""
            if tts_edge is not None:
                try:
                    gender_word = tts_edge.voice_gender(spoken_voice, tts_edge.voice_details())
                except Exception:                       # noqa: BLE001 — the voice name is enough
                    gender_word = ""
            said = f" · a {gender_word} voice" if gender_word else ""
            self._language_note.setText(
                f"{label}{where} · spoken by {spoken_voice}{said}. "
                "The system voice always speaks in its own language and cannot follow this.")
        elif rows_known and (self._gender_combo.currentData() or ""):
            # Saying nothing here would let English speak while the screen claims otherwise.
            wanted = "man's" if self._gender_combo.currentData() == "male" else "woman's"
            self._language_note.setText(
                f"No {wanted} voice on this machine speaks {label}{where}. English will speak "
                "instead. The system voice always speaks in its own language and cannot follow this.")
        elif rows_known:
            self._language_note.setText(
                f"{label}{where or ' · its own region'}. "
                "The system voice always speaks in its own language and cannot follow this.")
        else:
            self._language_note.setText(
                f"{label}{where or ' · its own region'}. The voices are not loaded right now, so "
                "which voice speaks it cannot be said yet.")

    # ── voice selection ──────────────────────────────────────────────────────
    def _on_voice_pick(self, name: str):
        self._sel_voice = name
        self._refresh_voice_btns()

    def _refresh_voice_btns(self):
        """Highlight the selected voice pill; dim the rest."""
        for name, b in self._voice_btns.items():
            on = (name == self._sel_voice)
            b.setChecked(on)
            if on:
                b.setStyleSheet(f"""
                    QPushButton {{ background: {C.PRI_GHO}; color: {C.PRI};
                        border: 1px solid {C.PRI}; border-radius: 3px; }}
                """)
            else:
                b.setStyleSheet(f"""
                    QPushButton {{ background: transparent; color: {C.TEXT_MED};
                        border: 1px solid {C.BORDER}; border-radius: 3px; }}
                    QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
                """)

    def _populate_edge_voices(self, rows):
        """Populate live Edge voice IDs without blocking the overlay thread."""
        selected = self._edge_voice_saved
        self._edge_voice_combo.blockSignals(True)
        self._edge_voice_combo.clear()
        self._edge_voice_combo.addItem("Use provider default (factory default: British English)", "")
        for row in rows or ():
            voice_id = str(row.get("id") or "")
            label = str(row.get("label") or voice_id)
            if voice_id:
                self._edge_voice_combo.addItem(label, voice_id)
        if selected and self._edge_voice_combo.findData(selected) < 0:
            self._edge_voice_combo.addItem(
                f"Saved voice unavailable · {selected} (provider fallback)", selected
            )
        index = self._edge_voice_combo.findData(selected)
        self._edge_voice_combo.setCurrentIndex(max(0, index))
        self._edge_voice_combo.setEnabled(bool(rows))
        self._edge_preview_button.setEnabled(bool(rows))
        self._edge_voice_combo.blockSignals(False)
        self._edge_voice_status.setText(
            f"{len(rows or ())} live voices · saved per assistant profile"
            if rows else "Live voices are unavailable right now · the default voice is used"
        )
        # The catalogue is what names the dialects, so the language row is finished when it lands.
        self._refresh_language_note()

    def _preview_edge_voice(self):
        """Synthesize and play a short real sample away from the Qt thread."""
        if not self._profile_id:
            self._edge_voice_status.setText("Assistant profile unavailable.")
            return
        voice_id = self._edge_voice_combo.currentData() or ""
        self._edge_preview_button.setEnabled(False)
        self._edge_voice_status.setText("Synthesizing and playing preview…")

        def work():
            try:
                import asyncio
                import numpy as np
                import sounddevice as sd
                from providers import audio
                from providers.tts_edge import DEFAULT_VOICE, EdgeTTS

                async def collect():
                    provider = EdgeTTS({"voice": voice_id or DEFAULT_VOICE})
                    pcm = b"".join([
                        chunk async for chunk in provider.speak(
                            "Good evening. I am ready to assist you.",
                            voice=voice_id or DEFAULT_VOICE,
                            language="en-GB",
                        )
                    ])
                    return pcm, provider.last_voice

                pcm, actual_voice = asyncio.run(collect())
                if not pcm:
                    raise RuntimeError("The voice returned no audio")
                sd.play(np.frombuffer(pcm, dtype="<i2"), samplerate=audio.SPEAKER_RATE)
                sd.wait()
                message = f"Preview played · {actual_voice or DEFAULT_VOICE}"
            except Exception as exc:
                message = f"Preview failed · {type(exc).__name__}: {str(exc)[:100]}"
            try:
                self.edge_preview_done.emit(message)
            except RuntimeError:
                pass

        threading.Thread(target=work, daemon=True, name="edge-voice-preview").start()

    def _edge_preview_finished(self, message: str):
        self._edge_preview_button.setEnabled(self._edge_voice_combo.isEnabled())
        self._edge_voice_status.setText(message)

    # ── colour flow ──────────────────────────────────────────────────────────
    def _set_color(self, hx: str, update_wheel: bool = True, preview: bool = True):
        """Updates the selected colour; hex box + wheel stay in sync, theme is live-previewed."""
        self._sel_color = hx.strip().lower()
        self._hex_input.blockSignals(True)
        self._hex_input.setText(self._sel_color)
        self._hex_input.blockSignals(False)
        if update_wheel:
            self._wheel.set_color(self._sel_color)
        if preview and self.on_preview:
            self.on_preview(self._sel_color)

    def _on_wheel_pick(self, hx: str):
        # While dragging: update the hex box, don't apply the theme yet
        self._sel_color = hx
        self._hex_input.blockSignals(True)
        self._hex_input.setText(hx)
        self._hex_input.blockSignals(False)

    def _on_wheel_commit(self, hx: str):
        # Handle released → live-preview the whole interface
        self._set_color(hx, update_wheel=False)

    def _on_hex_edited(self, text: str):
        t = text.strip().lower()
        if t.startswith("#") and len(t) == 7:
            try:
                int(t[1:], 16)
            except ValueError:
                return
            self._set_color(t, update_wheel=True, preview=True)

    def _cancel(self):
        # If a preview was applied, revert to the colour from launch
        if self.on_preview and self._sel_color != self._initial_color:
            self.on_preview(self._initial_color)
        self.hide()

    def _save(self):
        name = self._name_input.text().strip()
        user = self._user_input.text().strip()
        persona = self._persona_input.toPlainText().strip()
        # The connected MainWindow slot runs synchronously. It marks this flag
        # when validation/persistence fails, allowing the user to correct the
        # same form instead of losing unsaved edits.
        self._save_error = False
        if self._profile_id:
            try:
                from core.profile_tts_voice_store import (
                    clear_profile_tts_voice, save_profile_tts_voice,
                )
                edge_voice = self._edge_voice_combo.currentData() or ""
                if edge_voice:
                    save_profile_tts_voice(self._profile_id, edge_voice)
                else:
                    clear_profile_tts_voice(self._profile_id)
            except (ValueError, OSError, RuntimeError) as exc:
                QMessageBox.warning(self, "Voice preference not saved", str(exc))
                return
            try:
                from core.profile_voice_gender_store import (
                    clear_profile_voice_gender, save_profile_voice_gender,
                )
                gender = self._gender_combo.currentData() or ""
                if gender:
                    save_profile_voice_gender(self._profile_id, gender)
                else:
                    clear_profile_voice_gender(self._profile_id)
            except (ValueError, OSError, RuntimeError) as exc:
                QMessageBox.warning(self, "Voice gender not saved", str(exc))
                return
            try:
                from core.profile_speech_store import (
                    clear_profile_speed, save_profile_speed,
                )
                speed = self._speed_combo.currentData() or 0
                if speed:
                    save_profile_speed(self._profile_id, int(speed))
                else:
                    clear_profile_speed(self._profile_id)
            except (ValueError, OSError, RuntimeError) as exc:
                QMessageBox.warning(self, "Speaking speed not saved", str(exc))
                return
            try:
                from core.profile_language_store import (
                    clear_profile_language, save_profile_language,
                )
                language = self.chosen_language()
                if language:
                    save_profile_language(self._profile_id, language)
                else:
                    clear_profile_language(self._profile_id)
                self._language_saved = language
            except (ValueError, OSError, RuntimeError) as exc:
                QMessageBox.warning(self, "Assistant language not saved", str(exc))
                return
        self.saved.emit(
            name, user, self._sel_color or DEFAULT_UI_COLOR, self._sel_voice,
            persona, self.selected_persona_id
        )
        if not self._save_error:
            self.hide()


class PluginManagerOverlay(QWidget):
    """Floating overlay — lists discovered plugins with per-plugin ON/OFF toggles."""

    _OW = 420

    def __init__(self, plugins: list[dict], parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            PluginManagerOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)
        self.setAccessibleName("Plugin manager")
        self.setAccessibleDescription(
            "Review discovered plugins, identify built-in or unavailable entries, and enable or disable valid optional plugins."
        )
        self.setAccessibleName("Confirm sensitive action")
        self.setAccessibleDescription(f"Confirm or cancel this action: {title}. {detail}".strip())
        self.setFixedWidth(self._OW)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(6)

        hdr = QLabel("🧩  PLUGIN MANAGER")
        hdr.setAccessibleName("Plugin manager")
        hdr.setFont(hud_font(12, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(hdr)
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        if not plugins:
            empty = QLabel("No plugins found in /plugins.")
            empty.setFont(hud_font(8))
            empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addWidget(empty)

        # The rows scroll: thirty plugins must not make the panel taller than
        # the window (the window fits the panel to itself - _fit_popup).
        rows = QWidget()
        rows.setStyleSheet("background: transparent;")
        rl = QVBoxLayout(rows)
        rl.setContentsMargins(0, 0, 8, 0)
        rl.setSpacing(6)
        for p in plugins:
            rl.addLayout(self._build_row(p))
        rl.addStretch()
        sc = QScrollArea()
        sc.setAccessibleName("Discovered plugins")
        sc.setAccessibleDescription("Scroll through available plugins and their current availability or enabled state.")
        sc.setWidget(rows)
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sc.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())
        sc.viewport().setStyleSheet("background: transparent;")
        sc.setMinimumHeight(min(len(plugins), 4) * 30)
        self._rows_h = len(plugins) * 30
        lay.addWidget(sc, 1)

        lay.addSpacing(4)
        close_btn = QPushButton("CLOSE")
        close_btn.setAccessibleName("Close plugin manager")
        close_btn.setAccessibleDescription("Close the plugin manager without changing plugin states.")
        close_btn.setFixedHeight(30)
        close_btn.setFont(hud_font(9))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        close_btn.clicked.connect(self.hide)
        lay.addWidget(close_btn)
        self.adjustSize()

    def sizeHint(self):
        from PyQt6.QtCore import QSize
        return QSize(self._OW, 16 + 40 + getattr(self, "_rows_h", 30) + 50 + 16)

    def _build_row(self, p: dict) -> QHBoxLayout:
        row = QHBoxLayout(); row.setSpacing(6)

        label_text = p["name"] if p["valid"] else f"{p['name']}  (⚠ {p['file']})"
        lbl = QLabel(label_text)
        lbl.setAccessibleName(f"Plugin: {p['name']}")
        lbl.setAccessibleDescription(p.get("description", "") if p["valid"] else p.get("error", "Plugin is unavailable."))
        lbl.setFont(hud_font(8))
        lbl.setStyleSheet(f"color: {C.TEXT if p['valid'] else C.TEXT_DIM}; background: transparent;")
        lbl.setToolTip(p["description"] if p["valid"] else p["error"])
        lbl.setWordWrap(False)
        row.addWidget(lbl, stretch=1)

        btn = QPushButton()
        btn.setFixedSize(72, 24)
        btn.setFont(hud_font(7, QFont.Weight.Bold))
        if p.get("builtin"):
            btn.setText("BUILT IN")
            btn.setAccessibleName(f"Built-in plugin {p['name']}")
            btn.setAccessibleDescription("This plugin is built into BATMAN and cannot be disabled here.")
            btn.setEnabled(False)
            lbl.setText(p["name"])
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.PRI};
                    border: 1px solid {C.BORDER_A}; border-radius: 3px;
                }}
            """)
        elif not p["valid"]:
            btn.setText("BROKEN")
            btn.setAccessibleName(f"Unavailable plugin {p['name']}")
            btn.setAccessibleDescription(f"Plugin is unavailable: {p.get('error', 'validation failed')}")
            btn.setEnabled(False)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.TEXT_DIM};
                    border: 1px solid {C.BORDER}; border-radius: 3px;
                }}
            """)
        else:
            btn.setAccessibleName(f"Enable or disable plugin {p['name']}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._style_toggle(btn, p["enabled"], p["name"])
            btn.clicked.connect(lambda _, name=p["name"], b=btn: self._toggle(name, b))
        row.addWidget(btn)
        return row

    def _style_toggle(self, btn: QPushButton, enabled: bool, name: str = ""):
        if name:
            state = "enabled" if enabled else "disabled"
            btn.setAccessibleDescription(
                f"Plugin {name} is currently {state}. Activate to {'disable' if enabled else 'enable'} it."
            )
        if enabled:
            btn.setText("ON")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: #001a08; color: {C.GREEN};
                    border: 1px solid {C.GREEN_D}; border-radius: 3px;
                }}
                QPushButton:hover {{ background: #002010; }}
            """)
        else:
            btn.setText("OFF")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {C.TEXT_DIM};
                    border: 1px solid {C.BORDER}; border-radius: 3px;
                }}
                QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
            """)

    def _toggle(self, name: str, btn: QPushButton):
        from memory.config_manager import get_plugin_enabled, save_plugin_enabled
        new_val = not get_plugin_enabled(name)
        save_plugin_enabled(name, new_val)
        self._style_toggle(btn, new_val, name)


class _HudOverlay(QWidget):
    """Base for the floating panels placed by hand over the HUD.

    They are children of the central widget but sit in no layout, so Qt never
    invalidates the region they occupy when they hide or shrink: the HUD keeps
    painting around them and their last frame stays on screen as a ghost. Any
    overlay positioned with _centre_overlay needs this."""

    def hideEvent(self, e):
        p = self.parentWidget()
        if p is not None:
            # Repaint exactly what we were covering, before we stop covering it.
            p.update(self.geometry())
        super().hideEvent(e)

    def closeEvent(self, e):
        p = self.parentWidget()
        if p is not None:
            p.update(self.geometry())
        super().closeEvent(e)


class ConfirmBanner(_HudOverlay):
    """The gate in front of an action that cannot be taken back.

    The old confirmation was a tool parameter the model filled in itself, which
    means it confirmed its own shutdown requests. This is the interface asking,
    and the answer travels from a human finger to core/confirm.py without the
    model in the loop. Nothing blocks while it is up: the assistant keeps
    talking, so this costs no latency — unlike the old gate, which spent two
    tool round trips on every power command."""

    answered = pyqtSignal(bool)
    _OW = 430

    def __init__(self, title: str, detail: str, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            ConfirmBanner {{
                background: rgba(14, 3, 0, 250);
                border: 1px solid {C.ACC};
                border-radius: 0px;
            }}
        """)
        self.setAccessibleName("Confirm sensitive action")
        self.setAccessibleDescription(f"Confirm or cancel this action: {title}. {detail}".strip())
        self.setFixedWidth(self._OW)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(8)

        hdr = QLabel("⚠  CONFIRM")
        hdr.setAccessibleName("Sensitive action confirmation")
        hdr.setFont(hud_font(11, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.ACC}; background: transparent;")
        lay.addWidget(hdr)

        ttl = QLabel(title)
        ttl.setAccessibleName("Action requiring confirmation")
        ttl.setWordWrap(True)
        ttl.setFont(hud_font(10, QFont.Weight.Bold))
        ttl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        lay.addWidget(ttl)

        if detail:
            dtl = QLabel(detail)
            dtl.setAccessibleName("Confirmation details")
            dtl.setWordWrap(True)
            dtl.setFont(hud_font(8))
            dtl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            lay.addWidget(dtl)

        row = QHBoxLayout(); row.setSpacing(8)

        yes = QPushButton("▸  CONFIRM")
        yes.setAccessibleName("Confirm sensitive action")
        yes.setAccessibleDescription(f"Approve the action described above: {title}.")
        yes.setFixedHeight(32)
        yes.setFont(hud_font(9, QFont.Weight.Bold))
        yes.setCursor(Qt.CursorShape.PointingHandCursor)
        yes.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.ACC};
                border: 1px solid {C.ACC}; border-radius: 3px; }}
            QPushButton:hover {{ background: rgba(255,107,0,40); }}
        """)
        yes.clicked.connect(lambda: self.answered.emit(True))
        row.addWidget(yes)

        no = QPushButton("CANCEL")
        no.setAccessibleName("Cancel sensitive action")
        no.setAccessibleDescription("Reject this confirmation and leave the requested action unapproved.")
        no.setFixedHeight(32)
        no.setFont(hud_font(9))
        no.setCursor(Qt.CursorShape.PointingHandCursor)
        no.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        no.clicked.connect(lambda: self.answered.emit(False))
        row.addWidget(no)
        lay.addLayout(row)

        # Default focus on CANCEL: if someone hits Enter without reading, the
        # safe answer wins.
        no.setDefault(True)
        no.setFocus()


class PermissionBanner(_HudOverlay):
    """Human-only consent surface for sharing data with another assistant."""
    answered = pyqtSignal(str, str)
    _OW = 500

    def __init__(self, request_id: str, title: str, detail: str,
                 allow_always: bool, parent=None):
        super().__init__(parent)
        self.request_id = request_id
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAccessibleName("Assistant data sharing approval")
        self.setAccessibleDescription(
            f"Review a request to share data: {title}. {detail} "
            + ("A permanent grant is limited to this named assistant pair and data category." if allow_always else "This permission is per-operation only; permanent approval is unavailable.")
        )
        self.setFixedWidth(self._OW)
        self.setStyleSheet(f"""
            PermissionBanner {{
                background: rgba(2, 13, 20, 252);
                border: 1px solid {C.PRI};
                border-radius: 0px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)
        hdr = QLabel("◈  ASSISTANT DATA SHARING")
        hdr.setAccessibleName("Assistant data sharing request")
        hdr.setFont(hud_font(10, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(hdr)
        ttl = QLabel(title)
        ttl.setAccessibleName("Requested data sharing action")
        ttl.setWordWrap(True)
        ttl.setFont(hud_font(10, QFont.Weight.Bold))
        ttl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        lay.addWidget(ttl)
        dtl = QLabel(detail)
        dtl.setAccessibleName("Data sharing request details")
        dtl.setWordWrap(True)
        dtl.setFont(hud_font(8))
        dtl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        lay.addWidget(dtl)
        if allow_always:
            note = QLabel("ALWAYS ALLOW applies only to this named assistant and this permission category. You can revoke it in PERMISSIONS.")
        else:
            note = QLabel("This category is always per-operation. A permanent grant is unavailable.")
        note.setAccessibleName("Permission duration and scope notice")
        note.setAccessibleDescription("Explains whether permanent approval is available and its assistant-pair and category limits.")
        note.setWordWrap(True)
        note.setFont(hud_font(7))
        note.setStyleSheet(f"color: {C.AMB}; background: transparent;")
        lay.addWidget(note)
        row = QHBoxLayout()
        row.setSpacing(7)
        once = QPushButton("ALLOW ONCE")
        once.setAccessibleName("Allow this data sharing operation once")
        once.setAccessibleDescription("Approve only this single operation. Do not create a persistent permission grant.")
        once.setObjectName("permissionAllowOnce")
        once.setFixedHeight(32)
        once.setFont(hud_font(8, QFont.Weight.Bold))
        once.setCursor(Qt.CursorShape.PointingHandCursor)
        once.setStyleSheet(f"QPushButton {{ color: {C.GREEN}; background: transparent; border: 1px solid {C.GREEN}; border-radius: 3px; }} QPushButton:hover {{ background: rgba(0,255,136,35); }}")
        once.clicked.connect(lambda: self.answered.emit(self.request_id, "once"))
        row.addWidget(once)
        if allow_always:
            always = QPushButton("ALWAYS ALLOW")
            always.setAccessibleName("Always allow this assistant pair and data category")
            always.setAccessibleDescription("Create a persistent grant limited to this named sender, recipient and data category. It does not grant device or filesystem access.")
            always.setObjectName("permissionAlwaysAllow")
            always.setFixedHeight(32)
            always.setFont(hud_font(8, QFont.Weight.Bold))
            always.setCursor(Qt.CursorShape.PointingHandCursor)
            always.setStyleSheet(f"QPushButton {{ color: {C.PRI}; background: transparent; border: 1px solid {C.PRI}; border-radius: 3px; }} QPushButton:hover {{ background: rgba(0,212,255,35); }}")
            always.clicked.connect(lambda: self.answered.emit(self.request_id, "always"))
            row.addWidget(always)
        deny = QPushButton("DENY")
        deny.setAccessibleName("Deny data sharing request")
        deny.setAccessibleDescription("Reject this request. No data sharing permission is granted.")
        deny.setObjectName("permissionDeny")
        deny.setFixedHeight(32)
        deny.setFont(hud_font(8))
        deny.setCursor(Qt.CursorShape.PointingHandCursor)
        deny.setStyleSheet(f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; border: 1px solid {C.BORDER}; border-radius: 3px; }} QPushButton:hover {{ color: {C.TEXT}; border-color: {C.RED}; }}")
        deny.clicked.connect(lambda: self.answered.emit(self.request_id, "deny"))
        row.addWidget(deny)
        lay.addLayout(row)
        deny.setDefault(True)
        deny.setFocus()


class ResourcePermissionBanner(_HudOverlay):
    """Human-only approval for one exact operating-system resource operation."""
    answered = pyqtSignal(str, str)
    _OW = 520

    def __init__(self, request_id: str, profile_id: str, resource_type: str,
                 operation: str, resource_id: str, title: str, detail: str,
                 allow_always: bool, parent=None):
        super().__init__(parent)
        self.request_id = request_id
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAccessibleName("Operating system resource permission")
        self.setAccessibleDescription(
            f"Review {operation} access to this {resource_type} for assistant {profile_id}. "
            f"Resource: {resource_id}. {title}. {detail} "
            + ("Persistent approval is available only for exact-resource read/list access."
               if allow_always else "This operation can only be approved once.")
        )
        self.setFixedWidth(self._OW)
        self.setStyleSheet(f"""
            ResourcePermissionBanner {{
                background: rgba(14, 8, 2, 252);
                border: 1px solid {C.ACC};
                border-radius: 0px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)
        hdr = QLabel("⚠  DEVICE RESOURCE ACCESS")
        hdr.setAccessibleName("Device resource access request")
        hdr.setFont(hud_font(10, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.ACC}; background: transparent;")
        lay.addWidget(hdr)

        scope = QLabel(f"{profile_id.upper()}  ·  {resource_type.upper()} / {operation.upper()}")
        scope.setAccessibleName("Resource permission scope")
        scope.setWordWrap(True)
        scope.setFont(hud_font(8, QFont.Weight.Bold))
        scope.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        lay.addWidget(scope)

        target = QLabel(resource_id)
        target.setAccessibleName("Exact resource identity")
        target.setWordWrap(True)
        target.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        target.setFont(hud_font(7))
        target.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        lay.addWidget(target)

        ttl = QLabel(title)
        ttl.setAccessibleName("Requested resource operation")
        ttl.setWordWrap(True)
        ttl.setFont(hud_font(10, QFont.Weight.Bold))
        ttl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        lay.addWidget(ttl)

        dtl = QLabel(detail)
        dtl.setAccessibleName("Exact resource details")
        dtl.setWordWrap(True)
        dtl.setFont(hud_font(8))
        dtl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        lay.addWidget(dtl)

        note_text = (
            "ALWAYS ALLOW applies only to this exact resource and read/list operation. "
            "You can revoke it in the resource permissions manager."
            if allow_always else
            "This operation is one-time only. No persistent grant can be created."
        )
        note = QLabel(note_text)
        note.setAccessibleName("Resource permission duration and scope notice")
        note.setAccessibleDescription(note_text)
        note.setWordWrap(True)
        note.setFont(hud_font(7))
        note.setStyleSheet(f"color: {C.AMB}; background: transparent;")
        lay.addWidget(note)

        row = QHBoxLayout()
        row.setSpacing(7)
        once = QPushButton("ALLOW ONCE")
        once.setAccessibleName("Allow this resource operation once")
        once.setAccessibleDescription("Approve only this exact operation one time.")
        once.setObjectName("resourcePermissionAllowOnce")
        once.setFixedHeight(32)
        once.setFont(hud_font(8, QFont.Weight.Bold))
        once.setCursor(Qt.CursorShape.PointingHandCursor)
        once.setStyleSheet(f"QPushButton {{ color: {C.GREEN}; background: transparent; border: 1px solid {C.GREEN}; border-radius: 3px; }} QPushButton:hover {{ background: rgba(0,255,136,35); }}")
        once.clicked.connect(lambda: self.answered.emit(self.request_id, "once"))
        row.addWidget(once)
        if allow_always:
            always = QPushButton("ALWAYS ALLOW")
            always.setAccessibleName("Always allow this exact resource read operation")
            always.setAccessibleDescription("Create a persistent grant for this exact resource and read/list operation only.")
            always.setObjectName("resourcePermissionAlwaysAllow")
            always.setFixedHeight(32)
            always.setFont(hud_font(8, QFont.Weight.Bold))
            always.setCursor(Qt.CursorShape.PointingHandCursor)
            always.setStyleSheet(f"QPushButton {{ color: {C.PRI}; background: transparent; border: 1px solid {C.PRI}; border-radius: 3px; }} QPushButton:hover {{ background: rgba(0,212,255,35); }}")
            always.clicked.connect(lambda: self.answered.emit(self.request_id, "always"))
            row.addWidget(always)
        deny = QPushButton("DENY")
        deny.setAccessibleName("Deny operating system resource access")
        deny.setAccessibleDescription("Reject this request. No resource access is granted.")
        deny.setObjectName("resourcePermissionDeny")
        deny.setFixedHeight(32)
        deny.setFont(hud_font(8))
        deny.setCursor(Qt.CursorShape.PointingHandCursor)
        deny.setStyleSheet(f"QPushButton {{ color: {C.TEXT_MED}; background: transparent; border: 1px solid {C.BORDER}; border-radius: 3px; }} QPushButton:hover {{ color: {C.TEXT}; border-color: {C.RED}; }}")
        deny.clicked.connect(lambda: self.answered.emit(self.request_id, "deny"))
        row.addWidget(deny)
        lay.addLayout(row)
        deny.setDefault(True)
        deny.setFocus()

    def _do_close(self):
        """Replacing the prompt is a denial, never implicit approval."""
        self.answered.emit(self.request_id, "deny")
        self.hide()

    def closeEvent(self, event):
        """Escape/window close is also a denial, never an implicit approval."""
        if self.isVisible():
            self.answered.emit(self.request_id, "deny")
        super().closeEvent(event)


class PermissionManagerOverlay(_HudOverlay):
    """Inspect and revoke assistant-pair-scoped persistent sharing grants."""
    _OW = 500

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status_message = "No permission changes have been made in this session."
        self.setAccessibleName("Permission manager")
        self.setAccessibleDescription("Review persistent assistant-to-assistant data sharing grants and revoke individual grants.")
        self.setFixedWidth(self._OW)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(18, 14, 18, 14)
        self._layout.setSpacing(8)
        self._rebuild()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _revoke_grant(self, sender: str, recipient: str, scope: str) -> None:
        """Revoke one selected grant and retain an accessible outcome across rebuild."""
        from core.permissions import revoke_grant
        try:
            revoked = revoke_grant(sender, recipient, scope)
        except (ValueError, OSError, RuntimeError) as exc:
            self._status_message = (
                f"Could not revoke {scope.replace('_', ' ')} permission from "
                f"{sender} to {recipient}. Error: {type(exc).__name__}."
            )
        else:
            self._status_message = (
                f"Revoked {scope.replace('_', ' ')} permission from {sender} to {recipient}."
                if revoked else
                f"No permission change: the {scope.replace('_', ' ')} grant from {sender} to {recipient} was not found."
            )
        QTimer.singleShot(0, self._rebuild)

    def _rebuild(self):
        self._clear_layout(self._layout)
        from core.permissions import list_grants
        from core.assistant_profiles import initialize_profiles
        profiles = initialize_profiles()
        grants = list_grants()
        hdr = QLabel("◈  PERMISSION MANAGER")
        hdr.setAccessibleName("Permission manager")
        hdr.setFont(hud_font(11, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        self._layout.addWidget(hdr)
        info = QLabel("Persistent grants are limited to one sender assistant, one recipient assistant and one data category. They do not grant device or filesystem access. Private adult-fantasy data can never receive a permanent grant.")
        info.setAccessibleName("Persistent permission scope and safety limits")
        info.setAccessibleDescription("Explains assistant-pair and category scope and confirms that device, filesystem and private adult-fantasy data are excluded.")
        info.setWordWrap(True)
        info.setFont(hud_font(7))
        info.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._layout.addWidget(info)
        status = QLabel(self._status_message)
        status.setAccessibleName("Permission manager action status")
        status.setAccessibleDescription(self._status_message)
        status.setWordWrap(True)
        status.setFont(hud_font(8))
        status.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._layout.addWidget(status)
        if not grants:
            empty = QLabel("No persistent sharing grants.")
            empty.setAccessibleName("No persistent permissions")
            empty.setAccessibleDescription("There are currently no saved assistant-to-assistant sharing grants.")
            empty.setFont(hud_font(9))
            empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            self._layout.addWidget(empty)
        for grant in grants:
            sender = profiles[grant["sender"]].display_name
            recipient = profiles[grant["recipient"]].display_name
            row_host = QWidget(self)
            row = QHBoxLayout(row_host)
            label = QLabel(f"{sender} → {recipient}  ·  {grant['scope'].replace('_', ' ').upper()}", row_host)
            label.setAccessibleName(f"Persistent grant: {sender} to {recipient}")
            label.setAccessibleDescription(f"Allows {sender} to share {grant['scope'].replace('_', ' ')} data with {recipient}.")
            label.setFont(hud_font(8, QFont.Weight.DemiBold))
            label.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
            row.addWidget(label, 1)
            revoke = QPushButton("REVOKE", row_host)
            revoke.setAccessibleName(f"Revoke {sender} to {recipient} {grant['scope']} permission")
            revoke.setAccessibleDescription("Immediately remove this specific persistent data-sharing grant.")
            revoke.setObjectName("permissionRevokeGrant")
            revoke.setFixedHeight(26)
            revoke.setFont(hud_font(7, QFont.Weight.Bold))
            revoke.setCursor(Qt.CursorShape.PointingHandCursor)
            revoke.setStyleSheet(f"QPushButton {{ color: {C.RED}; background: transparent; border: 1px solid {C.BORDER}; border-radius: 3px; }} QPushButton:hover {{ border-color: {C.RED}; }}")
            revoke.clicked.connect(
                lambda _=False, a=grant["sender"], r=grant["recipient"], s=grant["scope"]:
                    self._revoke_grant(a, r, s)
            )
            self._layout.addWidget(row_host)
        close = QPushButton("CLOSE")
        close.setAccessibleName("Close permission manager")
        close.setAccessibleDescription("Close the permission manager without changing any remaining grants.")
        close.setFixedHeight(30)
        close.setFont(hud_font(8))
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.hide)
        self._layout.addWidget(close)
        self.adjustSize()


class ResourcePermissionManagerOverlay(_HudOverlay):
    """Inspect and revoke persistent OS-resource grants, separate from P030 sharing."""
    _OW = 640

    def __init__(self, parent=None):
        super().__init__(parent)
        self._status_message = "No resource permission changes have been made."
        self._load_error = ""
        self.setAccessibleName("Operating system resource permissions manager")
        self.setAccessibleDescription(
            "Review exact-resource operating-system grants for each assistant and revoke them individually. "
            "This manager is separate from assistant-to-assistant data-sharing permissions."
        )
        self.setFixedWidth(self._OW)
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(8)

        header = QLabel("◈  RESOURCE ACCESS MANAGER")
        header.setAccessibleName("Operating system resource access manager")
        header.setFont(hud_font(11, QFont.Weight.Bold))
        header.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        root.addWidget(header)

        note = QLabel(
            "These are persistent, exact-resource read/list grants only. "
            "Writes, deletes, link opens and phone-app launches are one-time approvals. "
            "This list does not include temporary approvals or assistant-to-assistant data sharing."
        )
        note.setAccessibleName("Resource grant scope and limitations")
        note.setWordWrap(True)
        note.setFont(hud_font(7))
        note.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        root.addWidget(note)

        self.status_label = QLabel(self._status_message)
        self.status_label.setAccessibleName("Resource permission manager status")
        self.status_label.setAccessibleDescription(self._status_message)
        self.status_label.setWordWrap(True)
        self.status_label.setFont(hud_font(8))
        self.status_label.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        root.addWidget(self.status_label)

        self.scroll = QScrollArea(self)
        self.scroll.setAccessibleName("Persistent operating system resource grants")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.rows_host = QWidget(self.scroll)
        self.rows_layout = QVBoxLayout(self.rows_host)
        self.rows_layout.setContentsMargins(2, 2, 2, 2)
        self.rows_layout.setSpacing(7)
        self.scroll.setWidget(self.rows_host)
        root.addWidget(self.scroll, 1)

        close = QPushButton("CLOSE")
        close.setAccessibleName("Close resource permission manager")
        close.setAccessibleDescription("Close without changing any remaining resource grants.")
        close.setFixedHeight(30)
        close.setFont(hud_font(8))
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.hide)
        root.addWidget(close)
        self._rebuild()

    def _clear_rows(self):
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
            elif item.layout() is not None:
                while item.layout().count():
                    child = item.layout().takeAt(0)
                    if child.widget() is not None:
                        child.widget().deleteLater()

    def _set_status(self, message: str, *, error: bool = False):
        self._status_message = message
        self.status_label.setText(message)
        self.status_label.setAccessibleDescription(message)
        self.status_label.setStyleSheet(
            f"color: {C.RED if error else C.TEXT_DIM}; background: transparent;"
        )

    def _revoke_grant(self, grant: dict):
        from core.resource_permission_requests import revoke_grant
        try:
            revoked = revoke_grant(
                grant["profile"], grant["resource_type"],
                grant["operation"], grant["resource_id"],
            )
        except Exception as exc:
            self._set_status(
                f"Could not revoke this resource grant ({type(exc).__name__}). "
                "The stored grant file was not intentionally replaced.",
                error=True,
            )
        else:
            self._set_status(
                "Resource grant revoked."
                if revoked else
                "No change: this exact resource grant was not found.",
            )
        self._rebuild(preserve_status=True)

    def _rebuild(self, preserve_status: bool = False):
        from core.resource_permission_requests import list_grants
        self._clear_rows()
        try:
            grants = list_grants()
            self._load_error = ""
        except Exception as exc:
            grants = []
            self._load_error = (
                f"Resource grant store could not be safely read ({type(exc).__name__}). "
                "No access is inferred and no stored data was changed."
            )
        if self._load_error:
            self._set_status(self._load_error, error=True)
            return
        if not preserve_status:
            self._set_status(self._status_message)
        if not grants:
            empty = QLabel("No persistent operating-system resource grants.")
            empty.setAccessibleName("No persistent resource grants")
            empty.setAccessibleDescription(
                "There are no saved exact-resource read/list grants. One-time approvals are not stored here."
            )
            empty.setWordWrap(True)
            empty.setFont(hud_font(9))
            empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            self.rows_layout.addWidget(empty)
        try:
            from core.assistant_profiles import initialize_profiles
            profiles = initialize_profiles()
        except Exception:
            profiles = {}
        for index, grant in enumerate(grants):
            row_host = QWidget(self.rows_host)
            row = QHBoxLayout(row_host)
            row.setContentsMargins(6, 6, 6, 6)
            row.setSpacing(8)
            details = QVBoxLayout()
            profile = profiles.get(grant["profile"])
            display_name = getattr(profile, "display_name", grant["profile"])
            scope = QLabel(
                f"{display_name} ({grant['profile']})  ·  "
                f"{grant['resource_type'].upper()} / {grant['operation'].upper()}",
                row_host,
            )
            scope.setAccessibleName(f"Resource grant scope {index + 1}")
            scope.setFont(hud_font(8, QFont.Weight.Bold))
            scope.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
            details.addWidget(scope)
            identity = QLabel(grant["resource_id"], row_host)
            identity.setAccessibleName(f"Exact resource identity {index + 1}")
            identity.setAccessibleDescription(
                f"Persistent {grant['operation']} permission for this exact resource only."
            )
            identity.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            identity.setWordWrap(True)
            identity.setFont(hud_font(7))
            identity.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            details.addWidget(identity)
            row.addLayout(details, 1)
            revoke = QPushButton("REVOKE", row_host)
            revoke.setAccessibleName(
                f"Revoke {grant['profile']} {grant['resource_type']} {grant['operation']} grant"
            )
            revoke.setAccessibleDescription(
                "Remove this exact persistent operating-system resource permission."
            )
            revoke.setObjectName("resourcePermissionRevokeGrant")
            revoke.setFixedHeight(28)
            revoke.setFont(hud_font(7, QFont.Weight.Bold))
            revoke.setCursor(Qt.CursorShape.PointingHandCursor)
            revoke.setStyleSheet(
                f"QPushButton {{ color: {C.RED}; background: transparent; "
                f"border: 1px solid {C.BORDER}; border-radius: 3px; }}"
                f"QPushButton:hover {{ border-color: {C.RED}; }}"
            )
            revoke.clicked.connect(
                lambda _=False, selected=dict(grant): self._revoke_grant(selected)
            )
            row.addWidget(revoke)
            self.rows_layout.addWidget(row_host)
        self.rows_layout.addStretch(1)


class AudioDeviceOverlay(_HudOverlay):
    """Choose which microphone JARVIS listens to and which speakers it uses.

    Both audio streams used to open with no `device=` at all, so they always
    took the OS default — which on Windows moves by itself the moment a headset
    is plugged in. 'JARVIS can't hear me' is usually 'JARVIS is listening to the
    webcam'."""

    picked = pyqtSignal()      # emitted after Apply, when something changed

    # THESE EXIST BECAUSE QTimer.singleShot FROM A WORKER THREAD NEVER FIRES.
    #
    # The first version posted results back with `QTimer.singleShot(0, fn)` from
    # inside the audio thread. A QTimer belongs to the thread that creates it,
    # and that thread has no event loop — so the timer was created, never ran,
    # and the panel sat on "Speak now…" for ever while the recording finished
    # silently behind it. Reported as "I saw no sign of anything at all", which
    # is precisely what it looked like.
    #
    # A signal is the thread-safe way across: Qt queues it onto the receiving
    # object's thread, which for a widget is the GUI thread. Both carry only
    # plain values — never a widget — because the widgets belong to the GUI
    # thread and the worker must not touch them even to pass them along.
    _level_seen = pyqtSignal(int)          # 0-100, while recording
    _test_result = pyqtSignal(str, bool)   # sentence, was it good
    _routing_result = pyqtSignal(object)   # plain route snapshot from worker

    _OW = 460

    def __init__(self, parent=None, get_health=None):
        super().__init__(parent)
        self._get_health = get_health
        from core.audio_devices import list_devices, DEFAULT_LABEL
        from memory.config_manager import get_input_device, get_output_device

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            AudioDeviceOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)
        self.setAccessibleName("Audio device settings")
        self.setAccessibleDescription(
            "Choose microphone and speaker devices, test live input, inspect audio routing and adjust output volume."
        )
        self.setFixedWidth(self._OW)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(6)

        hdr = QLabel("🎧  AUDIO DEVICES")
        hdr.setAccessibleName("Audio devices")
        hdr.setFont(hud_font(12, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(hdr)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        lay.addWidget(sep)

        _combo_css = (
            f"QComboBox {{ background: #000d12; color: {C.TEXT}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
            f"QComboBox:hover {{ border-color: {C.BORDER_B}; }}"
            f"QComboBox QAbstractItemView {{ background: #000d12; color: {C.TEXT}; "
            f"selection-background-color: {C.PRI_GHO}; border: 1px solid {C.BORDER}; }}"
        )

        _test_css = (
            f"QPushButton {{ background: transparent; color: {C.TEXT_DIM}; "
            f"border: 1px solid {C.BORDER}; border-radius: 3px; }}"
            f"QPushButton:hover {{ color: {C.PRI}; border-color: {C.PRI_DIM}; }}"
            f"QPushButton:disabled {{ color: {C.BORDER}; }}"
        )

        def _row(label: str, kind: str, current: str) -> QComboBox:
            cap = QLabel(label)
            cap.setFont(hud_font(8))
            cap.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addWidget(cap)

            box = QComboBox()
            box.setAccessibleName("Microphone device" if kind == "input" else "Speaker device")
            box.setAccessibleDescription(
                "Choose the microphone BATMAN listens to." if kind == "input" else
                "Choose the output device BATMAN speaks through.")
            box.setFont(hud_font(9))
            box.setFixedHeight(30)
            box.setStyleSheet(_combo_css)
            # The list is served from a cache warmed on a background thread at
            # startup, so opening this panel never blocks the Qt thread on the
            # host audio API.
            box.addItem(DEFAULT_LABEL, "")
            for name in list_devices(kind):
                box.addItem(name, name)
            idx = box.findData(current) if current else 0
            box.setCurrentIndex(idx if idx >= 0 else 0)
            if current and idx < 0:
                # Saved device is not plugged in right now. Show it rather than
                # silently resetting the user's choice to default.
                box.addItem(f"{current}  (not connected)", current)
                box.setCurrentIndex(box.count() - 1)

            # THE ONE CHECK THE STARTUP PROBE CANNOT MAKE.
            #
            # core/audio_devices decides at launch whether a device opens and
            # whether it moves audio, and it does that with silence. A muted
            # microphone, a level slider at zero and a privacy shutter all pass
            # every one of those tests and still deliver a flat line — the only
            # thing that separates them from a working microphone is a person
            # speaking into it.
            #
            # So the button is here, beside the dropdown, in the panel somebody
            # opens when JARVIS cannot hear them. It replaces a loose
            # `ses_testi.py` in the project root that nobody would ever find.
            btn_row = QHBoxLayout(); btn_row.setSpacing(6)
            btn_row.addWidget(box, 1)
            test = QPushButton("TEST")
            test.setAccessibleName("Test microphone input" if kind == "input" else "Test speaker output")
            test.setAccessibleDescription(
                "Record a short microphone sample and report whether live input is detected." if kind == "input" else
                "Play a short speaker test and report whether output is working.")
            test.setFixedSize(64, 30)
            test.setFont(hud_font(8, QFont.Weight.Bold))
            test.setCursor(Qt.CursorShape.PointingHandCursor)
            test.setStyleSheet(_test_css)
            btn_row.addWidget(test)
            lay.addLayout(btn_row)

            # A meter, because a static label is indistinguishable from a hang.
            # Three seconds of "Speak now" with nothing moving was reported as
            # "I saw no sign of anything" — correctly, since nothing on screen
            # responded to the user's voice.
            meter = QProgressBar()
            meter.setAccessibleName("Microphone input level" if kind == "input" else "Speaker test progress")
            meter.setAccessibleDescription(
                "Shows the live microphone signal level during the input test." if kind == "input" else
                "Shows progress while the speaker output test is running.")
            meter.setRange(0, 100)
            meter.setValue(0)
            meter.setTextVisible(False)
            meter.setFixedHeight(6)
            meter.setStyleSheet(
                f"QProgressBar {{ background: #000d12; border: 1px solid {C.BORDER}; "
                f"border-radius: 3px; }}"
                f"QProgressBar::chunk {{ background: {C.PRI}; border-radius: 2px; }}")
            meter.hide()
            lay.addWidget(meter)

            result = QLabel("")
            result.setAccessibleName("Microphone test result" if kind == "input" else "Speaker test result")
            result.setAccessibleDescription("Reports the outcome of the live device test.")
            result.setWordWrap(True)
            result.setFont(hud_font(7))
            result.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addWidget(result)

            test.clicked.connect(
                lambda _=False, k=kind, b=box, t=test, r=result, m=meter:
                    self._run_test(k, b, t, r, m))
            return box

        # Which row is being tested right now. One at a time — the button is
        # disabled for the duration — so a single slot is enough, and it keeps
        # widgets off the signal payload.
        self._active = None                # (button, label, meter)
        self._level_seen.connect(self._on_level)
        self._test_result.connect(self._on_result)

        self._in_box  = _row("MICROPHONE — what JARVIS hears you with",
                             "input", get_input_device())
        lay.addSpacing(4)
        self._out_box = _row("SPEAKERS — what JARVIS talks through",
                             "output", get_output_device())

        # ── Live routing dashboard ───────────────────────────────────────────
        # Topology inspection is cheap, but it still calls the host audio API.
        # Keep it off Qt's thread and never open/probe a stream here: the live
        # conversation may own an exclusive endpoint already.
        route_sep = QFrame(); route_sep.setFrameShape(QFrame.Shape.HLine)
        route_sep.setStyleSheet(f"color: {C.BORDER}; margin: 3px 0;")
        lay.addWidget(route_sep)

        route_hdr = QLabel("LIVE ROUTING STATUS")
        route_hdr.setFont(hud_font(8, QFont.Weight.Bold))
        route_hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        lay.addWidget(route_hdr)

        self._route_input = QLabel("MIC  •  Checking endpoint…")
        self._route_input.setAccessibleName("Microphone routing status")
        self._route_input.setAccessibleDescription("Shows the configured and active microphone endpoint and fallback state.")
        self._route_output = QLabel("SPK  •  Checking endpoint…")
        self._route_output.setAccessibleName("Speaker routing status")
        self._route_output.setAccessibleDescription("Shows the configured and active speaker endpoint and fallback state.")
        self._route_health = QLabel("RUNTIME  •  Waiting for stream metrics…")
        self._route_health.setAccessibleName("Audio runtime health")
        self._route_health.setAccessibleDescription("Shows recent microphone and speaker stream activity.")
        for route_label in (self._route_input, self._route_output, self._route_health):
            route_label.setWordWrap(True)
            route_label.setFont(hud_font(7))
            route_label.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addWidget(route_label)

        route_actions = QHBoxLayout(); route_actions.setSpacing(6)
        self._route_refresh = QPushButton("REFRESH ROUTING")
        self._route_refresh.setAccessibleName("Refresh audio routing status")
        self._route_refresh.setAccessibleDescription("Recheck which microphone and speaker endpoints are configured and available.")
        self._route_refresh.setFixedHeight(26)
        self._route_refresh.setFont(hud_font(7, QFont.Weight.Bold))
        self._route_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self._route_refresh.setStyleSheet(_test_css)
        self._route_refresh.clicked.connect(self._refresh_routing)
        route_actions.addWidget(self._route_refresh)
        route_hint = QLabel("Topology only — TEST checks live signal.")
        route_hint.setWordWrap(True)
        route_hint.setFont(hud_font(6))
        route_hint.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        route_actions.addWidget(route_hint, 1)
        lay.addLayout(route_actions)

        self._routing_busy = False
        self._routing_result.connect(self._on_routing_result)
        self._routing_timer = QTimer(self)
        self._routing_timer.setInterval(4000)
        self._routing_timer.timeout.connect(self._refresh_routing)
        self._routing_timer.start()
        self._in_box.currentIndexChanged.connect(self._refresh_routing)
        self._out_box.currentIndexChanged.connect(self._refresh_routing)
        self._refresh_routing()

        # ── Output volume, beside the output device ──────────────────────────
        #
        # Choosing "Realtek(R) Audio" here and finding it far too quiet used to
        # mean leaving this panel, opening the system sound settings, finding
        # the same endpoint again and moving a slider there. The volume belongs
        # next to the device it applies to.
        _vol_now = None
        try:
            from core.audio_devices import get_output_volume
            # The SELECTED output, not the system default. Somebody puts the
            # assistant on their speakers and keeps everything else in their
            # headphones; a slider labelled with one device that moves the
            # other is worse than no slider at all.
            _vol_now = get_output_volume(self._out_box.currentData() or "")
        except Exception:
            pass

        if _vol_now is not None:
            vcap = QLabel("OUTPUT VOLUME")
            vcap.setFont(hud_font(8))
            vcap.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            lay.addSpacing(4)
            lay.addWidget(vcap)

            vrow = QHBoxLayout(); vrow.setSpacing(8)
            self._vol = QSlider(Qt.Orientation.Horizontal)
            self._vol.setAccessibleName("Speaker output volume")
            self._vol.setAccessibleDescription("Adjust the volume of the selected speaker device from zero to one hundred percent.")
            self._vol.setRange(0, 100)
            self._vol.setValue(int(_vol_now))
            self._vol.setFixedHeight(22)
            self._vol.setStyleSheet(
                f"QSlider::groove:horizontal {{ background: #000d12; height: 4px; "
                f"border: 1px solid {C.BORDER}; border-radius: 2px; }}"
                f"QSlider::sub-page:horizontal {{ background: {C.PRI_DIM}; "
                f"border-radius: 2px; }}"
                f"QSlider::handle:horizontal {{ background: {C.PRI}; width: 10px; "
                f"margin: -5px 0; border-radius: 5px; }}")
            self._vol_lbl = QLabel(f"{int(_vol_now)}%")
            self._vol_lbl.setAccessibleName("Speaker output volume value")
            self._vol_lbl.setAccessibleDescription("Current output volume percentage for the selected speaker device.")
            self._vol_lbl.setFont(hud_font(8))
            self._vol_lbl.setFixedWidth(40)
            self._vol_lbl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
            vrow.addWidget(self._vol, 1)
            vrow.addWidget(self._vol_lbl)
            lay.addLayout(vrow)

            # valueChanged fires for every pixel of a drag, and each one is a
            # COM call into the audio endpoint. sliderReleased fires once, when
            # the user has decided — the label still follows the handle so the
            # number moves while they drag.
            self._vol.valueChanged.connect(
                lambda v: self._vol_lbl.setText(f"{v}%"))
            self._vol.sliderReleased.connect(self._apply_volume)
            self._out_box.currentIndexChanged.connect(
                lambda _i: self._volume_follows_device())

        note = QLabel("Applying reconnects the session. Your conversation is kept.")
        note.setWordWrap(True)
        note.setFont(hud_font(7))
        note.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        lay.addSpacing(6)
        lay.addWidget(note)

        row = QHBoxLayout(); row.setSpacing(8)
        ok = QPushButton("▸  APPLY")
        ok.setAccessibleName("Apply audio device settings")
        ok.setAccessibleDescription("Save the selected microphone and speaker devices and reconnect the session if required.")
        ok.setFixedHeight(32)
        ok.setFont(hud_font(9, QFont.Weight.Bold))
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 3px; }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border-color: {C.PRI}; }}
        """)
        ok.clicked.connect(self._apply)
        row.addWidget(ok)

        cancel = QPushButton("CLOSE")
        cancel.setAccessibleName("Close audio device settings")
        cancel.setAccessibleDescription("Close audio device settings without applying the current selections.")
        cancel.setFixedHeight(32)
        cancel.setFont(hud_font(9))
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        cancel.clicked.connect(self.hide)
        row.addWidget(cancel)
        lay.addLayout(row)

    def _refresh_routing(self):
        """Refresh configured and fallback endpoints without opening streams."""
        if self._routing_busy:
            return
        self._routing_busy = True
        self._route_refresh.setEnabled(False)
        input_name = self._in_box.currentData() or ""
        output_name = self._out_box.currentData() or ""

        def _work():
            from core.audio_devices import routing_status
            try:
                result = {
                    "input": routing_status(input_name, "input"),
                    "output": routing_status(output_name, "output"),
                    "health": self._get_health() if callable(self._get_health) else None,
                    "error": "",
                }
            except Exception as exc:
                result = {"input": None, "output": None, "health": None,
                          "error": str(exc)}
            self._routing_result.emit(result)

        threading.Thread(target=_work, daemon=True,
                         name="audio-routing-status").start()

    def _on_routing_result(self, result):
        """Render a worker-produced route snapshot on the GUI thread."""
        self._routing_busy = False
        self._route_refresh.setEnabled(True)
        if result.get("error"):
            message = f"ROUTING STATUS UNAVAILABLE  •  {result['error']}"
            self._route_input.setText("MIC  •  " + message)
            self._route_output.setText("SPK  •  " + message)
            for label in (self._route_input, self._route_output):
                label.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            return

        for kind, label, prefix in (
            ("input", self._route_input, "MIC"),
            ("output", self._route_output, "SPK"),
        ):
            route = result.get(kind) or {}
            state = route.get("state", "unavailable")
            target = route.get("target", "Unknown endpoint")
            api = route.get("host_api", "—")
            configured = route.get("configured", "System default")
            if state == "fallback":
                status = "FALLBACK — saved device missing"
                color = "#ffb45e"
            elif state == "unavailable":
                status = "NO ENDPOINT AVAILABLE"
                color = "#ff6b6b"
            elif state == "system-default":
                status = "SYSTEM DEFAULT"
                color = C.ACC2
            else:
                status = "SELECTED DEVICE PRESENT"
                color = C.PRI
            label.setText(
                f"{prefix}  •  {status}\n"
                f"Target: {target}  |  API: {api}\n"
                f"Saved choice: {configured}"
            )
            label.setStyleSheet(f"color: {color}; background: transparent;")

        health = result.get("health")
        if not isinstance(health, dict):
            self._route_health.setText("RUNTIME  •  Stream metrics unavailable")
            self._route_health.setStyleSheet(
                f"color: {C.TEXT_DIM}; background: transparent;")
        else:
            mic_age = health.get("input_age_s")
            out_age = health.get("output_age_s")
            mic_seen = "not yet" if mic_age is None else f"{mic_age:.1f}s ago"
            out_seen = "not yet" if out_age is None else f"{out_age:.1f}s ago"
            self._route_health.setText(
                f"RUNTIME  •  MIC callbacks {health.get('input_callbacks', 0)} "
                f"/ overflows {health.get('input_overflows', 0)} "
                f"/ last {mic_seen}\n"
                f"SPK writes {health.get('output_writes', 0)} "
                f"/ errors {health.get('output_errors', 0)} "
                f"/ last {out_seen}\n"
                f"Reconnects {health.get('reconnects', 0)} "
                f"/ fallbacks {health.get('fallbacks', 0)}"
            )
            degraded = (
                health.get("input_overflows", 0)
                or health.get("input_underflows", 0)
                or health.get("output_errors", 0)
                or health.get("fallbacks", 0)
            )
            self._route_health.setStyleSheet(
                f"color: {'#ffb45e' if degraded else C.TEXT_DIM}; "
                "background: transparent;")
            last_error = str(health.get("last_error") or "").strip()
            if last_error:
                self._route_health.setToolTip(last_error)

    def showEvent(self, event):
        super().showEvent(event)
        if hasattr(self, "_routing_timer"):
            self._routing_timer.start()
            self._refresh_routing()

    def hideEvent(self, event):
        if hasattr(self, "_routing_timer"):
            self._routing_timer.stop()
        super().hideEvent(event)

    def _apply_volume(self):
        """Set the system output volume from the slider, off the Qt thread.

        The Windows path goes through COM, which can block for tens of
        milliseconds; that is not long enough to see but is long enough to
        stutter a drag, and there is no reason to make the interface wait for
        it.
        """
        import threading
        value = self._vol.value()
        device = self._out_box.currentData() or ""

        def _work():
            from core import audio_devices
            if not audio_devices.set_output_volume(value, device):
                print(f"[Audio] the volume of '{device}' could not be set "
                      f"to {value}%")

        threading.Thread(target=_work, daemon=True, name="audio-volume").start()

    def _volume_follows_device(self):
        """Re-read the slider when the chosen output changes.

        Each device keeps its own level, so leaving the handle where it was
        would show the previous device's volume against the new device's name —
        and the next drag would then jump it there.
        """
        if not hasattr(self, "_vol"):
            return
        try:
            from core.audio_devices import get_output_volume
            now = get_output_volume(self._out_box.currentData() or "")
        except Exception:
            now = None
        if now is None:
            return
        self._vol.blockSignals(True)
        self._vol.setValue(int(now))
        self._vol.blockSignals(False)
        self._vol_lbl.setText(f"{int(now)}%")

    def _run_test(self, kind, box, button, label, meter=None):
        """Record or play for real, off the Qt thread.

        Both calls block for seconds — recording waits for the user to speak,
        the tone waits for itself — and doing that on the Qt thread freezes the
        HUD, which is the mistake Mark LV already paid for once with a 2.1
        second wake-word import in the settings drawer.

        Results come back by signal, not by timer. See the note on
        `_level_seen` above for why that distinction is the whole feature.
        """
        import threading

        name = box.currentData() or ""
        self._active = (button, label, meter)
        button.setEnabled(False)
        label.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        label.setText("Speak now…" if kind == "input" else "Playing a tone…")
        if meter is not None and kind == "input":
            meter.setValue(0)
            meter.show()

        def _work():
            from core import audio_devices
            try:
                if kind == "input":
                    res = audio_devices.measure_input(
                        name,
                        on_level=lambda f: self._level_seen.emit(int(f * 100)))
                    text = f"peak {res['peak']}  —  {res['verdict']}"
                else:
                    res = audio_devices.play_tone(name)
                    text = res["verdict"]
                good = bool(res.get("ok", False))
            except Exception as e:
                text, good = f"The test itself failed: {e}", False
            self._test_result.emit(text, good)

        threading.Thread(target=_work, daemon=True, name=f"audio-test-{kind}").start()

    def _on_level(self, value: int):
        """A live level, already on the GUI thread thanks to the signal."""
        if self._active and self._active[2] is not None:
            self._active[2].setValue(max(0, min(100, value)))

    def _on_result(self, text: str, good: bool):
        if not self._active:
            return
        button, label, meter = self._active
        self._active = None
        button.setEnabled(True)
        if meter is not None:
            meter.setValue(0)
            meter.hide()
        label.setStyleSheet(
            f"color: {C.PRI if good else C.TEXT_DIM}; background: transparent;")
        label.setText(text)

    def _apply(self):
        from memory.config_manager import (
            get_input_device, get_output_device,
            save_input_device, save_output_device,
        )
        new_in  = self._in_box.currentData()  or ""
        new_out = self._out_box.currentData() or ""
        changed = (new_in != get_input_device()) or (new_out != get_output_device())
        save_input_device(new_in)
        save_output_device(new_out)
        self.hide()
        # Only rebuild the session if something actually moved — a no-op Apply
        # should not cost a reconnect.
        if changed:
            self.picked.emit()


class MemoryOverlay(_HudOverlay):
    """Everything JARVIS has stored about you, and when it learned it.

    Memory used to be a 2200-character store that deleted its oldest entries
    when full and mentioned it only on stdout. The cap is gone; this panel is
    the other half of that change — a memory you cannot inspect is a memory you
    cannot trust, and 'delete' has to be something the person can do."""

    _OW = 520

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            MemoryOverlay {{
                background: rgba(0, 6, 10, 246);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)
        self.setAccessibleName("Assistant memory viewer")
        self.setAccessibleDescription(
            "Inspect facts stored for the active assistant profile, review their category and update date, and remove individual saved facts."
        )
        self.setFixedWidth(self._OW)

        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(20, 16, 20, 16)
        self._lay.setSpacing(5)
        #: What is typed in the search box. Kept across rebuilds so forgetting a fact does not
        #: throw the person's search away.
        self._query = ""
        self._search_rows = []
        self._search_status = None
        self._rebuild()

    def _clear_layout(self):
        """Take every item out of the layout and detach it from the widget tree
        in this call.

        deleteLater() on its own is not enough: it queues destruction for the
        next event-loop pass, and until then the old rows are still children of
        this widget and still paint — which is what drew half of the previous
        panel over the new one. setParent(None) removes them from the tree now;
        deleteLater() then frees them safely."""
        while self._lay.count():
            item = self._lay.takeAt(0)
            w = item.widget()
            if w is not None:
                # hide() stops it painting in this frame; deleteLater() frees it
                # safely afterwards. setParent(None) would also stop the paint,
                # but it turns the widget into a top-level window for the moment
                # between the two calls, which is not something to leave lying
                # around inside a click handler.
                w.hide()
                w.deleteLater()
                continue
            sub = item.layout()
            if sub is not None:
                while sub.count():
                    si = sub.takeAt(0)
                    sw = si.widget()
                    if sw is not None:
                        sw.hide()
                        sw.deleteLater()
                sub.deleteLater()

    def _settle(self, before):
        """Size the panel to its content, re-centre it, and repaint what the old
        size covered.

        The re-size has to happen here rather than at the end of _rebuild
        because Qt has not polished the freshly-created children at that point,
        so the size hint it would read is the empty-layout one. Measured: a
        first adjustSize() returned 32 px for a panel whose content needed 155,
        and a second call — after the same widgets had been through the event
        loop — returned 155. So this runs twice: once now, once on the next
        turn, from _rebuild.

        The re-centre and the repaint are needed because the overlay is placed
        by hand and is in no layout: shrinking it leaves it off-centre and
        leaves its former pixels on screen, since nothing tells the parent that
        region changed. The repaint has to cover the union of the old and new
        rectangles."""
        self._lay.invalidate()
        self._lay.activate()
        self.updateGeometry()
        self.adjustSize()

        p = self.parentWidget()
        if p is None:
            self.update()
            return
        self.move(max(0, (p.width()  - self.width())  // 2),
                  max(0, (p.height() - self.height()) // 2))
        p.update(before.united(self.geometry()))
        self.update()

    def _rebuild(self):
        before = self.geometry()
        self._clear_layout()

        from memory.memory_manager import memory_review_snapshot, MemoryReviewError
        from core.runtime_identity import runtime_profile
        profile = runtime_profile()
        try:
            snapshot = memory_review_snapshot(profile.id)
            rows = snapshot["facts"]
            sessions = snapshot["sessions"]
            store = snapshot["path"]
            review_error = ""
        except MemoryReviewError as exc:
            rows, sessions = [], []
            store = None
            review_error = str(exc)

        # The private side never appears here, and the panel says how many rows it did not show
        # rather than pretending they were never stored. core.private_visibility is the rule; this
        # is the surface that applies it (Ahmed, 31 Dec: nothing counts as done until the interface
        # reaches it).
        hidden_private = 0
        try:
            from core.private_visibility import for_normal
            rows, hidden_rows = for_normal(rows)
            sessions, hidden_sessions = for_normal(sessions)
            hidden_private = hidden_rows + hidden_sessions
        except Exception as exc:                        # noqa: BLE001 — a filter that fails closes
            rows, sessions, hidden_private = [], [], 0
            review_error = review_error or f"private rows could not be filtered: {exc}"

        hdr = QLabel(f"🧠  WHAT {profile.display_name.upper()} REMEMBERS")
        hdr.setAccessibleName(f"Memory for {profile.display_name}")
        hdr.setAccessibleDescription("Shows saved facts for the currently active assistant profile only.")
        hdr.setFont(hud_font(12, QFont.Weight.Bold))
        hdr.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        self._lay.addWidget(hdr)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        self._lay.addWidget(sep)

        # One box over everything this panel holds. The matching is core.universal_search, so the
        # Arabic is matched the way it is written (diacritics and the alef/yaa forms do not decide a
        # hit), every result says where it came from, and a record that says it belongs to the
        # private side is never returned by an ordinary search.
        self._search_rows = []
        search_box = QLineEdit()
        search_box.setAccessibleName("Search saved memory")
        search_box.setAccessibleDescription(
            "Filters the saved facts and session summaries below by the words typed. Every word has to "
            "be there. Private mode records are never returned here.")
        search_box.setPlaceholderText("ابحث في اللي متخزن — كل الكلمات لازم تكون موجودة")
        search_box.setFixedHeight(28)
        search_box.setFont(hud_font(8))
        search_box.setStyleSheet(f"""
            QLineEdit {{ background: transparent; color: {C.TEXT}; border: 1px solid {C.BORDER};
                border-radius: 3px; padding: 0 8px; }}
            QLineEdit:focus {{ border: 1px solid {C.PRI}; }}
        """)
        search_box.setText(self._query)
        search_box.textChanged.connect(self._on_search_text)
        self._lay.addWidget(search_box)
        self._search_status = QLabel("")
        self._search_status.setAccessibleName("Search result count")
        self._search_status.setWordWrap(True)
        self._search_status.setFont(hud_font(7, QFont.Weight.Bold))
        self._search_status.setStyleSheet(f"color: {C.ACC2}; background: transparent;")
        self._search_status.setVisible(False)
        self._lay.addWidget(self._search_status)

        if hidden_private:
            from core.private_visibility import HIDDEN_NOTE
            hidden_label = QLabel(f"{hidden_private} — {HIDDEN_NOTE}")
            hidden_label.setAccessibleName("Rows hidden because they belong to the private mode")
            hidden_label.setAccessibleDescription(
                "Counts the memory rows that belong to the private mode and are not shown here. "
                "Their text is never displayed outside the private screen.")
            hidden_label.setWordWrap(True)
            hidden_label.setFont(hud_font(7, QFont.Weight.Bold))
            hidden_label.setStyleSheet(f"color: {C.ACC2}; background: transparent;")
            self._lay.addWidget(hidden_label)

        if review_error:
            cap = QLabel("MEMORY REVIEW BLOCKED — " + html.escape(review_error))
            cap.setAccessibleName("Memory review blocked because the stored file is invalid")
            cap.setWordWrap(True)
            cap.setFont(hud_font(8, QFont.Weight.Bold))
            cap.setStyleSheet(f"color: {C.RED}; background: transparent;")
            self._lay.addWidget(cap)
        else:
            location = store.relative_to(store.parents[2]).as_posix()
            cap = QLabel(f"{len(rows)} stored facts · {len(sessions)} session summaries. "
                         f"Nothing here is sent anywhere; local file: {html.escape(location)}")
            cap.setAccessibleName("Memory storage and privacy summary")
            cap.setAccessibleDescription("Reports the number of saved facts and session summaries and the local storage location for this assistant profile.")
            cap.setWordWrap(True)
            cap.setFont(hud_font(7))
            cap.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            self._lay.addWidget(cap)

        quota_error = ""
        quota_info = None
        try:
            from core.assistant_memory_quota import assistant_memory_quota_snapshot
            quota_info = assistant_memory_quota_snapshot(profile.id, store)
        except (OSError, ValueError, RuntimeError) as exc:
            quota_error = str(exc)
        if quota_info is not None:
            used_mb = quota_info["used_bytes"] / (1024 ** 2)
            quota_mb = quota_info["quota_bytes"] / (1024 ** 2)
            remaining_mb = quota_info["remaining_bytes"] / (1024 ** 2)
            state = " · WARNING: near quota" if quota_info["warning"] else ""
            if quota_info["full"]:
                state = " · FULL: new memory growth is blocked"
            quota_label = QLabel(
                f"MEMORY STORAGE · {used_mb:.2f} MB used / {quota_mb:.2f} MB quota · "
                f"{remaining_mb:.2f} MB remaining{state}"
            )
            quota_label.setAccessibleName("Assistant memory quota usage")
            quota_label.setAccessibleDescription(
                "Shows measured storage used, configured quota, remaining capacity, and whether the quota warning or full threshold has been reached."
            )
            quota_label.setWordWrap(True)
            quota_label.setFont(hud_font(7, QFont.Weight.Bold))
            quota_label.setStyleSheet(
                f"color: {C.RED if quota_info['full'] else C.ACC2 if quota_info['warning'] else C.TEXT_DIM}; "
                "background: transparent;"
            )
            self._lay.addWidget(quota_label)
        elif quota_error:
            quota_label = QLabel("MEMORY QUOTA STATUS UNAVAILABLE — " + html.escape(quota_error))
            quota_label.setAccessibleName("Assistant memory quota settings unavailable")
            quota_label.setWordWrap(True)
            quota_label.setFont(hud_font(7, QFont.Weight.Bold))
            quota_label.setStyleSheet(f"color: {C.RED}; background: transparent;")
            self._lay.addWidget(quota_label)

        quota_btn = QPushButton("SET MEMORY QUOTA")
        quota_btn.setAccessibleName("Set storage quota for this assistant memory")
        quota_btn.setAccessibleDescription(
            "Change only this assistant's memory storage ceiling in megabytes. Existing memory is never deleted or trimmed when the quota changes."
        )
        quota_btn.setFixedHeight(28)
        quota_btn.setFont(hud_font(8, QFont.Weight.Bold))
        quota_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        quota_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.ACC2};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        quota_btn.clicked.connect(
            lambda: self._set_memory_quota(profile.id, profile.display_name,
                                           quota_info["quota_bytes"] if quota_info else None)
        )
        self._lay.addWidget(quota_btn)

        if review_error:
            pass
        elif not rows and not sessions:
            empty = QLabel("Nothing stored yet.")
            empty.setAccessibleName("No saved memory facts")
            empty.setAccessibleDescription("The active assistant profile has no saved memory facts.")
            empty.setFont(hud_font(9))
            empty.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            self._lay.addWidget(empty)
        else:
            scroll = QScrollArea()
            scroll.setAccessibleName("Saved memory facts")
            scroll.setAccessibleDescription("Scroll through saved facts and session summaries for the active assistant. Each row includes a control to remove only that selected item after confirmation.")
            scroll.setWidgetResizable(True)
            scroll.setFixedHeight(min(420, 34 * (len(rows) + len(sessions)) + 30))
            scroll.setStyleSheet(
                f"QScrollArea {{ border: 1px solid {C.BORDER}; border-radius: 3px; "
                f"background: transparent; }}"
            )
            inner = QWidget()
            ilay  = QVBoxLayout(inner)
            ilay.setContentsMargins(6, 6, 6, 6)
            ilay.setSpacing(3)

            for r in rows:
                line = QHBoxLayout(); line.setSpacing(6)
                safe_key = html.escape(str(r["key"]).replace("_", " "))
                safe_value = html.escape(str(r["value"]))
                txt = QLabel(f"<b>{safe_key}</b> "
                             f"<span style='color:{C.TEXT_MED}'>— {safe_value}</span>")
                txt.setAccessibleName(f"Saved fact: {r['key'].replace('_', ' ')}")
                txt.setAccessibleDescription(f"Saved memory value: {r['value']}")
                txt.setWordWrap(True)
                txt.setFont(hud_font(8))
                txt.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
                line.addWidget(txt, 1)

                meta = QLabel(f"{html.escape(str(r['category'])[:4])} · {html.escape(str(r['updated'] or '—'))}")
                meta.setAccessibleName(f"Memory category and update date for {r['key']}")
                meta.setAccessibleDescription(f"Category: {r['category']}. Last updated: {r['updated'] or 'unknown'}")
                meta.setFont(hud_font(7))
                meta.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
                line.addWidget(meta)

                rm = QPushButton("✕")
                rm.setAccessibleName(f"Forget saved memory fact {r['key']}")
                rm.setAccessibleDescription(f"Remove the saved fact {r['key']} from the {r['category']} memory category for this assistant profile.")
                rm.setFixedSize(20, 20)
                rm.setFont(hud_font(8, QFont.Weight.Bold))
                rm.setCursor(Qt.CursorShape.PointingHandCursor)
                rm.setToolTip("Forget this")
                rm.setStyleSheet(f"""
                    QPushButton {{ background: transparent; color: {C.TEXT_DIM};
                        border: 1px solid {C.BORDER}; border-radius: 3px; }}
                    QPushButton:hover {{ color: {C.RED}; border-color: {C.RED}; }}
                """)
                rm.clicked.connect(
                    lambda _=False, c=r["category"], k=r["key"], p=profile.id,
                           fp=r["fingerprint"]: self._forget(c, k, p, fp))
                line.addWidget(rm)

                holder = QWidget()
                holder.setLayout(line)
                ilay.addWidget(holder)
                self._search_rows.append((f"fact:{r['key']}", holder, {
                    "source": "memory", "id": f"fact:{r['key']}",
                    "title": f"{r['key']} — {r['value']}", "text": str(r["value"]),
                    "updated": str(r["updated"] or ""),
                }))

            if sessions:
                session_title = QLabel("SESSION HISTORY")
                session_title.setAccessibleName("Saved session summaries")
                session_title.setFont(hud_font(8, QFont.Weight.Bold))
                session_title.setStyleSheet(f"color: {C.ACC2}; background: transparent;")
                ilay.addWidget(session_title)
                for session in sessions:
                    line = QHBoxLayout()
                    line.setSpacing(6)
                    date_text = html.escape(str(session["date"] or "Undated"))
                    summary_text = html.escape(str(session["summary"]))
                    summary_label = QLabel(
                        f"<b>{date_text}</b> — "
                        f"<span style='color:{C.TEXT_MED}'>{summary_text}</span>"
                    )
                    summary_label.setAccessibleName(f"Session summary {session['index'] + 1}")
                    summary_label.setAccessibleDescription(str(session["summary"]))
                    summary_label.setWordWrap(True)
                    summary_label.setFont(hud_font(8))
                    summary_label.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
                    line.addWidget(summary_label, 1)
                    remove_session = QPushButton("✕")
                    remove_session.setAccessibleName(f"Forget session summary {session['index'] + 1}")
                    remove_session.setAccessibleDescription("Remove only this selected session summary after confirmation.")
                    remove_session.setFixedSize(20, 20)
                    remove_session.setFont(hud_font(8, QFont.Weight.Bold))
                    remove_session.setCursor(Qt.CursorShape.PointingHandCursor)
                    remove_session.setToolTip("Forget this session summary")
                    remove_session.setStyleSheet(f"""
                        QPushButton {{ background: transparent; color: {C.TEXT_DIM};
                            border: 1px solid {C.BORDER}; border-radius: 3px; }}
                        QPushButton:hover {{ color: {C.RED}; border-color: {C.RED}; }}
                    """)
                    remove_session.clicked.connect(
                        lambda _=False, p=profile.id, idx=session["index"],
                               fp=session["fingerprint"]: self._forget_session(p, idx, fp)
                    )
                    line.addWidget(remove_session)
                    holder = QWidget()
                    holder.setLayout(line)
                    ilay.addWidget(holder)
                    self._search_rows.append((f"session:{session['index']}", holder, {
                        "source": "session", "id": f"session:{session['index']}",
                        "title": f"{session['date'] or 'undated'} — {session['summary']}",
                        "text": str(session["summary"]),
                        "updated": str(session["date"] or ""),
                    }))
            ilay.addStretch()
            scroll.setWidget(inner)
            self._lay.addWidget(scroll)

        export_btn = QPushButton("EXPORT MEMORY JSON")
        export_btn.setAccessibleName("Export this assistant's complete memory as a local JSON file")
        export_btn.setAccessibleDescription(
            "Choose a local destination for a verified copy of this assistant profile's complete memory. Existing files are never overwritten and no data is uploaded."
        )
        export_btn.setFixedHeight(30)
        export_btn.setFont(hud_font(9, QFont.Weight.Bold))
        export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        export_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.ACC2};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        export_btn.clicked.connect(lambda: self._export_memory(profile.id, profile.display_name))
        self._lay.addWidget(export_btn)

        close = QPushButton("CLOSE")
        close.setAccessibleName("Close assistant memory viewer")
        close.setAccessibleDescription("Close the memory viewer without changing saved facts.")
        close.setFixedHeight(30)
        close.setFont(hud_font(9))
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        close.clicked.connect(self.hide)
        self._lay.addWidget(close)

        self._apply_search()

        self._settle(before)
        # …and again once Qt has polished the new children, because the size
        # hint is not final until then. Harmless when the first pass already
        # got it right: _settle is idempotent.
        QTimer.singleShot(0, lambda g=before: self._settle(g))

    # --- search -----------------------------------------------------------

    def _on_search_text(self, text: str) -> None:
        self._query = str(text or "")
        self._apply_search()

    def _apply_search(self) -> None:
        """Show only the rows the core says the words keep, and print the one line it gives back.

        Nothing is rebuilt and nothing is re-read: the rows are already on screen and this only
        decides which of them are shown, so typing never loses the cursor or the scroll position.
        """
        from core import universal_search

        rows = getattr(self, "_search_rows", [])
        result = universal_search.visible_ids(
            [record for _rid, _holder, record in rows], self._query)
        keep = set(result["ids"])
        for rid, holder, _record in rows:
            holder.setVisible(rid in keep)
        status = getattr(self, "_search_status", None)
        if status is not None:
            status.setText(result["note"])
            status.setVisible(bool(result["note"]))

    def _set_memory_quota(self, profile_id: str, display_name: str, current_bytes=None):
        from core.assistant_memory_quota import set_assistant_memory_quota

        current_mb = max(0.01, (current_bytes or 10 * 1024 * 1024) / (1024 ** 2))
        value, accepted = QInputDialog.getDouble(
            self, f"{display_name} memory quota",
            "Maximum memory storage for this assistant (MB):",
            current_mb, 0.01, 102400.0, 2, step=0.25,
        )
        if not accepted:
            return
        try:
            set_assistant_memory_quota(profile_id, int(value * 1024 * 1024))
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Memory quota was not changed", str(exc))
            return
        QMessageBox.information(
            self, "Memory quota updated",
            f"{display_name} now has a {value:,.2f} MB memory quota. "
            "Existing memory was not deleted, trimmed, or overwritten."
        )
        self._rebuild()

    def _export_memory(self, profile_id: str, display_name: str):
        from memory.memory_manager import memory_path_for_profile_readonly
        from core.memory_export import export_memory_file, MemoryExportError

        source = memory_path_for_profile_readonly(profile_id)
        suggested = f"batman-memory-{profile_id}.json"
        destination, _ = QFileDialog.getSaveFileName(
            self, f"Export {display_name} memory", str(source.parent / suggested),
            "JSON files (*.json)"
        )
        if not destination:
            return
        try:
            result = export_memory_file(source, destination)
        except (OSError, ValueError, MemoryExportError) as exc:
            QMessageBox.warning(self, "Memory export not completed", str(exc))
            return
        QMessageBox.information(
            self, "Memory export verified",
            f"Complete memory export saved locally.\n"
            f"Bytes: {result['bytes']:,}\nSHA-256: {result['sha256']}\n"
            "No data was uploaded. The original memory was not changed."
        )

    def _forget(self, category: str, key: str, profile_id: str, fingerprint: str):
        from memory.memory_manager import delete_reviewed_memory_fact, MemoryReviewError
        answer = QMessageBox.question(
            self, "Confirm memory deletion",
            f"Delete only the saved fact '{html.escape(str(key))}' from {html.escape(str(category))} for this assistant? "
            "This cannot be undone from the memory viewer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            deleted = delete_reviewed_memory_fact(profile_id, category, key, fingerprint)
        except (MemoryReviewError, OSError, ValueError) as exc:
            QMessageBox.warning(self, "Memory was not deleted", html.escape(str(exc)))
            QTimer.singleShot(0, self._rebuild)
            return
        if not deleted:
            QMessageBox.information(self, "Memory changed", "That fact is no longer present. The review has been refreshed.")
        QTimer.singleShot(0, self._rebuild)

    def _forget_session(self, profile_id: str, index: int, fingerprint: str):
        from memory.memory_manager import delete_reviewed_session_summary, MemoryReviewError
        answer = QMessageBox.question(
            self, "Confirm session deletion",
            "Delete only this session summary for the selected assistant? "
            "Other session history will be preserved.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            deleted = delete_reviewed_session_summary(profile_id, index, fingerprint)
        except (MemoryReviewError, OSError, ValueError) as exc:
            QMessageBox.warning(self, "Session was not deleted", html.escape(str(exc)))
            QTimer.singleShot(0, self._rebuild)
            return
        if not deleted:
            QMessageBox.information(self, "Session changed", "That session summary is no longer present. The review has been refreshed.")
        QTimer.singleShot(0, self._rebuild)


class _ScrollSafeCombo(QComboBox):
    """A dropdown that does not change when you scroll past it.

    Qt's default is that a combo box under the pointer swallows the wheel and
    steps its own value with it. Inside a scrolling panel that is not a
    convenience, it is a trap: scrolling down the list of settings silently
    changes whichever ones the pointer crossed on the way, and nothing on screen
    says so. It was reported as "selections move around when I scroll", and it
    is the same bug every Qt settings panel has until somebody fixes it.

    The wheel is only accepted when the box has been clicked into. Otherwise the
    event is passed up, which is what makes the panel scroll instead.
    """

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        # StrongFocus so it can still be tabbed to and used from the keyboard;
        # the wheel is gated on having focus, not on being focusable.
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, e):
        if self.hasFocus():
            super().wheelEvent(e)
        else:
            e.ignore()




class ClipboardPanel(QWidget):
    """Floating panel shown when text is copied — offers quick Jarvis actions."""

    action_requested = pyqtSignal(str)
    _W, _H = 326, 112

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            ClipboardPanel {{
                background: rgba(0, 8, 14, 248);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)
        self.setAccessibleName("Clipboard quick actions")
        self.setAccessibleDescription("Review a short preview of copied text and send it to the active assistant for translation, summarization, explanation or grammar correction.")
        self.setFixedWidth(self._W)
        self._clip_text = ""

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 7)
        lay.setSpacing(4)

        hdr = QHBoxLayout(); hdr.setSpacing(4)
        icon_lbl = QLabel("◈  CLIPBOARD DETECTED")
        icon_lbl.setAccessibleName("Clipboard text detected")
        icon_lbl.setAccessibleDescription("A preview of copied text is available for one of the quick assistant actions.")
        icon_lbl.setFont(hud_font(7, QFont.Weight.Bold))
        icon_lbl.setStyleSheet(f"color: {C.ACC2}; background: transparent;")
        hdr.addWidget(icon_lbl); hdr.addStretch()
        x_btn = QPushButton("✕")
        x_btn.setAccessibleName("Dismiss clipboard quick actions")
        x_btn.setAccessibleDescription("Close this clipboard panel without sending the copied text to the assistant.")
        x_btn.setFixedSize(16, 16)
        x_btn.setFont(hud_font(8))
        x_btn.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; border: none;")
        x_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        x_btn.clicked.connect(self.hide)
        hdr.addWidget(x_btn)
        lay.addLayout(hdr)

        self._preview = QLabel()
        self._preview.setAccessibleName("Copied text preview")
        self._preview.setAccessibleDescription("Shows a shortened preview of the copied text. The quick action sends the selected text excerpt to the active assistant.")
        self._preview.setFont(hud_font(8))
        self._preview.setStyleSheet(f"""
            color: {C.TEXT}; background: {C.PANEL2};
            border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 6px;
        """)
        self._preview.setWordWrap(False)
        self._preview.setFixedHeight(28)
        lay.addWidget(self._preview)

        btn_row = QHBoxLayout(); btn_row.setSpacing(4)
        _bs = (f"QPushButton {{ background: {C.PANEL2}; color: {C.TEXT_MED}; "
               f"border: 1px solid {C.BORDER}; border-radius: 2px; }}"
               f"QPushButton:hover {{ color: {C.PRI}; border-color: {C.BORDER_B}; }}")
        for label, cmd_fmt in [
            ("TRANSLATE", "Translate this text to English: {text}"),
            ("SUMMARISE", "Summarise this: {text}"),
            ("EXPLAIN",   "Explain this: {text}"),
            ("FIX",       "Fix grammar and spelling: {text}"),
        ]:
            b = QPushButton(label)
            b.setAccessibleName(f"{label.title()} copied text")
            b.setAccessibleDescription(
                {"TRANSLATE": "Send the copied text to the active assistant and ask for an English translation.",
                 "SUMMARISE": "Send the copied text to the active assistant and ask for a concise summary.",
                 "EXPLAIN": "Send the copied text to the active assistant and ask for an explanation.",
                 "FIX": "Send the copied text to the active assistant and ask for grammar and spelling corrections."}[label]
            )
            b.setFixedHeight(22)
            b.setFont(hud_font(7, QFont.Weight.Bold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(_bs)
            b.clicked.connect(lambda _, c=cmd_fmt: self._trigger(c))
            btn_row.addWidget(b)
        lay.addLayout(btn_row)

        self._dismiss_timer = QTimer(self)
        self._dismiss_timer.setSingleShot(True)
        self._dismiss_timer.timeout.connect(self.hide)
        self.hide()

    def _trigger(self, cmd_fmt: str):
        if self._clip_text:
            self.action_requested.emit(cmd_fmt.format(text=self._clip_text[:800]))
        self.hide()

    def show_clipboard(self, text: str):
        self._clip_text = text
        preview = text[:58].replace('\n', ' ')
        if len(text) > 58:
            preview += "…"
        self._preview.setText(f'"{preview}"')
        self.show(); self.raise_()
        self._dismiss_timer.start(8000)


class PluginSettingsOverlay(QWidget):
    """Floating overlay — renders per-plugin settings forms.

    Fully generic: it iterates the settings schemas a plugin declared via its
    PLUGIN_SETTINGS constant (delivered by PluginRegistry.settings_schemas) and
    builds a form for each. It knows NOTHING about any specific plugin, so the
    core stays clean and plugins remain pure drop-in — install a plugin that
    declares fields (e.g. the 3D-printer suite) and its section appears here;
    install none and this panel simply says there's nothing to configure.
    """

    _test_done = pyqtSignal(str, bool, str)   # namespace, ok, message
    _OW = 460

    def __init__(self, sections: list[dict], parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            PluginSettingsOverlay {{
                background: rgba(0, 6, 10, 245);
                border: 1px solid {C.BORDER_B};
                border-radius: 0px;
            }}
        """)
        self._sections = sections or []
        self.setAccessibleName("Plugin settings")
        self.setAccessibleDescription("Configure optional plugin settings, save plugin values and run plugin-specific connection or validation actions.")
        self._widgets: dict[tuple, object] = {}    # (namespace, key) -> input widget
        self._types:   dict[tuple, str]    = {}     # (namespace, key) -> field type
        self._status_labels: dict[str, QLabel] = {} # namespace -> status QLabel
        self._test_done.connect(self._on_test_done)

        self._fs = (f"QLineEdit {{ background: #000d12; color: {C.TEXT}; "
                    f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 4px 8px; }}"
                    f"QLineEdit:focus {{ border: 1px solid {C.PRI}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 16, 22, 16)
        root.setSpacing(8)

        heading = self._lbl("⚙  PLUGIN SETTINGS", 12, True)
        heading.setAccessibleName("Plugin settings")
        root.addWidget(heading)
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
        root.addWidget(sep)

        if not self._sections:
            empty = self._lbl(
                "No configurable plugins are installed.\nDrop a plugin that needs "
                "settings (like the 3D-printer suite) into the plugins folder and "
                "it will show up here.", 9, color=C.TEXT_DIM)
            empty.setAccessibleName("No configurable plugins")
            empty.setAccessibleDescription("There are no installed plugins that declare settings for this panel.")
            root.addWidget(empty)
        else:
            scroll = QScrollArea()
            scroll.setAccessibleName("Plugin settings sections")
            scroll.setAccessibleDescription("Scroll through the configuration fields for each installed plugin.")
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setStyleSheet("QScrollArea { background: transparent; }")
            inner = QWidget()
            inner.setStyleSheet("background: transparent;")
            form = QVBoxLayout(inner)
            form.setContentsMargins(0, 0, 6, 0)
            form.setSpacing(6)
            for sec in self._sections:
                self._build_section(form, sec)
            form.addStretch(1)
            scroll.setWidget(inner)
            root.addWidget(scroll, 1)

        # ── bottom buttons ───────────────────────────────────────────────────
        btn_row = QHBoxLayout(); btn_row.setSpacing(8)
        if self._sections:
            save_btn = QPushButton("▸  SAVE")
            save_btn.setAccessibleName("Save all plugin settings")
            save_btn.setAccessibleDescription("Save the current values for every plugin section shown in this panel.")
            save_btn.setFixedHeight(34)
            save_btn.setFont(hud_font(9, QFont.Weight.Bold))
            save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            save_btn.setStyleSheet(f"""
                QPushButton {{ background: transparent; color: {C.PRI};
                    border: 1px solid {C.PRI_DIM}; border-radius: 3px; }}
                QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
            """)
            save_btn.clicked.connect(self._save_all)
            btn_row.addWidget(save_btn)

        close_btn = QPushButton("CLOSE")
        close_btn.setAccessibleName("Close plugin settings")
        close_btn.setAccessibleDescription("Close plugin settings without saving unsaved field changes.")
        close_btn.setFixedHeight(34)
        close_btn.setFont(hud_font(9))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 3px; }}
            QPushButton:hover {{ color: {C.TEXT}; border-color: {C.BORDER_B}; }}
        """)
        close_btn.clicked.connect(self.hide)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    # ── helpers ───────────────────────────────────────────────────────────────
    def _lbl(self, txt, fs=9, bold=False, color=C.PRI,
             align=Qt.AlignmentFlag.AlignLeft):
        w = QLabel(txt); w.setAlignment(align); w.setWordWrap(True)
        w.setFont(hud_font(fs,
                        QFont.Weight.Bold if bold else QFont.Weight.Normal))
        w.setStyleSheet(f"color: {color}; background: transparent;")
        return w

    def _build_section(self, form: QVBoxLayout, sec: dict):
        ns     = sec.get("namespace") or sec.get("plugin") or "plugin"
        title  = sec.get("title") or ns
        fields = sec.get("fields") or []
        values = sec.get("values") or {}

        form.addSpacing(4)
        section_heading = self._lbl(title, 10, True, C.PRI)
        section_heading.setAccessibleName(f"Plugin settings section: {title}")
        section_heading.setAccessibleDescription(f"Configuration fields for plugin {title}.")
        form.addWidget(section_heading)

        for field in fields:
            if not isinstance(field, dict) or not field.get("key"):
                continue
            key   = field["key"]
            ftype = (field.get("type") or "text").lower()
            label = field.get("label") or key
            default = field.get("default")
            stored  = values.get(key, default)

            field_label = self._lbl(label.upper(), 8, color=C.TEXT_DIM)
            field_label.setAccessibleName(f"{title} setting label: {label}")
            form.addWidget(field_label)

            if ftype == "choice":
                w = QComboBox()
                w.setAccessibleName(f"{title} — {label}")
                w.setAccessibleDescription(str(field.get("description") or f"Choose a value for {label} in {title}."))
                w.addItems([str(o) for o in field.get("options", [])])
                w.setFont(hud_font(9))
                w.setFixedHeight(30)
                w.setStyleSheet(
                    f"QComboBox {{ background: #000d12; color: {C.TEXT}; "
                    f"border: 1px solid {C.BORDER}; border-radius: 3px; padding: 2px 8px; }}"
                    f"QComboBox QAbstractItemView {{ background: #000d12; color: {C.TEXT}; "
                    f"selection-background-color: {C.PRI_GHO}; }}")
                if stored is not None:
                    w.setCurrentText(str(stored))
            elif ftype == "toggle":
                w = QPushButton()
                w.setCheckable(True)
                w.setAccessibleName(f"{title} — {label}")
                w.setChecked(bool(stored))
                w.setFixedHeight(28)
                w.setFont(hud_font(8, QFont.Weight.Bold))
                w.setCursor(Qt.CursorShape.PointingHandCursor)
                self._style_toggle(w, f"{title} — {label}")
                w.toggled.connect(lambda _=False, b=w, n=f"{title} — {label}": self._style_toggle(b, n))
            else:  # text / password
                w = QLineEdit("" if stored is None else str(stored))
                w.setAccessibleName(f"{title} — {label}")
                w.setAccessibleDescription(
                    str(field.get("description") or
                        (f"Enter the secret value for {label} in {title}. Input is masked." if ftype == "password" else f"Enter {label} for {title}."))
                )
                w.setFont(hud_font(10))
                w.setFixedHeight(30)
                w.setStyleSheet(self._fs)
                if field.get("placeholder"):
                    w.setPlaceholderText(str(field["placeholder"]))
                if ftype == "password":
                    w.setEchoMode(QLineEdit.EchoMode.Password)

            if not w.accessibleName():
                w.setAccessibleName(f"{title} — {label}")
            if ftype == "toggle":
                self._style_toggle(w, f"{title} — {label}")
            self._widgets[(ns, key)] = w
            self._types[(ns, key)]   = ftype
            form.addWidget(w)

        # optional test/connect action button + status line
        action = sec.get("action")
        if isinstance(action, dict) and callable(action.get("run")):
            form.addSpacing(2)
            ab = QPushButton(str(action.get("label") or "TEST"))
            ab.setAccessibleName(f"Run {action.get('label') or 'test'} for {title}")
            ab.setAccessibleDescription(str(action.get("description") or f"Save this plugin section and run its configured validation action for {title}."))
            ab.setFixedHeight(30)
            ab.setFont(hud_font(8, QFont.Weight.Bold))
            ab.setCursor(Qt.CursorShape.PointingHandCursor)
            ab.setStyleSheet(f"""
                QPushButton {{ background: #00091a; color: {C.PRI};
                    border: 1px solid {C.PRI_DIM}; border-radius: 3px; }}
                QPushButton:hover {{ background: {C.PRI_GHO}; border-color: {C.PRI}; }}
            """)
            ab.clicked.connect(lambda _=False, n=ns: self._run_action(n))
            form.addWidget(ab)

        status = self._lbl("", 8, color=C.TEXT_DIM)
        status.setAccessibleName(f"Plugin status: {title}")
        status.setAccessibleDescription(f"Reports save and test results for plugin {title}.")
        self._status_labels[ns] = status
        form.addWidget(status)

        line = QFrame(); line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet(f"color: {C.BORDER}; margin: 4px 0;")
        form.addWidget(line)

    def _style_toggle(self, btn: QPushButton, label: str = "Plugin setting"):
        on = btn.isChecked()
        state = "on" if on else "off"
        btn.setAccessibleName(label)
        btn.setAccessibleDescription(f"{label} is currently {state}. Activate to turn it {'off' if on else 'on'}.")
        btn.setText("ON" if on else "OFF")
        if on:
            btn.setStyleSheet(f"QPushButton {{ background: {C.PRI_GHO}; color: {C.PRI}; "
                              f"border: 1px solid {C.PRI}; border-radius: 3px; }}")
        else:
            btn.setStyleSheet(f"QPushButton {{ background: transparent; color: {C.TEXT_MED}; "
                              f"border: 1px solid {C.BORDER}; border-radius: 3px; }}")

    # ── data ──────────────────────────────────────────────────────────────────
    def _gather(self, ns: str) -> dict:
        out = {}
        for (n, key), w in self._widgets.items():
            if n != ns:
                continue
            t = self._types.get((n, key), "text")
            if t == "choice":
                out[key] = w.currentText()
            elif t == "toggle":
                out[key] = w.isChecked()
            else:
                out[key] = w.text().strip()
        return out

    def _save_ns(self, ns: str):
        from memory.config_manager import save_plugin_config
        save_plugin_config(ns, self._gather(ns))

    def _save_all(self):
        for sec in self._sections:
            ns = sec.get("namespace") or sec.get("plugin")
            if ns:
                self._save_ns(ns)
                lbl = self._status_labels.get(ns)
                if lbl:
                    lbl.setText("Saved ✓")
                    lbl.setAccessibleDescription(f"Settings for plugin {ns} were saved successfully.")
                    lbl.setStyleSheet(f"color: {C.PRI}; background: transparent;")

    def _run_action(self, ns: str):
        sec = next((s for s in self._sections
                    if (s.get("namespace") or s.get("plugin")) == ns), None)
        if not sec:
            return
        run_fn = (sec.get("action") or {}).get("run")
        if not callable(run_fn):
            return
        self._save_ns(ns)                 # persist what the user typed before testing
        values = self._gather(ns)
        lbl = self._status_labels.get(ns)
        if lbl:
            lbl.setText("Testing…")
            lbl.setAccessibleDescription(f"Validation action for plugin {ns} is running.")
            lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")

        def worker():
            try:
                res = run_fn(values)
                if isinstance(res, tuple) and len(res) == 2:
                    ok, msg = bool(res[0]), str(res[1])
                else:
                    ok, msg = bool(res), str(res)
            except Exception as e:
                ok, msg = False, str(e)
            self._test_done.emit(ns, ok, msg)

        threading.Thread(target=worker, daemon=True).start()

    def _on_test_done(self, ns: str, ok: bool, msg: str):
        lbl = self._status_labels.get(ns)
        if not lbl:
            return
        lbl.setText(msg)
        lbl.setAccessibleDescription(f"Plugin {ns} test result: {msg}")
        color = C.PRI if ok else "#ff6b6b"
        lbl.setStyleSheet(f"color: {color}; background: transparent;")


class RemoteKeyOverlay(QWidget):
    """Floating overlay — QR code for instant phone pairing + manual key fallback."""

    closed = pyqtSignal()

    _OW, _OH = 400, 465

    def __init__(self, url: str, key: str, auto_login_url: str = "",
                 manual_url: str = "", expiry_secs: int = 600, parent=None,
                 bind_error: str = ""):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAccessibleName("Remote phone pairing")
        self.setAccessibleDescription("Connect a phone to BATMAN using the short-lived QR code or the selectable manual URL and pairing key. The key expires automatically.")
        self.setStyleSheet(f"""
            RemoteKeyOverlay {{
                background: rgba(0, 4, 12, 0.95);
                border: 1px solid {C.BORDER_B};
                border-radius: 14px;
            }}
        """)
        self._expiry          = time.time() + expiry_secs
        self._on_new_key      = None
        self._auto_login_url  = auto_login_url
        self._manual_url      = manual_url or url

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 16)
        lay.setSpacing(5)

        def _lbl(txt, fs=9, bold=False, color=C.PRI,
                 align=Qt.AlignmentFlag.AlignCenter):
            w = QLabel(txt)
            w.setAlignment(align)
            w.setFont(hud_font(fs,
                            QFont.Weight.Bold if bold else QFont.Weight.Normal))
            w.setStyleSheet(f"color: {color}; background: transparent;")
            w.setWordWrap(True)
            return w

        heading = _lbl("◈  REMOTE ACCESS", 12, True)
        heading.setAccessibleName("Remote phone access")
        lay.addWidget(heading)
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {C.BORDER}; margin: 1px 0;")
        lay.addWidget(sep)

        # ── QR code ───────────────────────────────────────────────────────────
        self._qr_label = QLabel()
        self._qr_label.setAccessibleName("Phone pairing QR code")
        self._qr_label.setAccessibleDescription("Scan this QR code with the phone camera to open the temporary remote pairing page. Treat the code as private until it expires.")
        self._qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._qr_label.setFixedSize(176, 176)
        self._qr_label.setStyleSheet(
            "background: white; border-radius: 10px; padding: 4px;"
        )
        qr_row = QHBoxLayout()
        qr_row.addStretch()
        qr_row.addWidget(self._qr_label)
        qr_row.addStretch()
        lay.addLayout(qr_row)

        self._update_qr(auto_login_url)

        lay.addWidget(_lbl("Scan with phone camera to connect instantly", 8, color=C.TEXT_DIM))

        # THE ONE FAILURE THAT LOOKS LIKE THE SERVER BEING OFF.
        #
        # Windows writes a BLOCK rule for an executable when its "Allow access?"
        # prompt is dismissed, and a block overrides every allow rule there is —
        # including the port rule this app carefully creates. The phone then
        # reports "refused to connect" while the server is running perfectly.
        #
        # It is invisible from the HUD, which is where the person scanning the
        # QR code is looking, and it is per-EXECUTABLE: the shortcut runs
        # pythonw.exe while an editor runs python.exe, so it can block one launch
        # method and not the other on the same machine. That difference is
        # unguessable without being told, so it is said here.
        # Whatever is stopping this from working, say it HERE — beside the QR
        # code, where the person about to scan it is looking. A dashboard that
        # cannot be reached and does not explain why is the single most
        # frustrating failure this app has.
        if bind_error:
            bind_warning = _lbl("⚠  " + bind_error, 8, color="#f4b942")
            bind_warning.setAccessibleName("Remote pairing connection error")
            bind_warning.setAccessibleDescription(f"Remote pairing could not start: {bind_error}")
            lay.addWidget(bind_warning)

        try:
            from dashboard.server import blocking_firewall_rules
            _blocked = blocking_firewall_rules()
        except Exception:
            _blocked = []
        if _blocked:
            warn = _lbl(
                "⚠  Windows is blocking incoming connections to this copy of "
                "Python, so your phone cannot reach this page. Restart JARVIS "
                "and accept the Windows prompt, or remove the rules named "
                + ", ".join(sorted({n for n, _ in _blocked}))
                + " under Windows Defender Firewall → Inbound Rules.",
                8, color="#f4b942")
            warn.setAccessibleName("Windows firewall blocking remote pairing")
            warn.setAccessibleDescription(
                "Incoming phone connections are blocked by Windows Firewall. Review the named inbound rules or restart and approve the Windows access prompt."
            )
            lay.addWidget(warn)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"color: {C.BORDER}; margin: 1px 0;")
        lay.addWidget(sep2)

        lay.addWidget(_lbl("Or enter manually:", 7, color=C.TEXT_DIM,
                           align=Qt.AlignmentFlag.AlignLeft))

        self._url_lbl = QLabel(self._manual_url)
        self._url_lbl.setAccessibleName("Manual phone pairing URL")
        self._url_lbl.setAccessibleDescription("Selectable fallback address to open on the phone when the QR code cannot be scanned.")
        self._url_lbl.setFont(hud_font(8))
        self._url_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        self._url_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._url_lbl.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self._url_lbl)

        self._key_lbl = QLabel(key)
        self._key_lbl.setAccessibleName("Temporary phone pairing key")
        self._key_lbl.setAccessibleDescription("Enter this one-time key on the phone pairing page. Keep it private; it expires automatically and can be replaced with New Key.")
        self._key_lbl.setFont(hud_font(28, QFont.Weight.Bold))
        self._key_lbl.setStyleSheet(f"""
            color: {C.ACC};
            background: {C.PANEL2};
            border: 1px solid {C.BORDER_B};
            border-radius: 8px;
            padding: 6px 4px;
            letter-spacing: 10px;
        """)
        self._key_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._key_lbl)

        self._timer_lbl = QLabel()
        self._timer_lbl.setAccessibleName("Phone pairing key expiry and connection status")
        self._timer_lbl.setAccessibleDescription("Shows how long the temporary pairing key remains valid or whether the phone has connected.")
        self._timer_lbl.setFont(hud_font(8))
        self._timer_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._timer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._timer_lbl)

        btn_row = QHBoxLayout(); btn_row.setSpacing(8)
        new_btn = QPushButton("NEW KEY")
        new_btn.setAccessibleName("Generate a new phone pairing key")
        new_btn.setAccessibleDescription("Replace the current temporary key and QR code with a new short-lived pairing credential.")
        new_btn.setFixedHeight(32)
        new_btn.setFont(hud_font(8, QFont.Weight.Bold))
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL}; color: {C.PRI};
                border: 1px solid {C.PRI_DIM}; border-radius: 5px;
            }}
            QPushButton:hover {{ background: {C.PRI_GHO}; border: 1px solid {C.PRI}; }}
        """)
        new_btn.clicked.connect(self._refresh_key)
        btn_row.addWidget(new_btn)

        close_btn = QPushButton("DISMISS")
        close_btn.setAccessibleName("Dismiss remote phone pairing")
        close_btn.setAccessibleDescription("Close the pairing panel and stop its visible countdown.")
        close_btn.setFixedHeight(32)
        close_btn.setFont(hud_font(8, QFont.Weight.Bold))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {C.TEXT_MED};
                border: 1px solid {C.BORDER}; border-radius: 5px;
            }}
            QPushButton:hover {{ color: {C.TEXT}; border: 1px solid {C.BORDER_B}; }}
        """)
        close_btn.clicked.connect(self._do_close)
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        self._ctimer = QTimer(self)
        self._ctimer.timeout.connect(self._tick)
        self._ctimer.start(1000)
        self._tick()

    def set_new_key_callback(self, fn) -> None:
        self._on_new_key = fn

    def _update_qr(self, url: str) -> None:
        if not url:
            self._qr_label.setText("—")
            return
        try:
            import qrcode as _qrmod
            from io import BytesIO
            qr = _qrmod.QRCode(
                box_size=5, border=2,
                error_correction=_qrmod.constants.ERROR_CORRECT_M,
            )
            qr.add_data(url)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = BytesIO()
            img.save(buf, format="PNG")
            px = QPixmap()
            px.loadFromData(buf.getvalue())
            self._qr_label.setPixmap(
                px.scaled(170, 170,
                          Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
            )
        except ImportError:
            self._qr_label.setText("pip install\nqrcode[pil]")
            self._qr_label.setFont(hud_font(8))
            self._qr_label.setStyleSheet(
                "color: #888; background: white; border-radius: 10px; padding: 4px;"
            )
        except Exception:
            self._qr_label.setText(url[:28])
            self._qr_label.setFont(hud_font(7))
            self._qr_label.setStyleSheet(
                f"color: {C.PRI}; background: white; border-radius: 10px; padding: 4px;"
            )

    def _tick(self):
        remaining = max(0, int(self._expiry - time.time()))
        m, s = divmod(remaining, 60)
        self._timer_lbl.setText(f"Key expires in  {m:02d}:{s:02d}")
        self._timer_lbl.setAccessibleDescription(f"Temporary phone pairing key expires in {m} minutes and {s} seconds.")
        if remaining == 0:
            self._do_close()

    def mark_connected(self) -> None:
        """Call from any thread when a phone successfully connects."""
        self._ctimer.stop()
        self._key_lbl.setText("CONNECTED")
        self._key_lbl.setAccessibleDescription("Phone successfully connected. The one-time pairing key is no longer active.")
        self._key_lbl.setStyleSheet(f"""
            color: {C.GREEN};
            background: rgba(34,197,94,0.08);
            border: 2px solid rgba(34,197,94,0.4);
            border-radius: 8px;
            padding: 6px 4px;
            letter-spacing: 4px;
        """)
        self._qr_label.setText("✓")
        self._qr_label.setFont(hud_font(54, QFont.Weight.Bold))
        self._qr_label.setStyleSheet(
            "color: #00ff88; background: #001a0d; border-radius: 10px;"
        )
        self._timer_lbl.setText("Phone connected — JARVIS ready")
        self._timer_lbl.setAccessibleDescription("Phone connected successfully; the pairing countdown has stopped.")
        self._timer_lbl.setStyleSheet(f"color: {C.GREEN}; background: transparent;")

    def _refresh_key(self):
        if self._on_new_key:
            result = self._on_new_key()
            if result:
                url    = result[0]
                key    = result[1]
                auto   = result[2] if len(result) >= 3 else ""
                manual = result[3] if len(result) >= 4 else url
                self._manual_url     = manual or url
                self._url_lbl.setText(self._manual_url)
                self._key_lbl.setText(key)
                self._key_lbl.setAccessibleDescription("A new one-time phone pairing key was generated. Keep it private; it expires automatically.")
                self._auto_login_url = auto
                self._update_qr(auto or url)
                self._expiry = time.time() + 600
                self._key_lbl.setStyleSheet(f"""
                    color: {C.ACC};
                    background: {C.PANEL2};
                    border: 1px solid {C.BORDER_B};
                    border-radius: 8px;
                    padding: 6px 4px;
                    letter-spacing: 10px;
                """)
                self._timer_lbl.setStyleSheet(
                    f"color: {C.TEXT_MED}; background: transparent;"
                )
                self._ctimer.start(1000)
                self._tick()

    def _do_close(self):
        self._ctimer.stop()
        self.hide()
        self.closed.emit()


# ── Mark 58: every pop-up wears the HUD frame (gui/widgets.FrameDecor) ───────
from gui.widgets import FrameDecor as _FrameDecor  # noqa: E402


def _framed(cls):
    """Give every new instance of `cls` the HUD frame, after its own setup."""
    original = cls.__init__

    def __init__(self, *args, **kwargs):
        original(self, *args, **kwargs)
        try:
            _FrameDecor(self)
        except Exception as e:                         # cosmetic: never fatal
            print(f"[HUD] frame not added to {cls.__name__}: {e}")
    __init__.__wrapped__ = original
    cls.__init__ = __init__
    return cls


for _cls in (SetupOverlay, CustomizeOverlay, PluginManagerOverlay, ConfirmBanner,
             AudioDeviceOverlay, MemoryOverlay, PluginSettingsOverlay, RemoteKeyOverlay):
    _framed(_cls)
