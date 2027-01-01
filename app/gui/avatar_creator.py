"""Desktop dialog for installing, launching and importing per-assistant VRM avatars."""
from __future__ import annotations

from pathlib import Path
import json
from dataclasses import replace
import threading

from PyQt6.QtCore import QThread, QTimer, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

# QtWebEngine refuses to import unless shared GL contexts were requested before
# the QApplication was created.  This module is opened lazily (after the app
# exists), so ask for the attribute here for the case where no app exists yet;
# ui.py also sets it at import time for the normal startup path.
try:
    from PyQt6.QtWidgets import QApplication as _QApp

    if _QApp.instance() is None:
        _QApp.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
except Exception:  # pragma: no cover - Qt always present in the GUI build
    pass

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError:  # optional fallback for source environments without WebEngine
    QWebEngineView = None

from core.avatar_creator_installer import AvatarCreatorInstaller
from core.avatar_creator_server import AvatarCreatorServer
from core.assistant_profiles import initialize_profiles
from core.avatar_model_export import ExportError, export_model
from core.avatar_model_store import AvatarModelStore
from core.avatar_model_restore import (
    archive_avatar_model, import_vrm_model,
    list_avatar_model_backups, restore_avatar_model_backup,
)
from core.avatar_profiles import AvatarProfileStore
from core.paths import config_dir
from gui.style import px_font
from gui.theme import C


BODY_SHAPE_OPTIONS = (("SLIM", "slim"), ("AVERAGE", "average"), ("ATHLETIC", "athletic"), ("BROAD", "broad"))
FACE_SHAPE_OPTIONS = (("OVAL", "oval"), ("SQUARE", "square"), ("ROUND", "round"), ("HEART", "heart"))
HAIR_STYLE_OPTIONS = (("SHORT", "short"), ("MEDIUM", "medium"), ("LONG", "long"), ("CURLY", "curly"), ("SHAVED", "shaved"), ("NONE", "none"))
OUTFIT_OPTIONS = (("CASUAL", "casual"), ("BUSINESS", "business"), ("TACTICAL", "tactical"), ("FORMAL", "formal"),
                  ("WORK", "work"), ("LIGHT", "light"), ("NONE", "none"), ("CUSTOM", "custom"))
# One slider per feature of the live body. Each is a morph target in the bundled GLB.
DETAIL_SLIDERS = (
    ("face", "eye", "EYE SIZE"), ("face", "nose", "NOSE SIZE"), ("face", "mouth", "MOUTH SIZE"),
    ("face", "lips", "LIP VOLUME"), ("face", "chin", "CHIN WIDTH"), ("face", "forehead", "FOREHEAD"),
    ("face", "cheeks", "CHEEKS"), ("face", "ears", "EARS"), ("face", "head", "HEAD WIDTH"),
    ("body", "chest", "CHEST"), ("body", "waist", "WAIST"), ("body", "hip", "HIPS"),
    ("body", "buttocks", "BUTTOCKS"), ("body", "shoulder", "SHOULDER WIDTH"), ("body", "arm", "ARMS"),
    ("body", "thigh", "THIGHS"), ("body", "calf", "CALVES"), ("body", "neck", "NECK"),
)

EXPRESSION_OPTIONS = (
    ("NEUTRAL", "neutral"),
    ("HAPPY", "happy"),
    ("THINKING", "thinking"),
    ("CONCERNED", "concerned"),
    ("FOCUSED", "focused"),
)

AVATAR_MOTION_STATES = frozenset({
    "IDLE", "LISTENING", "SPEAKING", "THINKING",
    "HAPPY", "CONCERNED", "FOCUSED", "STANDBY",
})
AVATAR_MOTION_STATE_ALIASES = {"PROCESSING": "THINKING", "MUTED": "STANDBY"}


def normalize_avatar_motion_state(state: str) -> str:
    """Normalize desktop HUD states to the browser motion controller contract."""
    value = str(state or "").upper()
    value = AVATAR_MOTION_STATE_ALIASES.get(value, value)
    return value if value in AVATAR_MOTION_STATES else "IDLE"


def assistant_profile_options():
    """Return registered assistants so custom profiles can own separate VRM models."""
    return tuple(
        (profile.display_name, profile.id)
        for profile in initialize_profiles().values()
    )


class _InstallWorker(QThread):
    progress = pyqtSignal(int, int)
    installed = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, installer, parent=None):
        super().__init__(parent)
        self.installer = installer

    def run(self):
        try:
            path = self.installer.install(
                progress=lambda done, total: self.progress.emit(done, int(total or 0))
            )
            self.installed.emit(str(path))
        except Exception as exc:
            self.failed.emit(str(exc))


class AvatarPreviewDialog(QDialog):
    """Full-body VRM preview hosted inside BATMAN using the pinned local WebEngine."""

    def __init__(self, url: str, parent=None, expression: str = "neutral"):
        if QWebEngineView is None:
            raise RuntimeError("Install PyQt6-WebEngine to use the in-app avatar preview.")
        super().__init__(parent)
        self.setWindowTitle("BATMAN 1.0 — FULL-BODY AVATAR")
        self.resize(980, 760)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        toolbar = QHBoxLayout()
        toolbar.addStretch()
        self.reload_button = QPushButton("RELOAD MODEL")
        self.reload_button.clicked.connect(self.reload_model)
        toolbar.addWidget(self.reload_button)
        self.reset_button = QPushButton("RESET VIEW")
        self.reset_button.clicked.connect(self.reset_view)
        toolbar.addWidget(self.reset_button)
        layout.addLayout(toolbar)
        self.browser = QWebEngineView(self)
        self._expression = expression if expression in {value for _, value in EXPRESSION_OPTIONS} else "neutral"
        self._state = {"thinking": "THINKING", "happy": "HAPPY", "concerned": "CONCERNED", "focused": "FOCUSED"}.get(self._expression, "IDLE")
        self.browser.loadFinished.connect(self._apply_expression)
        self.browser.setUrl(QUrl(url))
        layout.addWidget(self.browser)

    def set_expression(self, expression: str) -> None:
        self._expression = expression if expression in {value for _, value in EXPRESSION_OPTIONS} else "neutral"
        self._state = {"thinking": "THINKING", "happy": "HAPPY", "concerned": "CONCERNED", "focused": "FOCUSED"}.get(self._expression, "IDLE")
        self._apply_expression()

    def set_state(self, state: str) -> None:
        value = str(state or "").upper()
        self._state = "THINKING" if value == "PROCESSING" else (value if value in {"IDLE", "LISTENING", "SPEAKING", "THINKING", "HAPPY", "CONCERNED", "FOCUSED", "STANDBY"} else "IDLE")
        self._apply_expression()

    def _apply_expression(self, *_args) -> None:
        self.browser.page().runJavaScript(
            "if (window.setBatmanExpression) window.setBatmanExpression("
            + json.dumps(self._expression) + "); "
            + "if (window.setBatmanState) window.setBatmanState("
            + json.dumps(self._state) + ");"
        )

    def reset_view(self) -> None:
        self.browser.page().runJavaScript(
            "if (window.resetBatmanAvatarView) window.resetBatmanAvatarView();"
        )

    def reload_model(self) -> None:
        self.browser.reload()

    def set_preview_url(self, url: str) -> None:
        self.browser.setUrl(QUrl(url))


class AvatarHudWidget(QWidget):
    """Full-body assistant avatar embedded in the main BATMAN HUD stack."""

    return_requested = pyqtSignal()

    def __init__(self, url: str, profile_id: str, parent=None, expression: str = "neutral"):
        if QWebEngineView is None:
            raise RuntimeError("Install PyQt6-WebEngine to show a full-body HUD avatar.")
        super().__init__(parent)
        self.setObjectName("BatmanFullBodyAvatar")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        header = QHBoxLayout()
        title = QLabel(f"{profile_id.upper()} · FULL-BODY AVATAR")
        title.setFont(px_font(9, spacing=1.2))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        header.addWidget(title)
        header.addStretch()
        self.reload_button = QPushButton("RELOAD MODEL")
        self.reload_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reload_button.clicked.connect(self.reload_model)
        header.addWidget(self.reload_button)
        self.reset_button = QPushButton("RESET VIEW")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_button.clicked.connect(self.reset_view)
        header.addWidget(self.reset_button)
        self.return_button = QPushButton("RETURN TO HOLOGRAM")
        self.return_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.return_button.clicked.connect(self.return_requested.emit)
        header.addWidget(self.return_button)
        layout.addLayout(header)
        self.browser = QWebEngineView(self)
        self._viseme_generation = 0
        self._viseme_lock = threading.Lock()
        self._speaking = False
        self._state = "IDLE"
        self._resume_state = "IDLE"
        self._expression = expression if expression in {value for _, value in EXPRESSION_OPTIONS} else "neutral"
        self.browser.loadFinished.connect(self._apply_avatar_state)
        self.browser.setUrl(QUrl(url))
        layout.addWidget(self.browser, 1)

    def reset_view(self) -> None:
        self.browser.page().runJavaScript(
            "if (window.resetBatmanAvatarView) window.resetBatmanAvatarView();"
        )

    def reload_model(self) -> None:
        self.browser.reload()

    def set_expression(self, expression: str) -> None:
        self._expression = expression if expression in {value for _, value in EXPRESSION_OPTIONS} else "neutral"
        state = {"thinking": "THINKING", "happy": "HAPPY", "concerned": "CONCERNED", "focused": "FOCUSED"}.get(self._expression, "IDLE")
        self.set_state(state)

    def set_speaking(self, speaking: bool) -> None:
        if bool(speaking):
            self.set_state("SPEAKING")
        elif self._state == "SPEAKING":
            self.set_state(self._resume_state or "IDLE")
        else:
            self._speaking = False
            self._apply_avatar_state()

    def set_state(self, state: str) -> None:
        value = normalize_avatar_motion_state(state)
        if value == "SPEAKING":
            if self._state != "SPEAKING":
                self._resume_state = self._state
            self._speaking = True
        else:
            self._speaking = False
            self._resume_state = value
        self._state = value
        self._apply_avatar_state()

    def push_visemes(self, frames, hop: float, at: float, generation=None) -> None:
        """Forward speaker-timed frames only while their speech generation is current."""
        if not frames:
            return
        try:
            generation = self._viseme_generation if generation is None else int(generation)
            with self._viseme_lock:
                if generation < self._viseme_generation or generation < 0:
                    return
                self._viseme_generation = generation
                payload = json.dumps(
                    [[float(value) for value in frame] for frame in frames],
                    allow_nan=False, separators=(",", ":"),
                )
                interval = max(0.001, min(0.1, float(hop)))
                start = float(at)
                if not __import__("math").isfinite(start):
                    return
                self.browser.page().runJavaScript(
                    "if (window.setBatmanVisemeGeneration) window.setBatmanVisemeGeneration("
                    + str(generation) + "); "
                    + "if (window.setBatmanVisemeSchedule) window.setBatmanVisemeSchedule("
                    + payload + "," + json.dumps(interval) + "," + json.dumps(start)
                    + "," + str(generation) + ");"
                )
        except (TypeError, ValueError, OverflowError):
            return

    def clear_visemes(self, generation=None) -> None:
        """Invalidate pending JavaScript deliveries from an earlier speech turn."""
        with self._viseme_lock:
            if generation is None:
                script = "if (window.clearBatmanVisemeSchedule) window.clearBatmanVisemeSchedule();"
            else:
                try:
                    generation = int(generation)
                except (TypeError, ValueError, OverflowError):
                    return
                if generation < self._viseme_generation:
                    return
                self._viseme_generation = generation
                script = (
                    "if (window.clearBatmanVisemeSchedule) window.clearBatmanVisemeSchedule("
                    + str(generation) + ");"
                )
            self.browser.page().runJavaScript(script)

    def _apply_avatar_state(self, *_args) -> None:
        speaking = "true" if self._speaking else "false"
        self.browser.page().runJavaScript(
            "if (window.setBatmanVisemeGeneration) window.setBatmanVisemeGeneration("
            + str(self._viseme_generation) + "); "
            + "if (window.setBatmanExpression) window.setBatmanExpression("
            + json.dumps(self._expression) + "); "
            + "if (window.setBatmanState) window.setBatmanState("
            + json.dumps(self._state) + "); "
            + f"if (window.setBatmanSpeaking) window.setBatmanSpeaking({speaking});"
            + f"if (!{speaking} && window.clearBatmanVisemeSchedule) window.clearBatmanVisemeSchedule();"
        )


class AvatarCreatorDialog(QDialog):
    """Optional creator download plus per-assistant VRM import management."""

    use_as_hud = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN 1.0 — AVATAR STUDIO")
        self.setMinimumSize(1120, 720)
        self.setStyleSheet(
            f"QDialog {{ background: {C.BG}; color: {C.TEXT}; }}"
            f"QLabel {{ color: {C.TEXT_MED}; background: transparent; }}"
        )
        self.installer = AvatarCreatorInstaller()
        self.models = AvatarModelStore()
        self.appearances = AvatarProfileStore(config_dir())
        self.server = AvatarCreatorServer(self.installer, self.models)
        self._worker = None
        self._preview_dialog = None

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.view = QWebEngineView() if QWebEngineView is not None else None
        if self.view is not None:
            self.view.setMinimumSize(600, 640)
            outer.addWidget(self.view, 1)
        panel = QWidget()
        panel.setMinimumWidth(360)
        scroller = QScrollArea()
        scroller.setWidget(panel)
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.Shape.NoFrame)
        scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroller.setFixedWidth(442)
        scroller.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        outer.addWidget(scroller, 0)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel("AVATAR STUDIO")
        title.setFont(px_font(14, spacing=2.2))
        title.setStyleSheet(f"color: {C.PRI};")
        layout.addWidget(title)

        intro = QLabel(
            "Build a VRM in the local creator, export it, then import it into one "
            "assistant profile. No avatar upload or cloud rendering is used."
        )
        intro.setWordWrap(True)
        intro.setFont(px_font(10))
        layout.addWidget(intro)

        profile_row = QHBoxLayout()
        profile_label = QLabel("ASSISTANT")
        profile_label.setFont(px_font(9, spacing=1.5))
        self.profile = QComboBox()
        self.profile.setFont(px_font(10))
        for label, profile_id in assistant_profile_options():
            self.profile.addItem(label, profile_id)
        self.profile.currentIndexChanged.connect(self._refresh_profile)
        profile_row.addWidget(profile_label)
        profile_row.addWidget(self.profile, 1)
        layout.addLayout(profile_row)

        expression_row = QHBoxLayout()
        expression_label = QLabel("DEFAULT EXPRESSION")
        expression_label.setFont(px_font(9, spacing=1.5))
        self.expression = QComboBox()
        self.expression.setFont(px_font(10))
        for label, value in EXPRESSION_OPTIONS:
            self.expression.addItem(label, value)
        self.expression.currentIndexChanged.connect(self._save_expression)
        expression_row.addWidget(expression_label)
        expression_row.addWidget(self.expression, 1)
        layout.addLayout(expression_row)

        view_row = QHBoxLayout()
        view_label = QLabel("VIEW")
        view_label.setFont(px_font(9, spacing=1.5))
        self.view_mode = QComboBox()
        self.view_mode.setObjectName("avatarViewMode")
        self.view_mode.setFont(px_font(10))
        self.view_mode.addItem("REALISTIC", "real")
        self.view_mode.addItem("HOLOGRAM", "hologram")
        view_row.addWidget(view_label)
        view_row.addWidget(self.view_mode, 1)
        layout.addLayout(view_row)

        camera_row = QHBoxLayout()
        camera_label = QLabel("CAMERA")
        camera_label.setFont(px_font(9, spacing=1.5))
        self.view_face_button = QPushButton("FACE")
        self.view_face_button.setObjectName("avatarViewFace")
        self.view_upper_button = QPushButton("UPPER BODY")
        self.view_upper_button.setObjectName("avatarViewUpper")
        self.view_full_button = QPushButton("FULL BODY")
        self.view_full_button.setObjectName("avatarViewFull")
        for button in (self.view_face_button, self.view_upper_button, self.view_full_button):
            button.setFont(px_font(9, spacing=1))
            button.clicked.connect(lambda _=False, target=button: self._focus_camera(target))
        camera_row.addWidget(camera_label)
        camera_row.addWidget(self.view_face_button, 1)
        camera_row.addWidget(self.view_upper_button, 1)
        camera_row.addWidget(self.view_full_button, 1)
        layout.addLayout(camera_row)

        appearance_group = QGroupBox("APPEARANCE EDITOR · PROFILE-SCOPED")
        appearance_form = QFormLayout(appearance_group)
        self.body_shape = QComboBox()
        self.body_shape.setObjectName("avatarBodyShape")
        for label, value in BODY_SHAPE_OPTIONS:
            self.body_shape.addItem(label, value)
        self.face_shape = QComboBox()
        self.face_shape.setObjectName("avatarFaceShape")
        for label, value in FACE_SHAPE_OPTIONS:
            self.face_shape.addItem(label, value)
        self.hair_style = QComboBox()
        self.hair_style.setObjectName("avatarHairStyle")
        for label, value in HAIR_STYLE_OPTIONS:
            self.hair_style.addItem(label, value)
        self.outfit = QComboBox()
        self.outfit.setObjectName("avatarOutfit")
        for label, value in OUTFIT_OPTIONS:
            self.outfit.addItem(label, value)
        appearance_form.addRow("BODY SHAPE", self.body_shape)
        appearance_form.addRow("FACE SHAPE", self.face_shape)
        appearance_form.addRow("HAIR STYLE", self.hair_style)
        appearance_form.addRow("OUTFIT STYLE", self.outfit)

        self.height_scale = QDoubleSpinBox()
        self.height_scale.setObjectName("avatarHeightScale")
        self.height_scale.setRange(0.85, 1.15)
        self.height_scale.setSingleStep(0.05)
        self.height_scale.setDecimals(2)
        self.shoulder_scale = QDoubleSpinBox()
        self.shoulder_scale.setObjectName("avatarShoulderScale")
        self.shoulder_scale.setRange(0.8, 1.2)
        self.shoulder_scale.setSingleStep(0.05)
        self.shoulder_scale.setDecimals(2)
        self.waist_scale = QDoubleSpinBox()
        self.waist_scale.setObjectName("avatarWaistScale")
        self.waist_scale.setRange(0.8, 1.2)
        self.waist_scale.setSingleStep(0.05)
        self.waist_scale.setDecimals(2)
        self.musculature = QDoubleSpinBox()
        self.musculature.setObjectName("avatarMusculature")
        self.musculature.setRange(0.0, 1.0)
        self.musculature.setSingleStep(0.1)
        self.musculature.setDecimals(2)
        appearance_form.addRow("HEIGHT", self.height_scale)
        appearance_form.addRow("SHOULDERS", self.shoulder_scale)
        appearance_form.addRow("WAIST", self.waist_scale)
        appearance_form.addRow("MUSCULATURE", self.musculature)

        self.hair_color = QLineEdit()
        self.hair_color.setObjectName("avatarHairColor")
        self.eye_color = QLineEdit()
        self.eye_color.setObjectName("avatarEyeColor")
        self.skin_color = QLineEdit()
        self.skin_color.setObjectName("avatarSkinColor")
        self.outfit_color = QLineEdit()
        self.outfit_color.setObjectName("avatarOutfitColor")
        for field in (self.hair_color, self.eye_color, self.skin_color, self.outfit_color):
            field.setMaxLength(7)
            field.setPlaceholderText("#RRGGBB")
        appearance_form.addRow("HAIR COLOR", self.hair_color)
        appearance_form.addRow("EYE COLOR", self.eye_color)
        appearance_form.addRow("SKIN COLOR", self.skin_color)
        appearance_form.addRow("OUTFIT COLOR", self.outfit_color)
        self.save_appearance_button = QPushButton("SAVE APPEARANCE")
        self.save_appearance_button.setObjectName("saveAvatarAppearance")
        self.save_appearance_button.clicked.connect(self._save_appearance)
        self.reset_appearance_button = QPushButton("RESET")
        self.reset_appearance_button.setObjectName("resetAvatarAppearance")
        self.reset_appearance_button.setToolTip("Throw away this assistant's saved look and start from the defaults")
        self.reset_appearance_button.clicked.connect(self._reset_appearance)
        self.profile_state = QLabel("")
        self.profile_state.setObjectName("avatarProfileState")
        self.profile_state.setFont(px_font(9, spacing=1))
        self.profile_state.setStyleSheet(f"color: {C.TEXT_DIM};")
        save_row = QHBoxLayout()
        save_row.addWidget(self.save_appearance_button, 2)
        save_row.addWidget(self.reset_appearance_button, 1)
        save_row.addWidget(self.profile_state, 1)
        appearance_form.addRow(save_row)

        self.copy_target = QComboBox()
        self.copy_target.setObjectName("avatarCopyTarget")
        self.copy_target.setFont(px_font(10))
        self.copy_appearance_button = QPushButton("COPY LOOK")
        self.copy_appearance_button.setObjectName("copyAvatarAppearance")
        self.copy_appearance_button.setToolTip("Give another assistant exactly this look")
        self.copy_appearance_button.clicked.connect(self._copy_appearance)
        copy_row = QHBoxLayout()
        copy_row.addWidget(QLabel("COPY TO"))
        copy_row.addWidget(self.copy_target, 2)
        copy_row.addWidget(self.copy_appearance_button, 1)
        appearance_form.addRow(copy_row)
        layout.addWidget(appearance_group)

        detail_group = QGroupBox("FACE & BODY DETAIL · LIVE MORPH TARGETS")
        detail_form = QFormLayout(detail_group)
        self.detail_sliders = {}
        for group_name, key, label in DETAIL_SLIDERS:
            spin = QDoubleSpinBox()
            spin.setObjectName(f"avatarDetail{group_name.title()}{key.title()}")
            spin.setRange(0.0, 1.0)
            spin.setSingleStep(0.05)
            spin.setDecimals(2)
            spin.setValue(0.0)
            self.detail_sliders[(group_name, key)] = spin
            detail_form.addRow(label, spin)
        layout.addWidget(detail_group)

        self.appearance_note = QLabel(
            "Body proportions and named material colors are applied when the imported VRM exposes compatible bones/material names. "
            "The avatar keeps its own live animation and motion; this editor does not force a static pose. Face, hair and outfit style selections remain profile preferences until compatible mesh assets are available."
        )
        self.appearance_note.setWordWrap(True)
        self.appearance_note.setFont(px_font(8))
        self.appearance_note.setStyleSheet(f"color: {C.TEXT_DIM};")
        layout.addWidget(self.appearance_note)

        self.model_status = QLabel()
        self.model_status.setFont(px_font(10))
        self.model_status.setWordWrap(True)
        layout.addWidget(self.model_status)

        actions = QHBoxLayout()
        self.install_button = QPushButton("INSTALL CREATOR · 136 MB")
        self.open_button = QPushButton("OPEN CREATOR")
        self.import_button = QPushButton("IMPORT VRM")
        self.export_button = QPushButton("EXPORT VRM")
        self.delete_button = QPushButton("REMOVE VRM")
        self.restore_button = QPushButton("RESTORE BACKUP")
        self.preview_button = QPushButton("PREVIEW VRM")
        self.use_button = QPushButton("USE AS MAIN AVATAR")
        for button in (self.install_button, self.open_button, self.import_button, self.export_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFont(px_font(9, spacing=1.0))
            button.setMinimumHeight(32)
            button.setStyleSheet(
                f"QPushButton {{ color: {C.TEXT_MED}; background: transparent;"
                f" border: 1px solid {C.BORDER_A}; padding: 0 8px; }}"
                f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}"
                f"QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER_A}; }}"
            )
            actions.addWidget(button)
        layout.addLayout(actions)

        model_actions = QHBoxLayout()
        for button in (self.preview_button, self.restore_button, self.delete_button, self.use_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFont(px_font(9, spacing=1.0))
            button.setMinimumHeight(32)
            button.setStyleSheet(
                f"QPushButton {{ color: {C.TEXT_MED}; background: transparent;"
                f" border: 1px solid {C.BORDER_A}; padding: 0 8px; }}"
                f"QPushButton:hover {{ color: {C.WHITE}; border-color: {C.PRI}; }}"
                f"QPushButton:disabled {{ color: {C.TEXT_DIM}; border-color: {C.BORDER_A}; }}"
            )
            model_actions.addWidget(button)
        layout.addLayout(model_actions)

        self._dirty = False
        self._suppress_dirty = False
        self._watch_appearance()
        self._fill_copy_targets()

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        layout.addWidget(self.progress)

        self.status = QLabel()
        self.status.setFont(px_font(9))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        note = QLabel(
            "The imported VRM is stored separately for the selected assistant. "
            "PREVIEW VRM opens the full-body model in a BATMAN window. "
            "The selected assistant keeps its own saved VRM model."
        )
        note.setWordWrap(True)
        note.setFont(px_font(9))
        note.setStyleSheet(f"color: {C.TEXT_DIM};")
        layout.addWidget(note)
        self._wire_live()
        QTimer.singleShot(0, self._start_live)

        self.install_button.clicked.connect(self._install_pack)
        self.open_button.clicked.connect(self._open_creator)
        self.import_button.clicked.connect(self._import_vrm)
        self.export_button.clicked.connect(self._export_vrm)
        self.delete_button.clicked.connect(self._delete_vrm)
        self.restore_button.clicked.connect(self._restore_vrm_backup)
        self.preview_button.clicked.connect(self._preview_model)
        self.use_button.clicked.connect(self._use_as_hud)
        self._apply_accessibility_metadata()
        self._refresh()

    def _focus_camera(self, button) -> None:
        target = {
            "avatarViewFace": "face",
            "avatarViewUpper": "upper",
            "avatarViewFull": "full",
        }.get(button.objectName(), "full")
        if getattr(self, "view", None) is not None:
            self.view.page().runJavaScript(f"window.studio && window.studio.view('{target}')")

    def _apply_accessibility_metadata(self):
        """Expose clear spoken labels for Avatar Studio's interactive controls."""
        controls = (
            (self.profile, "Assistant profile",
             "Choose which assistant owns the avatar model and appearance settings."),
            (self.expression, "Default avatar expression",
             "Choose the expression used when this assistant's avatar is idle."),
            (self.body_shape, "Avatar body shape",
             "Choose the preferred body-shape preset for compatible VRM models."),
            (self.face_shape, "Avatar face shape",
             "Choose the preferred face-shape preset for compatible VRM models."),
            (self.hair_style, "Avatar hair style",
             "Choose the preferred hair style for compatible avatar assets."),
            (self.outfit, "Avatar outfit style",
             "Choose the preferred outfit style for compatible avatar assets."),
            (self.height_scale, "Avatar height scale",
             "Adjust the height proportion applied to compatible avatar rigs."),
            (self.shoulder_scale, "Avatar shoulder scale",
             "Adjust shoulder width on compatible avatar rigs."),
            (self.waist_scale, "Avatar waist scale",
             "Adjust waist width on compatible avatar rigs."),
            (self.musculature, "Avatar musculature",
             "Adjust the musculature proportion on compatible avatar rigs."),
            (self.hair_color, "Avatar hair color",
             "Enter a hexadecimal hair material color in #RRGGBB format."),
            (self.eye_color, "Avatar eye color",
             "Enter a hexadecimal eye material color in #RRGGBB format."),
            (self.skin_color, "Avatar skin color",
             "Enter a hexadecimal skin material color in #RRGGBB format."),
            (self.outfit_color, "Avatar outfit color",
             "Enter a hexadecimal outfit material color in #RRGGBB format."),
            (self.save_appearance_button, "Save avatar appearance",
             "Save appearance preferences only for the selected assistant profile."),
            (self.install_button, "Install avatar creator",
             "Download and install the optional local avatar creator pack."),
            (self.open_button, "Open avatar creator",
             "Open the locally installed avatar creator in the browser."),
            (self.import_button, "Import VRM avatar",
             "Choose a VRM file and import it into the selected assistant profile."),
            (self.export_button, "Export VRM avatar",
             "Save the selected assistant's avatar model to a folder you choose, with its checksum."),
            (self.delete_button, "Remove VRM avatar",
             "Remove the saved VRM model from the selected assistant profile."),
            (self.preview_button, "Preview VRM avatar",
             "Open a preview of the selected assistant's saved full-body avatar."),
            (self.use_button, "Use avatar in main HUD",
             "Display the selected assistant's saved full-body avatar in the main HUD."),
            (self.view_face_button, "Camera: face",
             "Move the studio camera to the avatar's face."),
            (self.view_upper_button, "Camera: upper body",
             "Move the studio camera to the avatar's upper body."),
            (self.view_full_button, "Camera: full body",
             "Move the studio camera back until the whole avatar is in frame."),
            (self.reset_appearance_button, "Reset avatar appearance",
             "Throw away the selected assistant's saved look and start from the defaults."),
            (self.copy_target, "Copy the look to",
             "Choose the assistant that should receive this look."),
            (self.copy_appearance_button, "Copy avatar appearance",
             "Give the chosen assistant exactly the look currently on screen."),
        )
        for widget, name, description in controls:
            widget.setAccessibleName(name)
            widget.setAccessibleDescription(description)
        self.model_status.setAccessibleName("Saved avatar model status")
        self.model_status.setAccessibleDescription(
            "Shows whether a VRM model is saved for the selected assistant and its size."
        )
        self.status.setAccessibleName("Avatar Studio operation status")
        self.status.setAccessibleDescription(
            "Reports creator installation, import, preview and save outcomes."
        )
        self.profile_state.setAccessibleName("Avatar appearance state")
        self.profile_state.setAccessibleDescription(
            "Says whether the appearance on screen has been saved for the selected assistant."
        )
        self.progress.setAccessibleName("Avatar creator installation progress")
        self.progress.setAccessibleDescription(
            "Reports progress while the optional creator pack is being installed."
        )

        for (group_name, key), spin in getattr(self, "detail_sliders", {}).items():
            spin.setAccessibleName(f"Avatar {group_name} {key}")
            spin.setAccessibleDescription(
                f"Adjust the {key} morph target on the live body; 0 is neutral and 1 is full."
            )

    def _live_params(self):
        """The whole figure as the page needs it: every control, no save required."""
        return {
            "profile_id": self._profile_id(),
            "expression": str(self.expression.currentData() or "neutral"),
            "body_shape": str(self.body_shape.currentData() or "average"),
            "face_shape": str(self.face_shape.currentData() or "oval"),
            "hair_style": str(self.hair_style.currentData() or "short"),
            "outfit": str(self.outfit.currentData() or "casual"),
            "height_scale": float(self.height_scale.value()),
            "shoulder_scale": float(self.shoulder_scale.value()),
            "waist_scale": float(self.waist_scale.value()),
            "musculature": float(self.musculature.value()),
            "hair_color": self.hair_color.text().strip(),
            "eye_color": self.eye_color.text().strip(),
            "skin_color": self.skin_color.text().strip(),
            "outfit_color": self.outfit_color.text().strip(),
            "view_mode": str(self.view_mode.currentData() or "real"),
            "face": {key: float(spin.value())
                     for (group, key), spin in getattr(self, "detail_sliders", {}).items() if group == "face"},
            "body": {key: float(spin.value())
                     for (group, key), spin in getattr(self, "detail_sliders", {}).items() if group == "body"},
        }

    def _push_live(self, *_args):
        """Send the current controls to the hologram so the change shows as it is made."""
        if self.view is None:
            return
        payload = json.dumps(self._live_params())
        self.view.page().runJavaScript(f"window.studio && window.studio.apply({payload})")

    def _wire_live(self):
        for combo in (self.profile, self.expression, self.body_shape, self.face_shape,
                      self.hair_style, self.outfit, self.view_mode):
            combo.currentIndexChanged.connect(self._push_live)
        for spin in (self.height_scale, self.shoulder_scale, self.waist_scale, self.musculature):
            spin.valueChanged.connect(self._push_live)
        for spin in getattr(self, "detail_sliders", {}).values():
            spin.valueChanged.connect(self._push_live)
        for line in (self.hair_color, self.eye_color, self.skin_color, self.outfit_color):
            line.textChanged.connect(self._push_live)

    def _start_live(self):
        """Serve and open the bundled live hologram; no VRM and no download needed."""
        if self.view is None:
            self._set_accessible_status(self.status, 
                "The live hologram needs PyQt6-WebEngine. This build has no WebEngine."
            )
            return
        try:
            if not self.server.url:
                self.server.start()
            url = self.server.studio_url()
        except Exception as exc:
            self._set_accessible_status(self.status, f"Live hologram unavailable: {exc}")
            return
        self.view.loadFinished.connect(self._on_live_loaded)
        self.view.setUrl(QUrl(url))

    def _on_live_loaded(self, ok: bool):
        if not ok:
            self._set_accessible_status(self.status, "The live hologram page did not load.")
            return
        self._push_live()
        if not self.status.text() or "hologram" in self.status.text().lower():
            self._set_accessible_status(self.status, "Live hologram ready. Drag to orbit, scroll to zoom.")

    @staticmethod
    def _set_accessible_status(widget, text: str, description: str | None = None) -> None:
        """Keep Avatar Studio's visible result and spoken status in sync."""
        widget.setText(text)
        widget.setAccessibleDescription(description or text)

    def _profile_id(self):
        return str(self.profile.currentData())

    def _refresh(self):
        installed = self.installer.is_installed()
        self.install_button.setVisible(not installed)
        self.open_button.setEnabled(installed)
        if not self.status.text():
            if installed and self.installer.bundled_available() and not self.installer.installed_copy():
                self._set_accessible_status(
                    self.status,
                    "Avatar Studio is included in this build. Nothing to download or install."
                )
            else:
                self._set_accessible_status(
                    self.status,
                    "Creator pack installed locally." if installed
                    else "Creator pack is optional and has not been downloaded."
                )
        self._refresh_profile()

    def _refresh_profile(self):
        self._suppress_dirty = True
        try:
            self._load_profile_into_widgets()
        finally:
            self._suppress_dirty = False
            self._mark_clean("")
            self._fill_copy_targets()
        profile_id = self._profile_id()
        try:
            metadata = self.models.metadata(profile_id)
        except Exception as exc:
            metadata = None
            self._set_accessible_status(self.status, f"Could not read this profile's avatar metadata: {exc}")
        if metadata:
            size_mb = float(metadata.get("size_bytes", 0)) / (1024 * 1024)
            self._set_accessible_status(
                self.model_status,
                f"{profile_id.upper()} \u00b7 VRM saved ({size_mb:.1f} MB) \u00b7 "
                f"{metadata.get('mesh_count', 0)} meshes"
            )
        else:
            self._set_accessible_status(self.model_status, f"{profile_id.upper()} \u00b7 No full-body VRM imported")

    def _load_profile_into_widgets(self):
        profile_id = self._profile_id()
        self._push_live()
        try:
            appearance = self.appearances.load(profile_id)
            self.expression.blockSignals(True)
            index = self.expression.findData(appearance.expression)
            self.expression.setCurrentIndex(max(0, index))
            self.expression.blockSignals(False)
            for widget, value in (
                (self.body_shape, appearance.body_shape),
                (self.face_shape, appearance.face_shape),
                (self.hair_style, appearance.hair_style),
                (self.outfit, appearance.outfit),
            ):
                widget.blockSignals(True)
                widget.setCurrentIndex(max(0, widget.findData(value)))
                widget.blockSignals(False)
            self.height_scale.setValue(appearance.height_scale)
            self.shoulder_scale.setValue(appearance.shoulder_scale)
            self.waist_scale.setValue(appearance.waist_scale)
            self.musculature.setValue(appearance.musculature)
            self.hair_color.setText(appearance.hair_color)
            self.eye_color.setText(appearance.eye_color)
            self.skin_color.setText(appearance.skin_color)
            self.outfit_color.setText(appearance.outfit_color)
            saved_details = {
                "face": getattr(appearance, "face_details", {}) or {},
                "body": getattr(appearance, "body_details", {}) or {},
            }
            for (group, key), spin in getattr(self, "detail_sliders", {}).items():
                spin.blockSignals(True)
                spin.setValue(float(saved_details.get(group, {}).get(key, 0.0)))
                spin.blockSignals(False)
        except Exception as exc:
            self.expression.blockSignals(False)
            self._set_accessible_status(self.status, f"Could not read this profile's appearance: {exc}")
        try:
            metadata = self.models.metadata(profile_id)
        except Exception as exc:
            metadata = None
            self._set_accessible_status(self.status, f"Could not read this profile's avatar metadata: {exc}")
        if metadata:
            size_mb = float(metadata.get("size_bytes", 0)) / (1024 * 1024)
            self._set_accessible_status(self.model_status, 
                f"{profile_id.upper()} · VRM saved ({size_mb:.1f} MB) · "
                f"{metadata.get('mesh_count', 0)} meshes"
            )
            self.delete_button.setEnabled(True)
            self.preview_button.setEnabled(self.installer.is_installed())
            self.use_button.setEnabled(self.installer.is_installed() and QWebEngineView is not None)
        else:
            self._set_accessible_status(self.model_status, f"{profile_id.upper()} · No full-body VRM imported")
            self.delete_button.setEnabled(False)
            # Nothing is locked behind an import: the studio opens with every tool
            # available. PREVIEW opens the local creator when no VRM exists yet, and
            # USE AS MAIN AVATAR says what is missing instead of being greyed out.
            self.preview_button.setEnabled(self.installer.is_installed())
            self.use_button.setEnabled(self.installer.is_installed() and QWebEngineView is not None)

    def _suppress(self) -> bool:
        return bool(getattr(self, "_suppress_dirty", False))

    def _mark_dirty(self, *_args) -> None:
        if self._suppress():
            return
        self._dirty = True
        if getattr(self, "profile_state", None) is not None:
            self.profile_state.setText("UNSAVED")
            self.profile_state.setStyleSheet(f"color: {C.PRI};")

    def _mark_clean(self, text: str = "") -> None:
        self._dirty = False
        if getattr(self, "profile_state", None) is not None:
            self.profile_state.setText(text)
            self.profile_state.setStyleSheet(f"color: {C.TEXT_DIM};")

    def _watch_appearance(self) -> None:
        for widget in (self.body_shape, self.face_shape, self.hair_style, self.outfit, self.expression):
            widget.currentIndexChanged.connect(self._mark_dirty)
        for spin in getattr(self, "detail_sliders", {}).values():
            spin.valueChanged.connect(self._mark_dirty)
        for field in (self.hair_color, self.eye_color, self.skin_color, self.outfit_color):
            field.textChanged.connect(self._mark_dirty)
        for spin in (self.height_scale, self.shoulder_scale, self.waist_scale, self.musculature):
            spin.valueChanged.connect(self._mark_dirty)

    def _fill_copy_targets(self) -> None:
        if getattr(self, "copy_target", None) is None:
            return
        current = self._profile_id()
        self.copy_target.clear()
        for label, profile_id in assistant_profile_options():
            if profile_id != current:
                self.copy_target.addItem(label, profile_id)
        self.copy_target.setEnabled(self.copy_target.count() > 0)
        self.copy_appearance_button.setEnabled(self.copy_target.count() > 0)

    def _reset_appearance(self) -> None:
        profile_id = self._profile_id()
        confirm = QMessageBox.question(
            self,
            "Reset appearance",
            f"Throw away the saved look for {profile_id.upper()} and go back to the defaults?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            self.appearances.reset(profile_id)
        except Exception as exc:
            self._set_accessible_status(self.status, f"Could not reset this profile: {exc}")
            return
        self._refresh_profile()
        self._mark_clean("RESET")
        self._set_accessible_status(self.status, f"{profile_id.upper()} is back to the default look.")

    def _copy_appearance(self) -> None:
        target = self.copy_target.currentData() if getattr(self, "copy_target", None) else None
        if not target:
            return
        try:
            source = self.appearances.load(self._profile_id())
            updated = replace(
                source,
                profile_id=str(target),
                body_shape=str(self.body_shape.currentData()),
                face_shape=str(self.face_shape.currentData()),
                hair_style=str(self.hair_style.currentData()),
                outfit=str(self.outfit.currentData()),
                height_scale=float(self.height_scale.value()),
                shoulder_scale=float(self.shoulder_scale.value()),
                waist_scale=float(self.waist_scale.value()),
                musculature=float(self.musculature.value()),
                hair_color=str(self.hair_color.text()),
                eye_color=str(self.eye_color.text()),
                skin_color=str(self.skin_color.text()),
                outfit_color=str(self.outfit_color.text()),
                expression=str(self.expression.currentData()),
                face_details={key: float(spin.value())
                              for (group, key), spin in getattr(self, "detail_sliders", {}).items() if group == "face"},
                body_details={key: float(spin.value())
                              for (group, key), spin in getattr(self, "detail_sliders", {}).items() if group == "body"},
            )
            self.appearances.save(updated)
        except Exception as exc:
            self._set_accessible_status(self.status, f"Could not copy the look: {exc}")
            return
        self._set_accessible_status(self.status, f"Look copied to {str(target).upper()}.")

    def _save_appearance(self):
        try:
            profile_id = self._profile_id()
            current = self.appearances.load(profile_id)
            updated = replace(
                current,
                body_shape=str(self.body_shape.currentData()),
                face_shape=str(self.face_shape.currentData()),
                hair_style=str(self.hair_style.currentData()),
                outfit=str(self.outfit.currentData()),
                height_scale=self.height_scale.value(),
                shoulder_scale=self.shoulder_scale.value(),
                waist_scale=self.waist_scale.value(),
                musculature=self.musculature.value(),
                hair_color=self.hair_color.text().strip(),
                eye_color=self.eye_color.text().strip(),
                skin_color=self.skin_color.text().strip(),
                outfit_color=self.outfit_color.text().strip(),
                face_details={key: float(spin.value())
                              for (group, key), spin in getattr(self, "detail_sliders", {}).items()
                              if group == "face" and spin.value() > 0.0},
                body_details={key: float(spin.value())
                              for (group, key), spin in getattr(self, "detail_sliders", {}).items()
                              if group == "body" and spin.value() > 0.0},
            )
            self.appearances.save(updated)
            if self._preview_dialog is not None and self._preview_dialog.isVisible():
                self._preview_dialog.reload_model()
            self._mark_clean("SAVED")
            self._set_accessible_status(self.status, 
                f"{profile_id.upper()} appearance saved. Reopen or reload the preview to apply compatible VRM mappings."
            )
        except Exception as exc:
            QMessageBox.warning(self, "Avatar Appearance", str(exc))

    def _save_expression(self):
        if not hasattr(self, "expression"):
            return
        try:
            profile_id = self._profile_id()
            appearance = self.appearances.load(profile_id)
            expression = str(self.expression.currentData() or "neutral")
            self.appearances.save(replace(appearance, expression=expression))
            if self._preview_dialog is not None:
                self._preview_dialog.set_expression(expression)
            self._set_accessible_status(self.status, f"{profile_id.upper()} expression saved: {expression}.")
        except Exception as exc:
            QMessageBox.warning(self, "Avatar Expression", str(exc))

    def _use_as_hud(self):
        if not self.installer.is_installed():
            self._set_accessible_status(self.status, "Avatar Studio is not available in this build.")
            return
        if not self.models.has_model(self._profile_id()):
            self._set_accessible_status(self.status, 
                f"{self._profile_id().upper()} has no VRM yet. The local creator is open: "
                "export a .vrm from it, then use IMPORT VRM here."
            )
            self._open_creator()
            return
        try:
            self.models.set_hud_enabled(self._profile_id(), True)
        except Exception as exc:
            QMessageBox.warning(self, "Avatar HUD", str(exc))
            return
        self.use_as_hud.emit(self._profile_id())
        self.accept()

    def _install_pack(self):
        if self._worker is not None and self._worker.isRunning():
            return
        self.install_button.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.setAccessibleDescription(
            "Avatar creator installation is running. Total download size is not available yet."
        )
        self.progress.show()
        self._set_accessible_status(self.status, "Downloading and verifying the optional avatar creator pack…")
        self._worker = _InstallWorker(self.installer, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.installed.connect(self._on_installed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._worker_finished)
        self._worker.start()

    def _on_progress(self, downloaded: int, total: int):
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, int(downloaded * 100 / total)))
            self.progress.setAccessibleDescription(
                f"Avatar creator installation is {self.progress.value()} percent complete."
            )
        else:
            self.progress.setRange(0, 0)
            self.progress.setAccessibleDescription(
                "Avatar creator installation is running; total download size is not available."
            )

    def _on_installed(self, path: str):
        self.progress.setValue(100)
        self.progress.setAccessibleDescription("Avatar creator installation is 100 percent complete.")
        self._set_accessible_status(self.status, f"Avatar creator installed at: {path}")
        self._refresh()

    def _on_failed(self, message: str):
        self._set_accessible_status(self.status, "Avatar creator installation failed.")
        QMessageBox.warning(self, "Avatar Creator", message)

    def _worker_finished(self):
        self.progress.hide()
        self.install_button.setEnabled(True)
        self._worker = None
        self._refresh()

    def _open_creator(self):
        try:
            url = self.server.start()
            if not QDesktopServices.openUrl(QUrl(url)):
                self._set_accessible_status(self.status, f"Open this local URL in your browser: {url}")
            else:
                self._set_accessible_status(self.status, "Avatar creator opened locally. Export a .vrm file, then import it here.")
        except Exception as exc:
            QMessageBox.warning(self, "Avatar Creator", str(exc))

    def _export_vrm(self):
        profile_id = self._profile_id()
        suggested = str(Path.home() / f"{profile_id}.vrm")
        file_name, _ = QFileDialog.getSaveFileName(
            self, "Export VRM for " + profile_id.upper(), suggested, "VRM avatar (*.vrm)"
        )
        if not file_name:
            return None
        result = self.export_vrm(file_name)
        return result

    def export_vrm(self, file_name):
        """Export the saved model to a path, saying what was written or why nothing was."""
        profile_id = self._profile_id()
        overwrite = Path(file_name).exists()
        try:
            result = export_model(self.models, profile_id, file_name, overwrite=overwrite)
        except ExportError as exc:
            self._set_accessible_status(self.status, f"NOT EXPORTED: {exc}")
            return {"ok": False, "error": str(exc)}
        self._set_accessible_status(
            self.status,
            f"Exported {profile_id.upper()} to {result['path']} · {result['bytes']} bytes · "
            f"sha256 {result['sha256'][:12]}... · record {Path(result['sidecar']).name}")
        return {"ok": True, **result}

    def _import_vrm(self):
        profile_id = self._profile_id()
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Import VRM for " + profile_id.upper(),
            str(Path.home()), "VRM avatar (*.vrm)"
        )
        if not file_name:
            return
        replacing = self.models.profile_dir(profile_id).exists() or self.models.profile_dir(profile_id).is_symlink()
        title = "Confirm VRM replacement" if replacing else "Confirm VRM import"
        message = (
            f"Replace the current VRM for {profile_id.upper()}? The existing model will be retained as a backup."
            if replacing else f"Import this VRM model for {profile_id.upper()}?"
        )
        answer = QMessageBox.warning(
            self, title, message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            result = import_vrm_model(
                file_name, profile_id, avatar_store=self.models,
                replace_existing=replacing,
            )
            backup_note = (
                f" · backup {result['backup_id']}" if result["backup_id"] else ""
            )
            self._set_accessible_status(
                self.status,
                f"Saved VRM for {profile_id.upper()} · "
                f"{result['size_bytes'] // 1024} KB · SHA-256 {result['sha256'][:12]}{backup_note}."
            )
            self._refresh_profile()
        except Exception as exc:
            QMessageBox.warning(self, "Invalid VRM", str(exc))

    def _preview_model(self):
        try:
            self.server.start()
            url = self.server.preview_url(self._profile_id())
            if QWebEngineView is None:
                if not QDesktopServices.openUrl(QUrl(url)):
                    self._set_accessible_status(self.status, f"Install PyQt6-WebEngine or open this local preview URL: {url}")
                else:
                    self._set_accessible_status(self.status, "Full-body VRM preview opened in your browser.")
                return
            expression = self.appearances.load(self._profile_id()).expression
            if self._preview_dialog is None:
                self._preview_dialog = AvatarPreviewDialog(url, self, expression=expression)
            else:
                self._preview_dialog.set_preview_url(url)
                self._preview_dialog.set_expression(expression)
            self._preview_dialog.show()
            self._preview_dialog.raise_()
            self._preview_dialog.activateWindow()
            self._set_accessible_status(self.status, "Full-body VRM is open inside BATMAN. Drag to rotate and scroll to zoom.")
        except Exception as exc:
            QMessageBox.warning(self, "VRM Preview", str(exc))

    def _restore_vrm_backup(self):
        profile_id = self._profile_id()
        try:
            backups = list_avatar_model_backups(profile_id, avatar_store=self.models)
        except Exception as exc:
            QMessageBox.warning(self, "Avatar backup review failed", str(exc))
            return
        if not backups:
            QMessageBox.information(
                self, "Avatar backup restore",
                f"No verified backups are available for {profile_id.upper()}.",
            )
            return
        labels = {
            f"{item['backup_id']} · {item['size_bytes'] // 1024} KB · {item['sha256'][:12]}": item
            for item in backups
        }
        selected, accepted = QInputDialog.getItem(
            self, "Choose avatar backup", "Restore this retained model:",
            list(labels), 0, False,
        )
        if not accepted or selected not in labels:
            return
        backup = labels[selected]
        answer = QMessageBox.warning(
            self, "Confirm VRM backup restore",
            f"Restore the selected model for {profile_id.upper()}? "
            "The selected backup will remain available, and any current model will be retained as another backup.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            result = restore_avatar_model_backup(
                profile_id, backup["backup_id"], avatar_store=self.models
            )
            self._set_accessible_status(
                self.status,
                f"Restored VRM backup for {profile_id.upper()} · "
                f"SHA-256 {result['sha256'][:12]}.",
            )
            self._refresh_profile()
        except Exception as exc:
            QMessageBox.warning(self, "VRM backup restore failed", str(exc))

    def _delete_vrm(self):
        profile_id = self._profile_id()
        answer = QMessageBox.warning(
            self, "Remove active VRM",
            f"Remove the active full-body model for {profile_id.upper()}? "
            "The model will be preserved as a restorable backup, not permanently deleted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            result = archive_avatar_model(profile_id, avatar_store=self.models)
            self._set_accessible_status(
                self.status,
                f"Removed active VRM for {profile_id.upper()} · backup {result['backup_id']} retained."
            )
            self._refresh_profile()
        except Exception as exc:
            QMessageBox.warning(self, "VRM removal failed", str(exc))

    def closeEvent(self, event):
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(
                self, "Avatar Creator", "Wait for the pack installation to finish before closing."
            )
            event.ignore()
            return
        if self._preview_dialog is not None:
            self._preview_dialog.close()
        self.server.stop()
        super().closeEvent(event)
