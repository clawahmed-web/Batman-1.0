"""The mode's body screen: parts and their values, the clothes, and the slots.

The studio screen already holds the world, the cast, a turn and an export. What it did
not have is the thing a scene is actually made of, so this screen edits what
``core.adult_mode_studio`` stores: a value on a named part of the body, an outfit's
layers and which of them are on, and the slots the person fills with his own words.

The screen writes nothing itself. Every value it shows comes from the studio record, and
every change goes back through the record, so the rules (a number from 0 to 100, a part
from the fixed list, a slot that stays empty until he types) are the same ones the tests
hold. While the mode is locked the screen shows the lock and nothing else.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QPlainTextEdit, QPushButton,
    QSpinBox, QVBoxLayout,
)

from core import adult_mode
from core import adult_mode_characters as characters
from core import adult_mode_studio as studio
from core.i18n import t


class AdultModeBody(QDialog):
    """Body, outfits and slots for one character of the mode."""

    def __init__(self, profile_id: str = "explicit-jarvis", character_id: str = "",
                 backend=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("adult_mode.body_title"))
        self.setMinimumWidth(560)
        self._profile = profile_id
        self._backend = backend
        self._studio = None
        self._layout = QVBoxLayout(self)
        self._lock = None
        self._cast = None
        self._parts = None
        self._spins = {}
        self._outfits = None
        self._slot_pick = None
        self._slot_text = None
        self._status = None
        if not adult_mode.is_unlocked():
            self._lock = QLabel(t("adult_mode.body_locked"))
            self._lock.setWordWrap(True)
            self._layout.addWidget(self._lock)
            return
        self._build()
        self.open_character(character_id)

    # ── screen ───────────────────────────────────────────────────────────────
    def _build(self) -> None:
        self._layout.addWidget(QLabel(t("adult_mode.body_character")))
        self._cast = QComboBox()
        self._cast.currentIndexChanged.connect(self._cast_changed)
        self._layout.addWidget(self._cast)

        self._layout.addWidget(QLabel(t("adult_mode.body_part")))
        self._parts = QListWidget()
        for name in studio.PART_NAMES:
            self._parts.addItem(name)
        self._parts.currentRowChanged.connect(self._part_changed)
        self._layout.addWidget(self._parts)

        row = QHBoxLayout()
        for attribute in studio.ATTRIBUTES:
            spin = QSpinBox()
            spin.setRange(0, 100)
            spin.setPrefix(attribute + " ")
            self._spins[attribute] = spin
            row.addWidget(spin)
        self._layout.addLayout(row)

        apply_button = QPushButton(t("adult_mode.body_apply"))
        apply_button.clicked.connect(self.apply_values)
        self._layout.addWidget(apply_button)

        self._layout.addWidget(QLabel(t("adult_mode.body_outfits")))
        self._outfits = QListWidget()
        self._outfits.itemClicked.connect(self._layer_clicked)
        self._layout.addWidget(self._outfits)

        self._layout.addWidget(QLabel(t("adult_mode.body_slots")))
        self._slot_pick = QComboBox()
        self._slot_pick.currentIndexChanged.connect(self._slot_changed)
        self._layout.addWidget(self._slot_pick)
        self._slot_text = QPlainTextEdit()
        self._slot_text.setPlaceholderText(t("adult_mode.body_slot_hint"))
        self._layout.addWidget(self._slot_text)

        row = QHBoxLayout()
        save_slot = QPushButton(t("adult_mode.body_save_slot"))
        save_slot.clicked.connect(self.save_slot)
        row.addWidget(save_slot)
        save_all = QPushButton(t("adult_mode.body_save"))
        save_all.clicked.connect(self.save)
        row.addWidget(save_all)
        self._layout.addLayout(row)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._layout.addWidget(self._status)

    # ── what is on the screen ────────────────────────────────────────────────
    def _cast_changed(self, _index: int) -> None:
        chosen = self._cast.currentData()
        if chosen:
            self.open_character(chosen)

    def _part_changed(self, row: int) -> None:
        if self._studio is None or row < 0:
            return
        part = studio.PART_NAMES[row]
        for attribute, spin in self._spins.items():
            value = self._studio.body.get(part, attribute, 0)
            spin.setValue(value if isinstance(value, int) else 0)

    def _layer_clicked(self, item) -> None:
        """Clicking a layer takes it off, or puts it back on."""
        if self._studio is None:
            return
        layer_id, outfit_id, state = item.data(0)
        outfit = self._studio.outfit(outfit_id)
        try:
            if state == studio.WORN:
                outfit.undress(layer_id)
            else:
                outfit.dress(layer_id)
        except studio.StudioError as exc:
            self._say(str(exc))
            return
        self._show_outfits()

    def _slot_changed(self, _index: int) -> None:
        if self._studio is None:
            return
        name = self._slot_pick.currentData()
        if name:
            self._slot_text.setPlainText(self._studio.slot(name))

    # ── actions ──────────────────────────────────────────────────────────────
    def open_character(self, character_id: str) -> None:
        """Load one character's studio, or start an empty one for them."""
        self._fill_cast()
        if not character_id:
            character_id = self._cast.currentData() or ""
        if not character_id:
            self._say(t("adult_mode.body_need_character"))
            return
        try:
            self._studio = studio.load(self._profile, character_id)
        except studio.StudioError:
            self._studio = studio.Studio(profile_id=self._profile, character_id=character_id)
        self._show_outfits()
        self._show_slots()

    def _fill_cast(self) -> None:
        if self._cast.count():
            return
        saved = set(studio.characters_with_studio(self._profile))
        for character in characters.characters():
            if character.profile_id != self._profile:
                continue
            label = character.name + (" *" if character.id in saved else "")
            self._cast.addItem(label, character.id)

    def _show_outfits(self) -> None:
        self._outfits.clear()
        if self._studio is None:
            return
        for outfit in self._studio.outfits:
            for layer in outfit.layers:
                mark = "on " if layer.state == studio.WORN else "off"
                item_text = f"{outfit.name} / {layer.name} [{mark}]"
                self._outfits.addItem(item_text)
                self._outfits.item(self._outfits.count() - 1).setData(
                    0, (layer.id, outfit.id, layer.state))

    def _show_slots(self) -> None:
        current = self._slot_pick.currentData()
        self._slot_pick.clear()
        for name in self._studio.slot_names():
            self._slot_pick.addItem(name, name)
        if current:
            index = self._slot_pick.findData(current)
            if index >= 0:
                self._slot_pick.setCurrentIndex(index)
        self._slot_changed(0)

    def apply_values(self) -> bool:
        """Write the four numbers onto the part that is selected."""
        if self._studio is None:
            self._say(t("adult_mode.body_need_character"))
            return False
        row = self._parts.currentRow()
        if row < 0:
            self._say(t("adult_mode.body_need_part"))
            return False
        part = studio.PART_NAMES[row]
        try:
            for attribute, spin in self._spins.items():
                self._studio.body.set(part, attribute, spin.value())
        except studio.StudioError as exc:
            self._say(str(exc))
            return False
        self._say(t("adult_mode.body_applied").format(part=part))
        return True

    def save_slot(self) -> bool:
        """Keep what is typed in the slot that is selected."""
        if self._studio is None:
            return False
        name = self._slot_pick.currentData()
        if not name:
            return False
        try:
            self._studio.set_slot(name, self._slot_text.toPlainText())
        except studio.StudioError as exc:
            self._say(str(exc))
            return False
        self._say(t("adult_mode.body_slot_saved").format(slot=name))
        return True

    def save(self) -> bool:
        if self._studio is None:
            return False
        try:
            studio.save(self._studio)
        except studio.StudioError as exc:
            self._say(str(exc))
            return False
        self._say(t("adult_mode.body_saved"))
        return True

    def send_turn(self, session_id: str = "studio", cloud_consent: bool = False):
        """Send one turn through the backend wired for the mode, and say what came back."""
        if self._studio is None or self._backend is None:
            self._say(t("adult_mode.body_need_backend"))
            return None
        try:
            result = studio.send(self._studio, self._backend, session_id=session_id,
                                 cloud_consent=cloud_consent)
        except Exception as exc:  # the screen reports it, the app does not crash
            self._say(str(exc))
            return None
        self._say(result.text if result.ok else result.error)
        return result

    def _say(self, text: str) -> None:
        if self._status is not None:
            self._status.setText(text)

    def studio_record(self):
        return self._studio
