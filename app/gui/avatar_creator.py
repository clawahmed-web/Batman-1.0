"""Desktop dialog for installing, launching and importing per-assistant VRM avatars."""
from __future__ import annotations

from pathlib import Path
import json
from dataclasses import replace
import threading

from PyQt6.QtCore import QThread, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
    QDoubleSpinBox, QFormLayout, QGroupBox, QInputDialog, QLineEdit, QProgressBar,
    QPushButton, QVBoxLayout, QWidget,
)

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError:  # optional fallback for source environments without WebEngine
    QWebEngineView = None

from core.avatar_creator_installer import AvatarCreatorInstaller
from core.avatar_creator_server import AvatarCreatorServer
from core.assistant_profiles import initialize_profiles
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
OUTFIT_OPTIONS = (("CASUAL", "casual"), ("BUSINESS", "business"), ("TACTICAL", "tactical"), ("FORMAL", "formal"), ("CUSTOM", "custom"))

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
        self.setMinimumWidth(560)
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

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        title = QLabel("FULL-BODY HUMANOID AVATAR")
        title.setFont(px_font(14, spacing=2.2))
        title.setStyleSheet(f"color: {C.PRI};")
        layout.addWidget(title)

        intro = QLabel(
            "Install the optional local creator, build a VRM in your browser, "
            "export it, then import it into one assistant profile. "
            "No avatar upload or cloud rendering is used."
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
        appearance_form.addRow(self.save_appearance_button)
        layout.addWidget(appearance_group)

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
        self.delete_button = QPushButton("REMOVE VRM")
        self.restore_button = QPushButton("RESTORE BACKUP")
        self.preview_button = QPushButton("PREVIEW VRM")
        self.use_button = QPushButton("USE AS MAIN AVATAR")
        for button in (self.install_button, self.open_button, self.import_button):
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

        self.install_button.clicked.connect(self._install_pack)
        self.open_button.clicked.connect(self._open_creator)
        self.import_button.clicked.connect(self._import_vrm)
        self.delete_button.clicked.connect(self._delete_vrm)
        self.restore_button.clicked.connect(self._restore_vrm_backup)
        self.preview_button.clicked.connect(self._preview_model)
        self.use_button.clicked.connect(self._use_as_hud)
        self._apply_accessibility_metadata()
        self._refresh()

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
            (self.delete_button, "Remove VRM avatar",
             "Remove the saved VRM model from the selected assistant profile."),
            (self.preview_button, "Preview VRM avatar",
             "Open a preview of the selected assistant's saved full-body avatar."),
            (self.use_button, "Use avatar in main HUD",
             "Display the selected assistant's saved full-body avatar in the main HUD."),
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
        self.progress.setAccessibleName("Avatar creator installation progress")
        self.progress.setAccessibleDescription(
            "Reports progress while the optional creator pack is being installed."
        )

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
            self._set_accessible_status(
                self.status,
                "Creator pack installed locally." if installed
                else "Creator pack is optional and has not been downloaded."
            )
        self._refresh_profile()

    def _refresh_profile(self):
        profile_id = self._profile_id()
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
            self.preview_button.setEnabled(False)
            self.use_button.setEnabled(False)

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
            )
            self.appearances.save(updated)
            if self._preview_dialog is not None and self._preview_dialog.isVisible():
                self._preview_dialog.reload_model()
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
        if self.models.has_model(self._profile_id()) and self.installer.is_installed():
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
