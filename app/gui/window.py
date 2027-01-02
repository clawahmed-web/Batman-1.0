"""gui/window.py — MainWindow — lays the HUD out and owns every signal the rest of the app talks to.

Split out of ui.py in Mark LVII; behaviour unchanged."""
from __future__ import annotations

import json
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
    QFontDatabase, QIcon, QKeySequence, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QGraphicsScene, QGraphicsView, QGraphicsPixmapItem,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar, QSlider,
)

from core.runtime_identity import runtime_profile
from gui.theme import (
    API_FILE,
    APP_PROTOCOL,
    APP_VERSION,
    C,
    CONFIG_DIR,
    DEFAULT_UI_COLOR,
    HAVE_VIDEO,
    QAudioOutput,
    QGraphicsVideoItem,
    QMediaPlayer,
    _DEFAULT_H,
    _DEFAULT_W,
    _LEFT_W,
    _MIN_H,
    _MIN_W,
    _OS,
    _RIGHT_W,
    _read_full_config,
    apply_ui_accent,
    current_palette,
    retheme_all_widgets,
)
from gui.metrics import (
    _metrics,
)
from gui.hud import (
    HudCanvas,
)
from gui.widgets import (
    FileDropZone,
    LogWidget,
    MetricBar,
    _CameraPreview,
    _FILE_ICONS,
    _file_category,
    _fmt_size,
)
from gui.overlays import (
    AudioDeviceOverlay,
    ClipboardPanel,
    ConfirmBanner,
    PermissionBanner,
    ResourcePermissionBanner,
    PermissionManagerOverlay,
    CustomizeOverlay,
    MemoryOverlay,
    PluginManagerOverlay,
    PluginSettingsOverlay,
    RemoteKeyOverlay,
    SetupOverlay,
)
from gui.providers_panel import (
    ProvidersOverlay,
)

from PyQt6.QtWidgets import QGridLayout

from gui.style import DISPLAY_CSS, btn_css, hud_font, px_font, scroll_css
from gui.look import LOOK, AppearanceOverlay, Dock, DockButton, HudRoot, connector
from gui.overlays import _framed as _hud_framed
_hud_framed(AppearanceOverlay)
from gui.widgets import (AppTiles, BatmanEmblem, CommandFrame, DataRow, HeaderBar,
                         HoloPanel, IconButton, PanelText, RingGauge, RoutineRow, Sparkline,
                         StateChip, StatusStrip, TaskRow)


class MainWindow(QMainWindow):
    _log_sig        = pyqtSignal(str)
    _state_sig      = pyqtSignal(str)
    _content_sig    = pyqtSignal(str, str)   # (title, text) — thread-safe content display
    _results_sig    = pyqtSignal(str, list)  # (query, pages) — thread-safe result pages
    _runtime_failure_sig = pyqtSignal(str)  # safe error type only; adds restart action
    _profile_restart_enabled_sig = pyqtSignal(bool)  # marshal restart-button state onto Qt thread
    _close_requested_sig = pyqtSignal()  # defer window close until runtime cleanup completes
    _page_answer_sig = pyqtSignal(str)   # a page question's answer, off the GUI thread
    _codejob_sig    = pyqtSignal(object)     # dev_agent job state — live coding panel
    _reconfig_sig   = pyqtSignal()           # trigger setup overlay from any thread
    _camera_sig     = pyqtSignal(bytes)      # show camera frame preview (small overlay)
    _cam_stream_sig = pyqtSignal(bool)       # True=start live stream, False=stop
    _cam_frame_sig  = pyqtSignal(bytes)      # live camera frame → HUD area
    _apps_sig       = pyqtSignal(list)       # Deck: the open apps, looked up off the UI thread
    _video_open_sig  = pyqtSignal(str, str, bool, str)  # video, title, muted, audio
    _image_open_sig  = pyqtSignal(str, str)   # still picture on the HUD: path, title
    _wake_btns_sig   = pyqtSignal()          # wake state resolved off-thread
    _video_close_sig = pyqtSignal()
    _video_mute_sig  = pyqtSignal(bool)
    _video_seek_sig  = pyqtSignal(float, bool)          # seconds, relative
    _video_pause_sig = pyqtSignal(bool)
    _clipboard_sig  = pyqtSignal(str)        # clipboard text changed (thread-safe)
    _confirm_sig    = pyqtSignal(str, str)   # (title, detail) — irreversible-action gate
    _confirm_hide_sig = pyqtSignal()
    _permission_sig = pyqtSignal(str, str, str, bool)  # request id, title, detail, persistent option
    _permission_hide_sig = pyqtSignal()
    _resource_permission_sig = pyqtSignal(str, str, str, str, str, str, str, bool)
    _resource_permission_hide_sig = pyqtSignal()
    _wake_dl_sig    = pyqtSignal(bool, str)  # wake-word install finished (ok, message)
    _quiz_sig       = pyqtSignal(str, object, object)  # (topic, questions, grader)
    _quiz_hide_sig  = pyqtSignal()
    _review_sig     = pyqtSignal(str, str, object, object)  # document review payload
    _viseme_push_sig = pyqtSignal(object, float, float, object)
    _viseme_clear_sig = pyqtSignal(object)

    def __init__(self, face_path: str):
        super().__init__()
        self._face_path = face_path

        # Load customization from config
        _cfg = _read_full_config()
        self._assistant_name: str = runtime_profile().display_name
        self._agent_task_runtime = None
        self._agent_dispatcher = None
        self._agent_task_panel = None
        self._assistant_session_registry = None
        self._assistant_session_store = None
        self._assistant_storage_settings = None
        self._assistant_storage_settings_store = None
        self._assistant_storage_quota_manager = None
        self._assistant_backup_quota_manager = None
        self._assistant_archive_quota_manager = None
        self._assistant_archive_store = None
        self._assistant_conversation_service = None
        self._assistant_conversation_hub = None
        self._assistant_conversation_windows = {}
        self._avatar_hud_server = None
        self._avatar_hud_widget = None
        self._avatar_hud_profile_id = None
        _display = self._assistant_name.upper()

        # Apply the saved UI colour BEFORE panels/stylesheets are built
        _ui_color = (_cfg.get("ui_color") or "").strip()
        if _ui_color and _ui_color.lower() != DEFAULT_UI_COLOR:
            apply_ui_accent(_ui_color)

        self.setWindowTitle(f"{APP_VERSION} — {_display}")
        # Use the same BATMAN shield in the title bar and task switcher.
        try:
            _brand_icon = Path(__file__).resolve().parent.parent / "config" / "batman.ico"
            if not _brand_icon.exists():
                self._build_batman_icon(_brand_icon)
            if _brand_icon.exists():
                self.setWindowIcon(QIcon(str(_brand_icon)))
        except Exception as _icon_error:
            print(f"[BATMAN] window icon unavailable: {_icon_error}")
        self.setMinimumSize(_MIN_W, _MIN_H)
        self.resize(_DEFAULT_W, _DEFAULT_H)

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            (screen.width()  - _DEFAULT_W) // 2,
            (screen.height() - _DEFAULT_H) // 2,
        )

        self.on_runtime_restart = None  # callable only after the previous runtime has stopped
        self.on_profile_restart = None  # graceful restart after applying a pending assistant profile
        self.on_runtime_close = None  # callable from the Qt thread; requests async runtime shutdown
        self._runtime_close_allowed = False
        self._close_request_pending = False
        self.on_runtime_shutdown_retry = None
        self._shutdown_retry_pending = False
        self.on_text_command   = None
        self.on_remote_clicked = None   # callable: () -> (url, key) | None
        self.on_interrupt      = None   # callable: () -> None — stop JARVIS mid-speech
        self.on_voice_change   = None   # callable: () -> None — rebuild session with new voice
        self.on_audio_device_change = None  # callable: () -> None — reopen audio streams
        self.get_audio_health = None  # callable: () -> thread-safe runtime audio counters
        self._confirm_overlay  = None   # live ConfirmBanner, if one is on screen
        self._permission_overlay = None
        self._resource_permission_overlay = None
        self._permission_manager_overlay = None
        self.get_plugins       = None   # callable: () -> list[dict], set by JarvisLive
        self.get_plugin_settings = None # callable: () -> list[dict] settings schemas, set by JarvisLive
        self.on_wake_toggle    = None   # callable: (enable: bool) -> str, set by JarvisLive
        self.on_wake_manual    = None   # callable: () -> None — manual sleep/wake
        self.on_push_to_talk   = None   # callable: (enable: bool) -> str scope
        self.ptt_hold          = None   # callable: (held: bool) -> None — windowed chord
        self.wake_get_state    = None   # callable: () -> dict {enabled, awake, ready}
        self._muted            = False
        self._current_file: str | None = None
        self._remote_overlay: RemoteKeyOverlay | None = None
        self._customize_overlay: CustomizeOverlay | None = None

        # Mark 58: the window's ground is painted (gui/look.HudRoot) and
        # every panel on it is transparent, so the whole window is one scene.
        central = HudRoot()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(10)

        self._left_panel = self._build_left_panel()
        body.addWidget(self._left_panel, stretch=0)

        # Center column: HUD + resizable content panel via QSplitter
        self.hud = HudCanvas(face_path, _display)
        self.hud.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._content_panel = self._build_content_panel()
        self._quiz_panel = self._build_quiz_panel()

        # Live camera container — replaces HUD when camera stream is active
        _cam_cont = QWidget()
        _cam_cont.setStyleSheet("background: #000308;")
        _cam_v = QVBoxLayout(_cam_cont)
        _cam_v.setContentsMargins(0, 0, 0, 0)
        _cam_v.setSpacing(0)
        _cam_hdr = QHBoxLayout()
        _cam_hdr.setContentsMargins(8, 5, 8, 5)
        _cam_title = QLabel("◈  CAMERA FEED")
        _cam_title.setAccessibleName("Live camera feed heading")
        _cam_title.setAccessibleDescription("The live camera preview is currently displayed in the main HUD.")
        _cam_title.setFont(hud_font(8, QFont.Weight.Bold))
        _cam_title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        _cam_hdr.addWidget(_cam_title)
        _cam_hdr.addStretch()
        _cam_x = QPushButton("✕  CLOSE")
        _cam_x.setAccessibleName("Close live camera feed")
        _cam_x.setAccessibleDescription("Stop the camera stream and return the main HUD to its previous view.")
        _cam_x.setFont(hud_font(8, QFont.Weight.Bold))
        _cam_x.setCursor(Qt.CursorShape.PointingHandCursor)
        _cam_x.setStyleSheet(f"""
            QPushButton {{
                color: {C.TEXT_DIM}; background: transparent;
                border: none; padding: 2px 6px;
            }}
            QPushButton:hover {{ color: {C.PRI}; }}
        """)
        _cam_x.clicked.connect(self.stop_camera_stream)
        _cam_hdr.addWidget(_cam_x)
        _cam_v.addLayout(_cam_hdr)
        self._cam_live_lbl = QLabel()
        self._cam_live_lbl.setAccessibleName("Live camera preview")
        self._cam_live_lbl.setAccessibleDescription("Visual preview from the active camera stream.")
        self._cam_live_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._cam_live_lbl.setStyleSheet("background: transparent;")
        self._cam_live_lbl.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        _cam_v.addWidget(self._cam_live_lbl, stretch=1)

        # ── Video surface ────────────────────────────────────────────────
        # Built exactly like the camera page above and stacked beside it,
        # because it is the same idea: something takes the centre of the HUD
        # for a while and then gives it back. Sharing the stack rather than
        # inventing a second mechanism means the avatar, the camera and a video
        # can never be on screen at once.
        self._video_split = False        # is the sound a separate stream?
        self._video_auto_muted = False   # did JARVIS close the mic, or the user?
        # A plain flag rather than reading the widget. video_is_playing() is
        # called from plugin threads, and reading a widget's state from one is
        # not something to rely on; an attribute is.
        self._video_on = False
        self._video_cont = QWidget()
        self._video_cont.setStyleSheet(f"background: {C.BG};")
        _vid_v = QVBoxLayout(self._video_cont)
        _vid_v.setContentsMargins(8, 6, 8, 8)
        _vid_v.setSpacing(4)

        _vid_hdr = QHBoxLayout()
        self._video_title = QLabel("▶  VIDEO")
        self._video_title.setAccessibleName("Video playback heading")
        self._video_title.setAccessibleDescription("A video is displayed in the main HUD.")
        self._video_title.setFont(hud_font(9, QFont.Weight.Bold))
        self._video_title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        _vid_hdr.addWidget(self._video_title)
        _vid_hdr.addStretch()

        def _vid_btn(text: str) -> QPushButton:
            b = QPushButton(text)
            if "SOUND" in text:
                b.setAccessibleName("Toggle video sound")
                b.setAccessibleDescription("Video sound starts muted. Activate to change the soundtrack mute state.")
            else:
                b.setAccessibleName("Close video playback")
                b.setAccessibleDescription("Stop the video and return the main HUD to its previous view.")
            b.setFont(hud_font(8, QFont.Weight.Bold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    color: {C.TEXT_DIM}; background: transparent;
                    border: none; padding: 2px 6px;
                }}
                QPushButton:hover {{ color: {C.PRI}; }}
            """)
            return b

        # Muted is the default and the button says so, because a soundtrack
        # talking over JARVIS is the one way this feature could make the
        # assistant worse rather than better.
        self._video_mute_btn = _vid_btn("🔇  SOUND OFF")
        self._video_mute_btn.clicked.connect(self._toggle_video_mute)
        _vid_hdr.addWidget(self._video_mute_btn)

        _vid_x = _vid_btn("✕  CLOSE")
        _vid_x.clicked.connect(self.stop_video)
        _vid_hdr.addWidget(_vid_x)
        _vid_v.addLayout(_vid_hdr)

        # A GRAPHICS ITEM, NOT A QVideoWidget.
        #
        # QVideoWidget gets a native window of its own, and a native window
        # is painted by the compositor above every ordinary widget that
        # shares the screen with it — so the settings drawer opened
        # *underneath* the video and raise_() could not help, because the
        # two are not in the same painting order at all. A video item drawn
        # into a QGraphicsView goes through Qt's own painter like any other
        # widget, and anything laid over it stays over it.
        #
        # The surface is built whether or not Qt can play video, because a
        # STILL PICTURE needs a scene and a view and nothing else. A Qt
        # install without the multimedia plugins can still put a photo where
        # the avatar sits, and `generate_image` has been looking for somewhere
        # to show its own output since Mark LV.
        self._video_scene = QGraphicsScene(self)
        self._image_item = QGraphicsPixmapItem()
        self._image_item.setTransformationMode(
            Qt.TransformationMode.SmoothTransformation)
        self._image_item.setVisible(False)
        self._video_scene.addItem(self._image_item)
        self._video_widget = QGraphicsView(self._video_scene)
        self._video_widget.setStyleSheet("background: #000; border: none;")
        self._video_widget.setFrameShape(QGraphicsView.Shape.NoFrame)
        self._video_widget.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._video_widget.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._video_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        _vid_v.addWidget(self._video_widget, stretch=1)

        if HAVE_VIDEO:
            self._video_item = QGraphicsVideoItem()
            self._video_scene.addItem(self._video_item)

            self._video_audio = QAudioOutput()
            self._video_audio.setMuted(True)
            self._video_player = QMediaPlayer()
            self._video_player.setVideoOutput(self._video_item)
            # Keep the picture filling the view as the window is resized.
            self._video_item.nativeSizeChanged.connect(self._fit_video)
            self._video_player.setAudioOutput(self._video_audio)
            self._video_player.errorOccurred.connect(self._on_video_error)
            # Where the video is, kept on the Qt thread so video_state() can be
            # read from any thread without touching the player.
            self._video_player.positionChanged.connect(self._on_video_position)
            self._video_player.durationChanged.connect(self._on_video_duration)
            self._video_player.playbackStateChanged.connect(self._on_video_playback)

            # A SECOND player, for sound that arrives separately.
            #
            # YouTube no longer serves a single stream carrying both picture and
            # sound — not for new uploads and not for old ones; checked against
            # three videos including the oldest on the site, and every one of
            # them offered zero combined formats. Picture and sound are two
            # URLs, so they are two players, started together and nudged back
            # into line by the timer below.
            #
            # A local file or a direct video URL still uses the first player
            # alone: one stream, one player, nothing to synchronise.
            self._video_sound = QMediaPlayer()
            self._video_sound_out = QAudioOutput()
            self._video_sound_out.setMuted(True)
            self._video_sound.setAudioOutput(self._video_sound_out)

            self._video_sync = QTimer(self)
            self._video_sync.setInterval(1000)
            self._video_sync.timeout.connect(self._sync_video_sound)
        else:
            # Pictures still work; only the moving ones are missing, and the
            # open path says so when one is actually asked for.
            self._video_item = None
            self._video_player = None
            self._video_audio = None
            self._video_sound = None
            self._video_sound_out = None
            self._video_sync = None

        # Stack: 0 = animated HUD, 1 = live camera, 2 = video
        self._hud_cam_stack = QStackedWidget()
        self._hud_cam_stack.addWidget(self.hud)
        self._hud_cam_stack.addWidget(_cam_cont)
        self._hud_cam_stack.addWidget(self._video_cont)

        self._center_split = QSplitter(Qt.Orientation.Vertical)
        self._center_split.setHandleWidth(10)
        self._center_split.setStyleSheet(f"""
            QSplitter::handle {{ background: transparent; }}
            QSplitter::handle:hover {{ background: {C.PRI_GHO}; }}
        """)
        self._center_split.addWidget(self._hud_cam_stack)
        self._center_split.addWidget(self._content_panel)
        self._center_split.addWidget(self._quiz_panel)
        self._center_split.setStretchFactor(0, 3)
        self._center_split.setStretchFactor(1, 1)
        self._center_split.setCollapsible(0, False)
        self._center_split.splitterMoved.connect(lambda *_a: self._update_connectors())
        self._hud_cam_stack.currentChanged.connect(lambda *_a: self._update_connectors())
        body.addWidget(self._center_split, stretch=5)

        self._right_panel = self._build_right_panel()
        body.addWidget(self._right_panel, stretch=0)

        root.addLayout(body, stretch=1)
        root.addWidget(self._build_footer())

        # Quick-access drawer (floating overlay, built after central widget layout is done)
        self._quick_drawer = self._build_quick_drawer()
        self._ctrl_drawer = self._build_controls_drawer()
        self._warm_wake_state()
        self._update_autostart_btn(self._check_autostart())
        from memory.config_manager import get_brief_enabled as _gbe
        self._update_brief_btn(_gbe())

        self._log._ai_name_lc = self._assistant_name.lower()

        # One delivery point for notices: the policy decides whether a notice may be shown now,
        # and anything held is released on this same clock. Before this, quiet hours were a rule
        # with nothing applying it (Ahmed, 31 Dec: a module with no path is not done).
        from core import desktop_notify
        from core.notifier import Notifier

        def _desktop(text: str) -> None:
            result = desktop_notify.show(text)
            if not result["shown"]:
                # Raising is how the notifier learns the channel failed, and it records the reason
                # instead of claiming the notice went out.
                raise desktop_notify.Unavailable(result["reason"])

        self._notifier = Notifier({"in_app": self._log.append_log, "desktop": _desktop})

        self._clock_tmr = QTimer(self)
        self._clock_tmr.timeout.connect(self._tick_clock)
        self._clock_tmr.start(1000)
        self._tick_clock()

        # Metric update timer
        self._metric_tmr = QTimer(self)
        self._metric_tmr.timeout.connect(self._update_metrics)
        self._metric_tmr.start(2000)
        self._update_metrics()

        # Mark 58: the open apps, every 3 s, looked up on a worker thread and
        # handed back by signal.
        self._apps_sig.connect(self._show_apps)
        self._apps_busy = False
        self._apps_tmr = QTimer(self)
        self._apps_tmr.timeout.connect(self._poll_apps)
        if _OS == "Windows":
            self._apps_tmr.start(3000)
            QTimer.singleShot(1500, self._poll_apps)

        self._log_sig.connect(self._log.append_log)
        self._state_sig.connect(self._apply_state)
        self._viseme_push_sig.connect(
            self._push_visemes_on_ui_thread, Qt.ConnectionType.QueuedConnection
        )
        self._viseme_clear_sig.connect(
            self._clear_visemes_on_ui_thread, Qt.ConnectionType.QueuedConnection
        )
        self._content_sig.connect(self._show_content)
        self._results_sig.connect(self._show_results_on_ui_thread)
        self._runtime_failure_sig.connect(self._show_runtime_failure)
        self._close_requested_sig.connect(self._request_runtime_close)
        self._codejob_sig.connect(self._show_code_job)
        self._reconfig_sig.connect(self._show_setup)
        self._camera_sig.connect(self._show_camera_frame)
        self._confirm_sig.connect(self._show_confirm_banner)
        self._confirm_hide_sig.connect(self._hide_confirm_banner)
        self._permission_sig.connect(self._show_permission_banner)
        self._permission_hide_sig.connect(self._hide_permission_banner)
        self._resource_permission_sig.connect(self._show_resource_permission_banner)
        self._resource_permission_hide_sig.connect(self._hide_resource_permission_banner)
        self._cam_stream_sig.connect(self._on_cam_stream)
        self._cam_frame_sig.connect(self._on_cam_frame)
        self._wake_btns_sig.connect(self._refresh_wake_btns)
        self._video_open_sig.connect(self._on_video_open)
        self._image_open_sig.connect(self._on_image_open)
        self._video_close_sig.connect(self._on_video_close)
        self._video_mute_sig.connect(self._on_video_mute)
        self._video_seek_sig.connect(self._on_video_seek)
        self._video_pause_sig.connect(self._on_video_pause)
        self._clipboard_sig.connect(self._show_clipboard_panel)
        self._wake_dl_sig.connect(self._on_wake_install_done)
        self._quiz_sig.connect(self._show_quiz)
        self._quiz_hide_sig.connect(self._hide_quiz)
        self._review_sig.connect(self._show_review)
        self._cam_stop = threading.Event()

        # Camera preview overlay (child of central widget, positioned in resizeEvent)
        self._cam_preview = _CameraPreview(self.centralWidget())

        # Clipboard panel (child of central widget, bottom-center)
        self._clipboard_panel = ClipboardPanel(self.centralWidget())
        self._clipboard_panel.action_requested.connect(self._on_clipboard_action)
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        # What covers the window while a plugin holds the input lock
        # (core/inputlock) - Face Lock until it has seen the owner.
        from gui.lock_screen import LockScreen
        self._lock_screen = LockScreen(self.centralWidget())

        # Adult Fantasy Mode: a neutral cover and a guard that lock the mode when
        # this window leaves the foreground or closes. Both stay inert until the
        # mode is activated, so Normal Mode is untouched.
        from gui.adult_mode_lock import AdultModeCover, AdultModeLockGuard
        self._adult_mode_cover = AdultModeCover(self.centralWidget())
        self._adult_mode_guard = AdultModeLockGuard(self, self._adult_mode_cover)
        self._adult_mode_guard.attach()

        self._overlay: SetupOverlay | None = None
        self._ready = self._check_config()
        if not self._ready:
            self._show_setup()

        sc_mute = QShortcut(QKeySequence("F4"), self)
        sc_mute.activated.connect(self._toggle_mute)
        sc_full = QShortcut(QKeySequence("F11"), self)
        sc_full.activated.connect(self._toggle_fullscreen)
        sc_intr = QShortcut(QKeySequence("Escape"), self)
        sc_intr.activated.connect(self._do_interrupt)

        # Mark 58: the start-up build, and the lines from the panels to the core.
        self._appearance_overlay = None
        LOOK.on_change(lambda _k: self._on_look_changed(_k))
        QTimer.singleShot(0, self._update_connectors)
        QTimer.singleShot(250, self._start_boot)
        QTimer.singleShot(700, self._load_saved_full_body_avatar)

    def _show_camera_frame(self, img_bytes: bytes):
        """Slot — display camera preview overlay (main thread)."""
        self._cam_preview.show_frame(img_bytes)
        cw = self.centralWidget()
        pw = _CameraPreview._W
        ph = self._cam_preview.height()
        self._cam_preview.setGeometry(
            cw.width() - self._right_panel.width() - pw - 22,
            cw.height() - ph - 28,
            pw, ph,
        )

    # --- Live camera stream in HUD area ------------------------------------
    def _on_cam_stream(self, start: bool) -> None:
        if start:
            self._hud_cam_stack.setCurrentIndex(1)
        else:
            self._hud_cam_stack.setCurrentWidget(self._avatar_hud_widget or self.hud)
            self._cam_live_lbl.clear()

    def _on_cam_frame(self, data: bytes) -> None:
        px = QPixmap()
        px.loadFromData(data)
        if not px.isNull():
            w, h = self._cam_live_lbl.width(), self._cam_live_lbl.height()
            if w > 1 and h > 1:
                self._cam_live_lbl.setPixmap(
                    px.scaled(w, h,
                              Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
                )

    def start_camera_stream(self) -> None:
        self._cam_stop.clear()
        self._cam_stream_sig.emit(True)
        t = threading.Thread(target=self._cam_loop, daemon=True, name="cam-stream")
        t.start()

    def _cam_loop(self) -> None:
        try:
            import cv2
            # Reuse camera index detected by screen_processor (cached in api_keys.json)
            cam_idx = 0
            try:
                import json as _j
                cfg = _j.loads((CONFIG_DIR / "api_keys.json").read_text())
                cam_idx = int(cfg.get("camera_index", 0))
            except Exception:
                pass
            try:
                backend = cv2.CAP_DSHOW if _OS == "Windows" else cv2.CAP_ANY
            except AttributeError:
                backend = 0
            cap = cv2.VideoCapture(cam_idx, backend)
            if not cap.isOpened():
                cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                return
            # warm-up frames
            for _ in range(5):
                cap.read()
            while not self._cam_stop.wait(0.033) and cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                    self._cam_frame_sig.emit(buf.tobytes())
            cap.release()
        except Exception as e:
            print(f"[Camera] Stream error: {e}")
        finally:
            self._cam_stream_sig.emit(False)

    def stop_camera_stream(self) -> None:
        self._cam_stop.set()

    # --- Video in the HUD area ---------------------------------------------
    #
    # Everything below runs on the Qt thread. Plugins and the assistant reach it
    # through the signals above, the same way every other panel is driven, so a
    # background thread never touches a widget.
    def _on_video_open(self, source: str, title: str, muted: bool,
                       audio_source: str = "") -> None:
        if not HAVE_VIDEO or not self._video_player:
            self._log.append_log("SYS: Video playback is not available in this Qt "
                           "install.")
            return
        # A video and the live camera cannot share the centre of the HUD.
        self._cam_stop.set()

        # A video's title is in its own language; left as written (see _show_content).
        self._video_title.setText(f"▶  {(title[:44] if title else 'VIDEO')}")
        self._video_split = bool(audio_source)
        self._video_kind = "video"
        self._video_pos_ms = self._video_dur_ms = 0
        self._video_paused = False
        # A picture may be on the surface; the two share it and only one can
        # be visible.
        self._image_item.setVisible(False)
        self._image_item.setPixmap(QPixmap())
        if self._video_item is not None:
            self._video_item.setVisible(True)
        self._video_mute_btn.setVisible(True)
        self._set_video_muted(bool(muted))

        url = (QUrl.fromLocalFile(source) if Path(source).exists()
               else QUrl(source))
        self._video_player.setSource(url)
        if self._video_split:
            self._video_sound.setSource(QUrl(audio_source))
        self._hud_cam_stack.setCurrentIndex(2)
        self._video_on = True
        # Re-run now that the video counts as playing: _set_video_muted ran
        # before this line and saw no video, so its mic check was a no-op.
        self._sync_mic_for_video()
        self._video_player.play()
        if self._video_split:
            self._video_sound.play()
            self._video_sync.start()

    def _on_image_open(self, path: str, title: str) -> None:
        """Put a still picture where the avatar sits.

        It shares the video's surface rather than adding a fourth page to the
        stack, for the reason the video shared the camera's: something takes
        the centre of the HUD for a while and then gives it back, and one
        mechanism for that cannot contradict itself. The close button, the
        stop command and the camera interlock all work on a picture already,
        because they were never about video.
        """
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self._log.append_log(
                f"SYS: '{Path(path).name}' could not be shown — this Qt build "
                f"does not read that image format."
            )
            return

        self._cam_stop.set()            # the camera cannot share the centre
        if self._video_sync:
            self._video_sync.stop()
        for p in (self._video_player, self._video_sound):
            if p:
                p.stop()
                p.setSource(QUrl())
        self._video_split = False
        self._video_kind = "image"
        # Silence first: a video whose sound was on has the microphone closed,
        # and the picture replacing it must hand the microphone back.
        self._set_video_muted(True)
        self._video_mute_btn.setVisible(False)

        if self._video_item is not None:
            self._video_item.setVisible(False)
        self._image_item.setPixmap(pixmap)
        self._image_item.setVisible(True)
        self._video_title.setText(f"◧  {(title[:44] if title else 'PICTURE')}")
        self._hud_cam_stack.setCurrentIndex(2)
        self._video_on = True
        self._sync_mic_for_video()
        self._fit_video()

    def _fit_video(self, *_a) -> None:
        """Size whatever is on the surface to the panel, keeping its shape."""
        if not self._video_widget:
            return
        try:
            showing_image = self._image_item.isVisible()
            item = self._image_item if showing_image else self._video_item
            if item is None:
                return
            native = (QSizeF(self._image_item.pixmap().size()) if showing_image
                      else self._video_item.nativeSize())
            if native.isEmpty():
                return
            view = self._video_widget.viewport().size()
            scale = min(view.width() / native.width(),
                        view.height() / native.height())
            if showing_image:
                # A pixmap item has no setSize, so it is scaled instead — and
                # capped, because a thumbnail blown up to fill the panel looks
                # broken rather than large.
                item.setScale(min(scale, 2.0))
            else:
                item.setSize(QSizeF(native.width() * scale,
                                    native.height() * scale))
            self._video_scene.setSceneRect(item.sceneBoundingRect())
            self._video_widget.centerOn(item)
        except Exception:
            pass

    def _on_video_close(self) -> None:
        if self._video_sync:
            self._video_sync.stop()
        for p in (self._video_player, self._video_sound):
            if p:
                p.stop()
                p.setSource(QUrl())
        self._video_split = False
        self._video_on = False
        self._video_kind = ""
        self._image_item.setVisible(False)
        self._image_item.setPixmap(QPixmap())   # a full-resolution photo is MB
        if self._video_item is not None:
            self._video_item.setVisible(True)
        self._video_mute_btn.setVisible(True)
        self._hud_cam_stack.setCurrentWidget(self._avatar_hud_widget or self.hud)
        self._sync_mic_for_video()      # gives the microphone back

    def _set_video_muted(self, muted: bool) -> None:
        """Silence whichever output is carrying the sound for this video."""
        muted = bool(muted)
        if self._video_audio:
            # When the sound is a separate stream this player has none, but
            # muting it too costs nothing and keeps the two paths identical.
            self._video_audio.setMuted(muted)
        if self._video_sound_out:
            self._video_sound_out.setMuted(muted)
        self._sync_video_mute_btn()
        self._sync_mic_for_video()

    def _on_video_mute(self, muted: bool) -> None:
        self._set_video_muted(muted)

    def _sync_mic_for_video(self) -> None:
        """Close the microphone while the video is making sound.

        JARVIS subtracts its OWN output from the microphone — that is what
        core/echo.py does — but a video plays through a different output
        entirely, so the guard has never heard of it and the assistant answers
        the film. There is no arrangement in which an open microphone and a
        loudspeaker in the same room do not do that.

        So the microphone closes for exactly as long as the sound is on, and
        opens again by itself the moment it goes off or the video is closed.
        Only if JARVIS closed it: a microphone the user muted themselves stays
        muted, and pressing the mute key during a video hands the decision back
        to them for good.
        """
        sound_on = bool(self._video_on and self._video_sound_out
                        and not self._video_sound_out.isMuted())
        if sound_on and not self._muted:
            self._video_auto_muted = True
            self._set_muted(True, "The video's sound is on — silence it, close "
                                  "it, or press F4 to talk. Typing still works.")
        elif not sound_on and self._video_auto_muted:
            self._video_auto_muted = False
            self._set_muted(False, "The video is quiet again.")

    def _sync_video_sound(self) -> None:
        """Keep the separate soundtrack in step with the picture.

        Two players started at the same moment do not stay together: they buffer
        independently, and measured on a real stream they were about half a
        second apart after nine seconds. So the sound is nudged back to the
        picture whenever it drifts far enough to hear — and only then, because
        correcting a smaller gap is itself audible.
        """
        if not (self._video_split and self._video_sound and self._video_player):
            return
        try:
            if self._video_player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                return
            drift = self._video_sound.position() - self._video_player.position()
            if abs(drift) > 300:
                self._video_sound.setPosition(self._video_player.position())
        except Exception:
            pass

    def _sync_video_mute_btn(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        muted = bool(out and out.isMuted())
        self._video_mute_btn.setText("🔇  SOUND OFF" if muted else "🔊  SOUND ON")
        self._video_mute_btn.setAccessibleDescription(
            "Video sound is muted. Activate to turn it on."
            if muted else "Video sound is on. Activate to mute it."
        )

    def _toggle_video_mute(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        if out:
            self._set_video_muted(not out.isMuted())

    def _on_video_error(self, *_a) -> None:
        err = ""
        try:
            err = self._video_player.errorString()
        except Exception:
            pass
        self._log.append_log(f"SYS: The video could not be played{(' — ' + err) if err else ''}.")
        self._on_video_close()

    def stop_video(self) -> None:
        self._video_close_sig.emit()

    def video_is_playing(self) -> bool:
        return bool(self._video_on)

    # ── position and pause, asked for by voice ───────────────────────────────
    # "Skip ahead 30 seconds", "go to 1:20", "pause it": the player knows exactly
    # where it is, so these are exact — unlike a seek sent as arrow keys to some
    # other application.

    def _on_video_position(self, ms: int) -> None:
        self._video_pos_ms = int(ms)

    def _on_video_duration(self, ms: int) -> None:
        self._video_dur_ms = int(ms)

    def _on_video_playback(self, state) -> None:
        self._video_paused = state == QMediaPlayer.PlaybackState.PausedState

    def _on_video_seek(self, seconds: float, relative: bool) -> None:
        p = self._video_player
        if not (HAVE_VIDEO and p and self._video_on and getattr(self, "_video_kind", "") == "video"):
            return
        target = p.position() + seconds * 1000 if relative else seconds * 1000
        duration = p.duration()
        if duration > 0:
            target = min(target, max(0, duration - 500))
        target = int(max(0, target))
        p.setPosition(target)
        if self._video_split and self._video_sound:
            self._video_sound.setPosition(target)
        self._video_pos_ms = target

    def _on_video_pause(self, paused: bool) -> None:
        if not (HAVE_VIDEO and self._video_player and self._video_on
                and getattr(self, "_video_kind", "") == "video"):
            return
        players = [self._video_player] + ([self._video_sound] if self._video_split and self._video_sound else [])
        for player in players:
            player.pause() if paused else player.play()
        if self._video_split and self._video_sync:
            if paused:
                self._video_sync.stop()
            else:
                self._video_sync.start()

    def video_state(self) -> dict:
        """What is on the display: kind ('video' | 'image' | ''), position and
        duration in seconds, paused. Safe to read from any thread."""
        kind = getattr(self, "_video_kind", "") if self._video_on else ""
        return {"kind": kind,
                "position": getattr(self, "_video_pos_ms", 0) / 1000.0,
                "duration": getattr(self, "_video_dur_ms", 0) / 1000.0,
                "paused": bool(getattr(self, "_video_paused", False))}

    # ------------------------------------------------------------------
    # BATMAN shield icon — rendered with Pillow
    # ------------------------------------------------------------------
    # BATMAN shield icon — rendered at high resolution for desktop shells
    # ------------------------------------------------------------------
    @staticmethod
    def _build_batman_icon(out_path: Path) -> bool:
        """Render the BATMAN bat-shield mark as a crisp multi-resolution ICO."""
        try:
            import PIL.Image
            import PIL.ImageDraw
            import PIL.ImageFilter
        except ImportError:
            return False

        CYAN = (0, 212, 255)
        WHITE = (220, 248, 255)
        DARK = (0, 6, 10)
        DIM = (0, 75, 105)

        def _render(sz: int) -> PIL.Image.Image:
            side = sz * 4
            cx = cy = side // 2
            img = PIL.Image.new("RGBA", (side, side), (0, 0, 0, 0))
            glow = PIL.Image.new("RGBA", (side, side), (0, 0, 0, 0))
            gd = PIL.ImageDraw.Draw(glow)
            gd.ellipse((side * .08, side * .08, side * .92, side * .92), fill=(*CYAN, 85))
            glow = glow.filter(PIL.ImageFilter.GaussianBlur(max(2, side // 18)))
            img = PIL.Image.alpha_composite(img, glow)
            d = PIL.ImageDraw.Draw(img)
            shield = [(cx, int(side*.055)), (int(side*.86), int(side*.25)), (int(side*.81), int(side*.64)), (cx, int(side*.95)), (int(side*.19), int(side*.64)), (int(side*.14), int(side*.25))]
            d.polygon(shield, fill=(*DARK, 255))
            d.line(shield + [shield[0]], fill=(*CYAN, 255), width=max(2, side // 42), joint="curve")
            inset = [(cx, int(side*.13)), (int(side*.77), int(side*.29)), (int(side*.73), int(side*.60)), (cx, int(side*.86)), (int(side*.27), int(side*.60)), (int(side*.23), int(side*.29))]
            d.line(inset + [inset[0]], fill=(*DIM, 220), width=max(1, side // 90), joint="curve")
            bat = [(int(side*.22), int(side*.40)), (int(side*.36), int(side*.37)), (int(side*.44), int(side*.44)), (cx, int(side*.34)), (int(side*.56), int(side*.44)), (int(side*.64), int(side*.37)), (int(side*.78), int(side*.40)), (int(side*.68), int(side*.56)), (int(side*.75), int(side*.64)), (int(side*.60), int(side*.61)), (cx, int(side*.77)), (int(side*.40), int(side*.61)), (int(side*.25), int(side*.64)), (int(side*.32), int(side*.56))]
            d.polygon(bat, fill=(*WHITE, 255))
            return img.resize((sz, sz), PIL.Image.LANCZOS)

        try:
            sizes = [256, 128, 64, 48, 32, 16]
            frames = [_render(size) for size in sizes]
            out_path.parent.mkdir(parents=True, exist_ok=True)
            frames[0].save(out_path, format="ICO", append_images=frames[1:], sizes=[(size, size) for size in sizes])
            return out_path.is_file() and out_path.stat().st_size > 0
        except Exception as exc:
            print(f"[BATMAN] desktop icon generation failed: {exc}")
            return False
    @staticmethod
    def _create_lnk_windows(lnk: str, target: str, args: str,
                             work_dir: str, icon_loc: str) -> None:
        """
        Create a Windows .lnk shortcut WITHOUT launching PowerShell or cmd.
        Tries win32com (pywin32) first; falls back to wscript.exe + VBScript.
        wscript.exe is a GUI-mode host — it never opens a console window.
        """
        # ── Option 1: pywin32 (pure Python COM, zero subprocess) ──────────
        try:
            from win32com.client import Dispatch   # type: ignore
            sh = Dispatch("WScript.Shell")
            sc = sh.CreateShortCut(lnk)
            sc.TargetPath       = target
            sc.Arguments        = f'"{args}"'
            sc.WorkingDirectory = work_dir
            sc.Description      = "J.A.R.V.I.S AI Assistant"
            sc.IconLocation     = icon_loc
            sc.save()
            return
        except ImportError:
            pass

        # ── Option 2: wscript.exe + VBScript (always available on Windows,
        #    GUI-mode executable — never opens a console window) ────────────
        vbs = "\n".join([
            'Set ws = CreateObject("WScript.Shell")',
            f'Set sc = ws.CreateShortcut("{lnk}")',
            f'sc.TargetPath = "{target}"',
            f'sc.Arguments = Chr(34) & "{args}" & Chr(34)',
            f'sc.WorkingDirectory = "{work_dir}"',
            'sc.Description = "J.A.R.V.I.S AI Assistant"',
            f'sc.IconLocation = "{icon_loc}"',
            'sc.Save',
        ])
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".vbs")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(vbs)
            proc = subprocess.Popen(
                ["wscript.exe", "/nologo", tmp],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
            )
            proc.wait(timeout=10)
        finally:
            try:
                os.unlink(tmp)
            except Exception:
                pass

    @staticmethod
    def _get_desktop_dir() -> Path:
        """
        Resolve the user's REAL desktop directory instead of assuming
        ~/Desktop, which breaks when:
          • OneDrive "Known Folder Move" relocates the desktop
            (C:/Users/x/OneDrive/Desktop) — very common on Win 10/11;
          • the XDG desktop is localized on Linux (~/Masaüstü,
            ~/Schreibtisch, ~/Bureau, …).
        Falls back to ~/Desktop only as a last resort.
        """
        home = Path.home()
        _os = platform.system()

        if _os == "Windows":
            # ── 1) SHGetKnownFolderPath(FOLDERID_Desktop) — the canonical
            #       answer; follows OneDrive redirection. No dependencies. ──
            try:
                import ctypes
                from ctypes import wintypes

                class _GUID(ctypes.Structure):
                    _fields_ = [("Data1", wintypes.DWORD),
                                ("Data2", wintypes.WORD),
                                ("Data3", wintypes.WORD),
                                ("Data4", ctypes.c_ubyte * 8)]

                # FOLDERID_Desktop {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
                fid = _GUID(0xB4BFCC3A, 0xDB2C, 0x424C,
                            (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9,
                                                 0x9A, 0x87, 0xC6, 0x41))
                buf = ctypes.c_wchar_p()
                if ctypes.windll.shell32.SHGetKnownFolderPath(
                        ctypes.byref(fid), 0, None, ctypes.byref(buf)) == 0:
                    p = Path(buf.value)
                    ctypes.windll.ole32.CoTaskMemFree(buf)
                    if p.is_dir():
                        return p
            except Exception:
                pass

            # ── 2) Registry: User Shell Folders (may contain %VARS%) ──────
            try:
                import winreg
                with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion"
                        r"\Explorer\User Shell Folders") as key:
                    val, _t = winreg.QueryValueEx(key, "Desktop")
                p = Path(os.path.expandvars(val))
                if p.is_dir():
                    return p
            except Exception:
                pass

        elif _os == "Linux":
            # ── xdg-user-dir honours localized names (~/Masaüstü, …) ──────
            try:
                out = subprocess.run(["xdg-user-dir", "DESKTOP"],
                                     capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
                p = Path(out.stdout.strip())
                if out.stdout.strip() and p != home and p.is_dir():
                    return p
            except Exception:
                pass
            try:
                cfg = home / ".config" / "user-dirs.dirs"
                for line in cfg.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("XDG_DESKTOP_DIR"):
                        val = line.split("=", 1)[1].strip().strip('"')
                        p = Path(val.replace("$HOME", str(home)))
                        if p != home and p.is_dir():
                            return p
            except Exception:
                pass

        # macOS: ~/Desktop is always the real path (localization is
        # display-only). Everything else lands here as a last resort.
        return home / "Desktop"

    def _create_desktop_shortcut(self):
        """
        Create a desktop shortcut on Windows / macOS / Linux.
        Never opens a terminal, console, or PowerShell window on any platform.
        """
        import stat as _stat
        script  = Path(__file__).resolve().parent.parent / "main.py"
        python  = Path(sys.executable)
        desktop = self._get_desktop_dir()

        # BATMAN shield icon (.ico — also exported as .png for Linux/macOS).
        ico_path = Path(__file__).resolve().parent.parent / "config" / "batman.ico"
        if not ico_path.exists():
            self._build_batman_icon(ico_path)

        try:
            _os = platform.system()

            # ── Windows ───────────────────────────────────────────────────────
            if _os == "Windows":
                pythonw  = python.parent / "pythonw.exe"
                target   = str(pythonw if pythonw.exists() else python)
                lnk      = str(desktop / "BATMAN 1.0.lnk")
                icon_loc = str(ico_path) if ico_path.exists() else f"{target},0"
                self._create_lnk_windows(lnk, target, str(script),
                                         str(script.parent), icon_loc)

            # ── macOS — proper .app bundle (no Terminal window) ───────────────
            elif _os == "Darwin":
                app     = desktop / "BATMAN 1.0.app"
                mac_dir = app / "Contents" / "MacOS"
                res_dir = app / "Contents" / "Resources"
                mac_dir.mkdir(parents=True, exist_ok=True)
                res_dir.mkdir(exist_ok=True)

                # Launcher executable (bash — runs as background process,
                # macOS does NOT open Terminal for executables inside .app bundles)
                launcher = mac_dir / "BATMAN"
                launcher.write_text(
                    "#!/usr/bin/env bash\n"
                    f'cd "{script.parent}"\n'
                    f'exec "{python}" "{script}"\n'
                )
                launcher.chmod(launcher.stat().st_mode
                               | _stat.S_IEXEC | _stat.S_IXGRP | _stat.S_IXOTH)

                # Minimal Info.plist (required for .app recognition)
                (app / "Contents" / "Info.plist").write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0"><dict>\n'
                    '  <key>CFBundleExecutable</key><string>BATMAN</string>\n'
                    '  <key>CFBundleIdentifier</key>'
                    '<string>com.batman.personal-ai</string>\n'
                    '  <key>CFBundleName</key><string>BATMAN 1.0</string>\n'
                    '  <key>CFBundlePackageType</key><string>APPL</string>\n'
                    '  <key>CFBundleVersion</key><string>1.0</string>\n'
                    '</dict></plist>\n'
                )

                # Optional: copy icon as .icns (skip silently if Pillow is missing)
                try:
                    import PIL.Image
                    icns = res_dir / "AppIcon.icns"
                    PIL.Image.open(ico_path).save(icns, format="ICNS")
                    # Inject icon reference into plist
                    plist = app / "Contents" / "Info.plist"
                    txt = plist.read_text()
                    plist.write_text(
                        txt.replace(
                            '</dict></plist>',
                            '  <key>CFBundleIconFile</key>'
                            '<string>AppIcon</string>\n</dict></plist>\n',
                        )
                    )
                except Exception:
                    pass  # icon is optional

            # ── Linux — .desktop file (Terminal=false, no console) ────────────
            else:
                # Export .ico → .png for better desktop integration
                png_path = ico_path.with_suffix(".png")
                if not png_path.exists() and ico_path.exists():
                    try:
                        import PIL.Image
                        PIL.Image.open(ico_path).resize(
                            (256, 256), PIL.Image.LANCZOS
                        ).save(png_path, format="PNG")
                    except Exception:
                        png_path = ico_path  # fallback to .ico

                icon_line = f"Icon={png_path}\n" if png_path.exists() else ""
                desk = desktop / "BATMAN 1.0.desktop"
                desk.write_text(
                    "[Desktop Entry]\n"
                    "Name=BATMAN 1.0\n"
                    f"Exec={python} {script}\n"
                    f"Path={script.parent}\n"
                    "Type=Application\n"
                    "Terminal=false\n"
                    "Categories=Utility;\n"
                    + icon_line
                )
                desk.chmod(desk.stat().st_mode | 0o755)

            self._log.append_log("SYS: Desktop shortcut created.")
        except Exception as e:
            self._log.append_log(f"ERR: Shortcut failed — {e}")

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._apply_header_density()
        self._fit_side_columns()
        cw = self.centralWidget()
        for ov in self._popups():
            if ov.isVisible():
                self._fit_popup(ov)
        # Camera preview — bottom-right corner of the center/HUD area
        pw = _CameraPreview._W
        ph = self._cam_preview.height() or _CameraPreview._H
        self._cam_preview.setGeometry(
            cw.width() - self._right_panel.width() - pw - 22,
            cw.height() - ph - 28,
            pw, ph,
        )
        # Clipboard panel — bottom-center
        if hasattr(self, '_clipboard_panel') and self._clipboard_panel.isVisible():
            self._position_clipboard_panel()
        # Quick drawer — reposition if open
        if hasattr(self, '_quick_drawer') and self._quick_drawer.isVisible():
            self._position_quick_drawer()
        if hasattr(self, '_ctrl_drawer') and self._ctrl_drawer.isVisible():
            self._position_ctrl_drawer()
        self._fit_video()
        QTimer.singleShot(0, self._update_connectors)

    def _update_metrics(self):
        snap = _metrics.snapshot()

        cpu, mem = snap["cpu"], snap["mem"]
        self._g_cpu.set_value(cpu, f"{cpu:.0f}%")
        self._g_mem.set_value(mem, f"{mem:.0f}%")

        gpu = snap["gpu"]
        if gpu >= 0:
            self._g_gpu.set_value(gpu, f"{gpu:.0f}%")
        else:
            self._g_gpu.set_value(0, "N/A")

        tmp = snap["tmp"]
        self._row_temp.set_value(f"{tmp:.0f} °C" if tmp >= 0 else "N/A")

        # The disk the system runs from: amber from 85 %, where a full disk
        # starts to slow the computer down.
        if hasattr(self, "_g_disk"):
            try:
                root = os.environ.get("SystemDrive", "C:") + "\\" if _OS == "Windows" else "/"
                du = psutil.disk_usage(root)
                self._g_disk.set_value(du.percent, f"{du.percent:.0f}%")
            except Exception:
                self._g_disk.set_value(0, "N/A")

        # NET in MB/s: the graph scales itself, the panel header carries the figure
        net = snap["net"]
        self._net_spark.push(net)
        rate = f"{net * 1024:.0f} KB/s" if net < 1.0 else f"{net:.1f} MB/s"
        self._net_panel.set_code(rate)
        self._row_net.set_value(rate)
        # The centre core carries the same readings on its own arcs.
        try:
            self.hud.set_readouts(cpu, mem, rate)
        except Exception:
            pass

        try:
            elapsed = time.time() - psutil.boot_time()
            h = int(elapsed // 3600)
            m = int((elapsed % 3600) // 60)
            self._row_uptime.set_value(f"{h:02d}:{m:02d}", "GREEN")
        except Exception:
            self._row_uptime.set_value("--:--", "GREEN")

        try:
            self._row_proc.set_value(str(len(psutil.pids())))
        except Exception:
            self._row_proc.set_value("--")
        self._update_connectors()

    def _build_header(self) -> QWidget:
        w = HeaderBar()
        w.setFixedHeight(58)
        self._header = w
        lay = QHBoxLayout(w)
        lay.setContentsMargins(14, 6, 14, 8)
        lay.setSpacing(10)
        lay.addWidget(BatmanEmblem())

        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        # BATMAN is the product identity; the selected profile is the assistant
        # identity. Keep both visible without letting a JARVIS profile rename
        # the application itself.
        display = self._assistant_name.upper()
        self._title_lbl = QLabel("BATMAN")
        self._title_lbl.setObjectName("batmanProductBrand")
        self._title_lbl.setFont(px_font(19, QFont.Weight.Bold, spacing=3.5))
        self._title_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        self._title_lbl.setToolTip("BATMAN — Personal AI System")
        name_col.addWidget(self._title_lbl)
        self._sub_lbl = QLabel(f"{display}  ·  PERSONAL AI SYSTEM")
        self._sub_lbl.setFont(px_font(9, QFont.Weight.DemiBold, spacing=2.2))
        self._sub_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        name_col.addWidget(self._sub_lbl)
        lay.addLayout(name_col)
        from core.active_profile import get_active_profile, select_profile
        from core.assistant_profiles import initialize_profiles
        self._profile_selector = QComboBox(w)
        self._profile_selector.setObjectName("batmanProfileSelector")
        self._profile_selector.setAccessibleName("Assistant for next startup")
        self._profile_selector.setAccessibleDescription(
            "Choose the assistant profile used after BATMAN restarts. Each profile has separate memory."
        )
        self._profile_selector.setToolTip(
            "Select assistant for next launch. Restart BATMAN to apply. "
            "Each assistant has a separate conversation memory."
        )
        self._profile_selector.setMinimumWidth(100)
        self._profile_selector.setMaximumWidth(160)
        for profile in initialize_profiles().values():
            self._profile_selector.addItem(profile.display_name, profile.id)
        selected = get_active_profile().id
        self._profile_selector.setCurrentIndex(self._profile_selector.findData(selected))
        self._profile_selector.currentIndexChanged.connect(self._select_next_profile)
        self._profile_selector.currentIndexChanged.connect(self._sync_profile_remove_button)
        lay.addWidget(self._profile_selector)
        self._add_profile_btn = QPushButton("+", w)
        self._add_profile_btn.setObjectName("createAssistantProfileButton")
        self._add_profile_btn.setAccessibleName("Create custom assistant profile")
        self._add_profile_btn.setToolTip("Create a custom assistant with its own persona and memory")
        self._add_profile_btn.setFixedSize(28, 28)
        self._add_profile_btn.setFont(px_font(14, QFont.Weight.Bold))
        self._add_profile_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_profile_btn.setStyleSheet(btn_css("off"))
        self._add_profile_btn.clicked.connect(self._open_create_profile)
        lay.addWidget(self._add_profile_btn)
        self._remove_profile_btn = QPushButton("−", w)
        self._remove_profile_btn.setObjectName("removeAssistantProfileButton")
        self._remove_profile_btn.setAccessibleName("Remove selected custom assistant profile")
        self._remove_profile_btn.setToolTip(
            "Remove a custom assistant after its conversations, tasks, backups and avatar are reviewed"
        )
        self._remove_profile_btn.setFixedSize(28, 28)
        self._remove_profile_btn.setFont(px_font(14, QFont.Weight.Bold))
        self._remove_profile_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._remove_profile_btn.setStyleSheet(btn_css("off"))
        self._remove_profile_btn.clicked.connect(self._remove_assistant_profile)
        lay.addWidget(self._remove_profile_btn)
        self._removal_review_btn = QPushButton("REVIEW", w)
        self._removal_review_btn.setObjectName("profileRemovalReviewButton")
        self._removal_review_btn.setAccessibleName("Review pending assistant profile removals")
        self._removal_review_btn.setAccessibleDescription(
            "Open a read-only review of interrupted profile-removal journals and retained quarantine data."
        )
        self._removal_review_btn.setToolTip("Read-only review of interrupted assistant removals")
        self._removal_review_btn.setFixedHeight(28)
        self._removal_review_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._removal_review_btn.setStyleSheet(btn_css("off"))
        self._removal_review_btn.clicked.connect(self._open_profile_removal_review)
        lay.addWidget(self._removal_review_btn)
        self._sync_profile_remove_button()
        profile_pending = self._profile_restart_pending()
        self._profile_pending = QLabel(
            "RESTART TO APPLY" if profile_pending else ""
        )
        self._profile_pending.setAccessibleName("Assistant restart status")
        self._profile_pending.setStyleSheet(f"color: {C.AMB}; background: transparent;")
        lay.addWidget(self._profile_pending)
        self._profile_apply_btn = QPushButton("APPLY & RESTART", w)
        self._profile_restart_enabled_sig.connect(self._profile_apply_btn.setEnabled)
        self._profile_apply_btn.setObjectName("applyAssistantProfileButton")
        self._profile_apply_btn.setAccessibleName("Apply selected assistant and restart BATMAN")
        self._profile_apply_btn.setAccessibleDescription(
            "Restart BATMAN with the selected assistant after explicit confirmation."
        )
        self._profile_apply_btn.setToolTip(
            "Gracefully stop the current session, then restart BATMAN with the selected assistant"
        )
        self._profile_apply_btn.setFixedHeight(26)
        self._profile_apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._profile_apply_btn.setStyleSheet(btn_css("on"))
        self._profile_apply_btn.clicked.connect(self._request_profile_restart)
        self._profile_apply_btn.setVisible(profile_pending)
        lay.addWidget(self._profile_apply_btn)
        self._refresh_profile_accessibility(profile_pending)
        agents_btn = QPushButton("ASSISTANT TASKS")
        self._tasks_button = agents_btn
        agents_btn.setObjectName("assistantTasksButton")
        agents_btn.setAccessibleName("Open assistant tasks")
        agents_btn.setAccessibleDescription(
            "Review delegated tasks, approval status, batches and task history."
        )
        agents_btn.setFixedHeight(28)
        agents_btn.setFont(px_font(8, QFont.Weight.DemiBold, spacing=1))
        agents_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        agents_btn.setStyleSheet(btn_css("off"))
        agents_btn.clicked.connect(self._open_agent_tasks)
        lay.addWidget(agents_btn)
        permission_btn = QPushButton("PERMISSIONS")
        self._permission_button = permission_btn
        permission_btn.setObjectName("permissionManagerButton")
        permission_btn.setAccessibleName("Open permissions manager")
        permission_btn.setAccessibleDescription(
            "Review and revoke assistant permissions and pending access requests."
        )
        permission_btn.setFixedHeight(28)
        permission_btn.setFont(px_font(8, QFont.Weight.DemiBold, spacing=1))
        permission_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        permission_btn.setStyleSheet(btn_css("off"))
        permission_btn.clicked.connect(self._open_permission_manager)
        lay.addWidget(permission_btn)
        resource_permission_btn = QPushButton("DEVICE ACCESS")
        self._resource_permission_button = resource_permission_btn
        resource_permission_btn.setObjectName("resourcePermissionManagerButton")
        resource_permission_btn.setAccessibleName("Manage operating system resource permissions")
        resource_permission_btn.setAccessibleDescription(
            "Review and revoke exact-resource file, folder, link and phone-app permissions. "
            "This is separate from assistant-to-assistant data-sharing permissions."
        )
        resource_permission_btn.setFixedHeight(28)
        resource_permission_btn.setFont(px_font(8, QFont.Weight.DemiBold, spacing=1))
        resource_permission_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        resource_permission_btn.setStyleSheet(btn_css("off"))
        resource_permission_btn.clicked.connect(self._open_resource_permission_manager)
        lay.addWidget(resource_permission_btn)
        self._sessions_button = QPushButton("CONVERSATIONS")
        self._sessions_button.setObjectName("assistantConversationsButton")
        self._sessions_button.setAccessibleName("Open independent assistant conversations")
        self._sessions_button.setAccessibleDescription(
            "Create, switch, end or delete separate conversations for each assistant profile."
        )
        self._sessions_button.setFixedHeight(28)
        self._sessions_button.setFont(px_font(8, QFont.Weight.DemiBold, spacing=1))
        self._sessions_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sessions_button.setStyleSheet(btn_css("off"))
        self._sessions_button.clicked.connect(self._open_assistant_conversations)
        lay.addWidget(self._sessions_button)
        self._adult_mode_button = QPushButton("ADULT MODE")
        self._adult_mode_button.setObjectName("adultModeStudioButton")
        self._adult_mode_button.setAccessibleName("Open Adult Fantasy Mode")
        self._adult_mode_button.setAccessibleDescription(
            "Open the adult mode's own studio. The button appears only after the mode is turned on."
        )
        self._adult_mode_button.setFixedHeight(28)
        self._adult_mode_button.setFont(px_font(8, QFont.Weight.DemiBold, spacing=1))
        self._adult_mode_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._adult_mode_button.setStyleSheet(btn_css("off"))
        self._adult_mode_button.clicked.connect(self._open_adult_mode_studio)
        self._adult_mode_button.setVisible(self._adult_mode_is_on())
        lay.addWidget(self._adult_mode_button)
        lay.addStretch()

        self._state_chip = StateChip()
        self._state_chip.setFixedSize(220, 34)
        lay.addWidget(self._state_chip)
        lay.addStretch()

        clock_col = QVBoxLayout()
        clock_col.setSpacing(0)
        self._clock_lbl = QLabel("00:00:00")
        self._clock_lbl.setFont(px_font(22, QFont.Weight.Light, mono=True, spacing=1))
        self._clock_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock_col.addWidget(self._clock_lbl)
        self._date_lbl = QLabel("")
        self._date_lbl.setFont(px_font(9, QFont.Weight.DemiBold, spacing=1.6))
        self._date_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        self._date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock_col.addWidget(self._date_lbl)
        lay.addLayout(clock_col)
        self._apply_header_density()
        return w

    def _apply_header_density(self):
        """Keep the product header usable down to the supported 820px width."""
        if not hasattr(self, "_header") or not hasattr(self, "_state_chip"):
            return
        width = self.width()
        compact = width < 1040
        tight = width < 900
        self._profile_selector.setMinimumWidth(92 if tight else 100)
        self._profile_selector.setMaximumWidth(118 if tight else (140 if compact else 160))
        self._state_chip.setFixedSize(156 if tight else (184 if compact else 220), 32 if compact else 34)
        self._tasks_button.setText("TASKS" if compact else "ASSISTANT TASKS")
        self._permission_button.setText("ACCESS" if compact else "PERMISSIONS")
        self._sessions_button.setText("CHATS" if compact else "CONVERSATIONS")
        pending = bool(self._profile_pending.text())
        self._profile_pending.setVisible(pending)
        if pending:
            self._profile_pending.setText("!" if tight else ("RESTART" if compact else "RESTART TO APPLY"))
        self._profile_apply_btn.setVisible(pending)
        self._profile_apply_btn.setText("APPLY" if compact else "APPLY & RESTART")
        self._date_lbl.setVisible(not tight)
        self._clock_lbl.setFont(px_font(18 if tight else (20 if compact else 22),
                                        QFont.Weight.Light, mono=True, spacing=1))

    def _refresh_profile_accessibility(self, pending: bool | None = None) -> None:
        """Keep profile selection and deferred-restart guidance synchronized."""
        if pending is None:
            pending = bool(self._profile_pending.text())
        selected_name = self._profile_selector.currentText().strip() or "selected assistant"
        self._profile_selector.setAccessibleDescription(
            f"{selected_name} is selected for the next startup. The running assistant and its conversation remain unchanged until BATMAN restarts."
        )
        if pending:
            self._profile_pending.setAccessibleDescription(
                f"{selected_name} is selected for the next startup. Restart BATMAN to apply this assistant."
            )
            apply_description = (
                f"Apply {selected_name} for the next session. BATMAN will gracefully stop and restart after explicit confirmation."
            )
        else:
            self._profile_pending.setAccessibleDescription(
                "No assistant change is waiting to be applied by restarting BATMAN."
            )
            apply_description = (
                f"No restart is currently required for {selected_name}."
            )
        if not self._profile_apply_btn.isEnabled():
            apply_description += " The restart transition is currently in progress."
        self._profile_apply_btn.setAccessibleDescription(apply_description)

    def _profile_restart_pending(self) -> bool:
        """Compare the complete persisted profile with this process's frozen snapshot."""
        from core.runtime_identity import profile_restart_pending
        try:
            return profile_restart_pending()
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            self._log.append_log(
                f"ERR: Could not verify pending assistant changes — {type(exc).__name__}"
            )
            return False

    def _refresh_profile_restart_state(self) -> bool:
        pending = self._profile_restart_pending()
        self._profile_pending.setText("RESTART TO APPLY" if pending else "")
        self._profile_apply_btn.setEnabled(True)
        self._refresh_profile_accessibility(pending)
        self._apply_header_density()
        return pending

    def _select_next_profile(self, index: int):
        key = self._profile_selector.itemData(index)
        if not key:
            return
        from core.active_profile import get_active_profile, select_profile
        try:
            selected = select_profile(key)
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            self._profile_selector.blockSignals(True)
            try:
                self._profile_selector.setCurrentIndex(
                    self._profile_selector.findData(get_active_profile().id))
            finally:
                self._profile_selector.blockSignals(False)
            self._refresh_profile_accessibility()
            self._log.append_log(f"ERR: Assistant selection failed — {exc}")
            return
        pending = self._refresh_profile_restart_state()
        self._log.append_log(
            f"SYS: {selected.display_name} selected for next launch. "
            "Current conversation identity unchanged; each assistant's memory remains separate."
            if pending else "SYS: Current assistant selected."
        )


    def _request_profile_restart(self):
        """Apply the persisted profile through a confirmed graceful process handoff."""
        if not self._profile_restart_pending():
            self._refresh_profile_restart_state()
            return
        answer = QMessageBox.question(
            self,
            "Apply assistant and restart?",
            "BATMAN will gracefully stop the current session and restart with the selected assistant. "
            "The current conversation will end; each assistant keeps its own memory. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        callback = getattr(self, "on_profile_restart", None)
        if not callable(callback):
            self._log.append_log("ERR: Profile restart is unavailable because the runtime controller is not ready.")
            return
        self._profile_apply_btn.setEnabled(False)
        self._refresh_profile_accessibility(True)
        try:
            accepted = callback()
        except Exception as exc:
            self._profile_apply_btn.setEnabled(True)
            self._refresh_profile_accessibility(True)
            self._log.append_log(f"ERR: Could not start profile restart — {type(exc).__name__}")
            return
        if accepted is False:
            self._profile_apply_btn.setEnabled(True)
            self._refresh_profile_accessibility(True)

    def _open_create_profile(self):
        from PyQt6.QtWidgets import QDialog, QMessageBox
        from core.profile_editor import create_profile
        from gui.overlays import CreateProfileDialog

        dialog = CreateProfileDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        profile_id, display_name, persona = dialog.values()
        persona_ref = dialog.persona_reference()
        try:
            profile = create_profile(profile_id, display_name, persona, persona_ref)
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "Assistant not created", str(exc))
            self._log.append_log(f"ERR: Custom assistant creation failed — {exc}")
            return
        self._profile_selector.addItem(profile.display_name, profile.id)
        self._profile_selector.setCurrentIndex(
            self._profile_selector.findData(profile.id)
        )
        self._log.append_log(
            f"SYS: Custom assistant {profile.display_name} created. "
            "Restart BATMAN to apply its identity, memory and voice."
        )

    def _sync_profile_remove_button(self, *_args):
        """Enable removal only for an inactive user-created assistant."""
        button = getattr(self, "_remove_profile_btn", None)
        selector = getattr(self, "_profile_selector", None)
        if button is None or selector is None:
            return
        try:
            from core.assistant_profiles import DEFAULTS
            from core.active_profile import get_active_profile
            from core.runtime_identity import runtime_profile
            builtins = {profile.id for profile in DEFAULTS}
            profile_id = selector.currentData()
            active_ids = {get_active_profile().id, runtime_profile().id}
            button.setEnabled(
                isinstance(profile_id, str)
                and profile_id not in builtins
                and profile_id not in active_ids
            )
        except Exception:
            button.setEnabled(False)

    def _open_profile_removal_review(self):
        """Show pending profile-removal journals in a review dialog with guarded, explicitly confirmed recovery."""
        from PyQt6.QtWidgets import (
            QAbstractItemView, QDialog, QDialogButtonBox, QHeaderView,
            QTableWidget, QTableWidgetItem, QPushButton,
        )
        from core.assistant_profiles import initialize_profiles
        from core.avatar_model_store import AvatarModelStore
        from core.paths import config_dir
        from core.profile_removal_status import list_pending_profile_removals, recovery_retry_preflight
        from core.profile_lifecycle import AssistantProfileLifecycle

        profiles = initialize_profiles()
        profiles_path = config_dir() / "batman_profiles.json"
        try:
            avatar_store = AvatarModelStore(allowed_profiles=profiles.keys())
            archive_store = getattr(self, "_assistant_archive_store", None)
            # The archive store is intentionally lazy during normal startup. Once
            # Conversations has initialized its registry/session store, initialize
            # the configured archive store here too; otherwise eligible rows stay
            # blocked by "not_initialized" evidence before confirmation can run.
            if (
                self._assistant_session_registry is not None
                and self._assistant_session_store is not None
            ):
                try:
                    archive_store = self._get_assistant_archive_store()
                except RuntimeError:
                    # Keep the inventory readable, but do not enable recovery.
                    archive_store = None
            inventory = list_pending_profile_removals(
                profiles_path, avatar_store.root, profiles.keys(),
                archive_store=archive_store,
            )
        except Exception as exc:
            QMessageBox.warning(
                self, "Removal review unavailable",
                "BATMAN could not safely inspect pending removal journals. "
                "No recovery or cleanup was attempted."
                + f"\n{type(exc).__name__}: {exc}",
            )
            return

        dialog = QDialog(self)
        dialog.setObjectName("profileRemovalReviewDialog")
        dialog.setWindowTitle("Assistant removal recovery review")
        dialog.setAccessibleName("Pending assistant profile removal review")
        dialog.setMinimumSize(1040, 440)
        layout = QVBoxLayout(dialog)
        explanation = QLabel(
            "It does not retry removal, restore profiles, delete files, or resolve journals. "
            "Recommended next steps are advisory and depend on the journal, quarantine, and "
            "this runtime's descriptor-safe cleanup capability. Archive matches confirm decoded "
            "schema and identity only, not cryptographic integrity."
        )
        explanation.setWordWrap(True)
        explanation.setAccessibleName("Recovery review and guarded action explanation")
        layout.addWidget(explanation)

        if inventory["scan_problem"]:
            scan_label = QLabel(
                "Journal directory could not be safely inspected: " + inventory["scan_problem"]
            )
            scan_label.setObjectName("profileRemovalReviewScanWarning")
            scan_label.setWordWrap(True)
            layout.addWidget(scan_label)

        items = inventory["items"]
        table = QTableWidget(len(items), 8, dialog)
        table.setObjectName("pendingProfileRemovalJournalTable")
        table.setHorizontalHeaderLabels([
            "Assistant", "Registry", "Journal state", "Journal IDs", "Archive evidence", "Quarantine", "Review status", "Recommended next step"
        ])
        table.setAccessibleName("Pending profile removal journal inventory")
        table.setAccessibleDescription(
            "Each row is a read-only journal record. Select a row to inspect its paths and validation status."
        )
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSortingEnabled(False)
        table.verticalHeader().setVisible(False)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        details = QLabel("Select a journal row to inspect its recorded paths and validation result.")
        details.setObjectName("profileRemovalReviewDetails")
        details.setWordWrap(True)
        details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        details.setAccessibleName("Selected removal journal details")
        for row, item in enumerate(items):
            assistant = item["display_name"] or item["profile_id"]
            evidence_status = item["archive_evidence_status"]
            if evidence_status == "not_initialized":
                evidence_summary = "Not inspected"
            elif evidence_status == "unreadable":
                evidence_summary = "Unreadable"
            else:
                evidence_summary = (
                    f"{item['archive_verified_count']} verified / "
                    f"{item['archive_missing_count']} missing / "
                    f"{item['archive_ambiguous_count']} ambiguous"
                )
            values = (
                f"{assistant} ({item['profile_id']})",
                "Present" if item["registry_present"] else "Absent",
                item["journal_state"] or "Unreadable",
                str(item["archived_conversation_count"]),
                evidence_summary,
                item["quarantine_status"],
                item["review_status"],
                item.get("recommended_action", "manual_review"),
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(row, column, cell)

        def show_details(row, _column):
            if not 0 <= row < len(items):
                return
            item = items[row]
            details.setText(
                f"Profile ID: {item['profile_id']}\n"
                f"Registry entry: {'present' if item['registry_present'] else 'absent'}\n"
                f"Journal: {item['journal_path']}\n"
                f"Journal state: {item['journal_state'] or 'unreadable'}\n"
                f"Archived conversation IDs recorded in journal: {item['archived_conversation_count']}\n"
                f"Journal review classification: {item['journal_review_status']}\n"
                f"Archive evidence status: {item['archive_evidence_status']}\n"
                f"Archive matches (schema/identity): {item['archive_verified_count']}\n"
                f"Missing archive records: {item['archive_missing_count']}\n"
                f"Ambiguous archive records: {item['archive_ambiguous_count']}\n"
                f"Archive evidence issue: {item['archive_evidence_problem'] or 'none detected'}\n"
                f"Quarantine path: {item['quarantine_path'] or 'not safely available'}\n"
                f"Quarantine status: {item['quarantine_status']}\n"
                f"Cleanup capability: {item.get('cleanup_capability', 'unknown')}\n"
                f"Recommended next step: {item.get('recommended_action', 'manual_review')}\n"
                f"Guidance: {item.get('recommended_action_detail', 'Manual review required.')}\n"
                f"Validation issue: {item['problem'] or 'none detected'}\n"
                f"Review classification: {item['review_status']}"
            )

        retry_button = QPushButton("Retry verified cleanup…", dialog)
        retry_button.setObjectName("profileRemovalRetryButton")
        retry_button.setAccessibleName("Retry verified profile-removal cleanup after confirmation")
        retry_button.setEnabled(False)
        retry_status = QLabel(
            "Select a journal row to see whether guarded recovery is available."
        )
        retry_status.setObjectName("profileRemovalRetryStatus")
        retry_status.setWordWrap(True)
        retry_status.setAccessibleName("Recovery retry availability")

        snapshot_keys = (
            "profile_id", "journal_path", "journal_fingerprint", "journal_state", "quarantine_path",
            "archive_verified_count", "archive_missing_count", "archive_ambiguous_count",
            "quarantine_status", "archive_evidence_status",
            "archived_conversation_count", "registry_present",
        )

        def selected_snapshot(item):
            return {key: item.get(key) for key in snapshot_keys}

        def update_retry_availability(row=None, _column=0):
            if row is None:
                row = table.currentRow()
            if not 0 <= row < len(items):
                retry_button.setEnabled(False)
                retry_status.setText("Select a journal row to inspect recovery eligibility.")
                return
            if self._assistant_session_registry is None or self._assistant_session_store is None:
                retry_button.setEnabled(False)
                retry_status.setText(
                    "Open Conversations first to initialize the session and recovery stores. "
                    "Then reopen this review."
                )
                return
            item = items[row]
            if item.get("archive_evidence_status") != "verified":
                retry_button.setEnabled(False)
                retry_status.setText(
                    "Archive evidence is not verified. Check the configured Archive folder "
                    "in Storage Settings, then reopen this review. No cleanup is available."
                )
                return
            gate = recovery_retry_preflight(item, selected_snapshot(item))
            retry_button.setEnabled(bool(gate["allowed"]))
            retry_status.setText(
                "Guarded recovery is available after explicit confirmation."
                if gate["allowed"]
                else "Automatic recovery is blocked: " + gate["reason"] + ". Manual review is required."
            )

        def retry_selected_cleanup():
            row = table.currentRow()
            if not 0 <= row < len(items):
                QMessageBox.information(dialog, "Select a journal", "Select a pending-removal journal first.")
                return
            if self._assistant_session_registry is None or self._assistant_session_store is None:
                QMessageBox.warning(dialog, "Recovery unavailable", "Open Conversations first so BATMAN can load the recovery stores.")
                return
            selected = items[row]
            expected = selected_snapshot(selected)
            initial_gate = recovery_retry_preflight(selected, expected)
            if not initial_gate["allowed"]:
                QMessageBox.information(dialog, "Manual review required", "This journal is not eligible for automatic recovery: " + initial_gate["reason"])
                retry_button.setEnabled(False)
                return
            answer = QMessageBox.question(
                dialog, "Confirm profile-removal recovery",
                f"Retry committed cleanup for {selected['profile_id']}?\n\n"
                "BATMAN will re-scan the journal and archive evidence before acting. " 
                "If cleanup fails, the recovery journal will be retained for another review. " 
                "This does not restore the removed assistant or delete archived conversations.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            try:
                fresh_profiles = initialize_profiles()
                fresh_avatar_store = AvatarModelStore(allowed_profiles=fresh_profiles.keys())
                fresh_archive_store = self._get_assistant_archive_store()
                fresh_inventory = list_pending_profile_removals(
                    profiles_path, fresh_avatar_store.root, fresh_profiles.keys(),
                    archive_store=fresh_archive_store,
                )
                if fresh_inventory.get("scan_problem"):
                    raise RuntimeError("The journal directory could not be safely re-scanned.")
                fresh_item = next((
                    value for value in fresh_inventory["items"]
                    if value.get("profile_id") == selected["profile_id"]
                ), None)
                if fresh_item is None:
                    raise RuntimeError("The selected recovery journal no longer exists.")
                fresh_gate = recovery_retry_preflight(fresh_item, expected)
                if not fresh_gate["allowed"]:
                    raise RuntimeError("The review changed or is no longer eligible: " + fresh_gate["reason"])
                lifecycle = AssistantProfileLifecycle(
                    profiles_path=profiles_path,
                    session_registry=self._assistant_session_registry,
                    session_store=self._assistant_session_store,
                    archive_store=fresh_archive_store,
                    avatar_store=fresh_avatar_store,
                )
                if not lifecycle.recover_pending_cleanup(
                    selected["profile_id"],
                    expected_journal_fingerprint=fresh_item["journal_fingerprint"],
                ):
                    raise RuntimeError("The guarded recovery service found no pending cleanup to complete.")
            except Exception as exc:
                QMessageBox.warning(
                    dialog, "Recovery not completed",
                    f"{type(exc).__name__}: {exc}\n\n"
                    "Reopen the review to inspect the current journal and quarantine state. " 
                    "BATMAN does not discard the recovery journal on a failed retry.",
                )
                retry_button.setEnabled(False)
                return
            dialog.accept()
            QMessageBox.information(self, "Recovery completed", "The guarded cleanup completed and the recovery journal was finalized.")
            QTimer.singleShot(0, self._open_profile_removal_review)

        table.cellClicked.connect(update_retry_availability)
        table.currentCellChanged.connect(
            lambda current_row, _current_column, _previous_row, _previous_column:
                update_retry_availability(current_row, _current_column)
        )
        retry_button.clicked.connect(retry_selected_cleanup)
        table.cellClicked.connect(show_details)
        layout.addWidget(table)
        layout.addWidget(retry_status)
        layout.addWidget(retry_button)
        layout.addWidget(details)
        if not items and not inventory["scan_problem"]:
            empty = QLabel("No pending assistant profile-removal journals were found.")
            empty.setObjectName("profileRemovalReviewEmptyState")
            layout.addWidget(empty)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.exec()
    def _remove_assistant_profile(self):
        """Review and remove one inactive custom profile with explicit data disposition."""
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        from core.assistant_profiles import DEFAULTS, initialize_profiles
        from core.active_profile import get_active_profile
        from core.avatar_model_store import AvatarModelStore
        from core.paths import config_dir
        from core.profile_lifecycle import AssistantProfileLifecycle
        from core.runtime_identity import runtime_profile
        from core.storage_export import build_export_filename
        from core.storage_item_transfer import StorageItemTransferService
        from core.task_history_store import TaskHistoryStore
        from core.profile_removal_status import inspect_profile_removal

        profile_id = self._profile_selector.currentData()
        profiles = initialize_profiles()
        profile = profiles.get(profile_id)
        if profile is None:
            QMessageBox.warning(self, "Assistant unavailable", "The selected profile no longer exists.")
            return
        if profile_id in {item.id for item in DEFAULTS}:
            QMessageBox.information(self, "Built-in assistant", "Built-in assistant profiles cannot be removed.")
            return
        if profile_id in {get_active_profile().id, runtime_profile().id}:
            QMessageBox.warning(
                self, "Switch assistant first",
                "The selected assistant is active in the saved profile or current runtime. "
                "Select another assistant, restart BATMAN, then retry removal.",
            )
            return
        if self._assistant_session_registry is None or self._assistant_session_store is None:
            QMessageBox.information(
                self, "Open Conversations first",
                "Open Conversations once so BATMAN can load the Library and its recovery stores before profile removal.",
            )
            return
        settings = self._assistant_storage_settings
        try:
            archive_store = self._get_assistant_archive_store()
            avatar_store = AvatarModelStore(
                allowed_profiles=initialize_profiles().keys()
            )
            lifecycle = AssistantProfileLifecycle(
                profiles_path=config_dir() / "batman_profiles.json",
                session_registry=self._assistant_session_registry,
                session_store=self._assistant_session_store,
                archive_store=archive_store,
                avatar_store=avatar_store,
            )
            inventory = lifecycle.inventory(profile_id)
            task_store = TaskHistoryStore()
            task_inventory = task_store.profile_inventory(profile_id)
        except Exception as exc:
            QMessageBox.warning(self, "Assistant inventory unavailable", str(exc))
            return

        size_mb = lambda value: f"{value / (1024 ** 2):.2f} MB"
        detail = (
            f"Assistant: {profile.display_name} ({profile_id})\n\n"
            f"Active conversations: {inventory['active_conversation_count']}\n"
            f"Archived conversations: {inventory['archived_conversation_count']} ({size_mb(inventory['archived_conversation_bytes'])})\n"
            f"Primary snapshot: {size_mb(inventory['primary_snapshot_bytes'])}\n"
            f"Recovery backup: {size_mb(inventory['recovery_backup_bytes'])}\n"
            f"Legacy backup: {size_mb(inventory['legacy_recovery_backup_bytes'])}\n"
            f"Avatar data: {size_mb(inventory['avatar_data_bytes'])}\n"
            f"Delegated task records: {task_inventory['task_record_count']}\n"
            f"Active delegated tasks: {task_inventory['active_task_count']}\n"
            f"Result-share records: {task_inventory['result_share_count']}\n"
            f"Active result shares: {task_inventory['active_result_share_count']}\n\n"
            "Conversation history will be archived and verified. Recovery backups require a separate export. "
            "Task metadata must be exported if present; the original task database is retained. "
            "The shared Persona library entry is not deleted. This action removes the custom assistant profile and its avatar."
        )
        answer = QMessageBox.question(
            self, "Review custom assistant removal", detail,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        def runtime_quiescent(candidate_id):
            if candidate_id in {get_active_profile().id, runtime_profile().id}:
                return False
            if getattr(self, "_avatar_hud_profile_id", None) == candidate_id:
                return False
            for window in tuple(self._assistant_conversation_windows.values()):
                session = getattr(window, "_session", None)
                if session is not None and session.profile_id == candidate_id:
                    return False
            panel = getattr(self, "_agent_task_panel", None)
            board = getattr(panel, "_board", None)
            if board is not None:
                if getattr(board, "_sender", None) == candidate_id:
                    if any(not row[1].future.done() for row in board._tickets.values()):
                        return False
                for recipient, ticket, *_rest in board._tickets.values():
                    if recipient == candidate_id and not ticket.future.done():
                        return False
            return True

        def tasks_disposed(candidate_id):
            current = task_store.profile_inventory(candidate_id)
            if current["active_task_count"] or current["active_result_share_count"]:
                QMessageBox.warning(
                    self, "Delegated work still active",
                    "Wait until every task and result-share request involving this assistant is terminal.",
                )
                return False
            total = current["task_record_count"] + current["result_share_count"]
            if not total:
                return True
            path_value, _ = QFileDialog.getSaveFileName(
                self, "Export assistant task metadata",
                f"BATMAN-{candidate_id}-task-history.json",
                "JSON files (*.json)",
            )
            if not path_value:
                return False
            destination = Path(path_value).expanduser().absolute()
            payload = task_store.export_profile_metadata(candidate_id).encode("utf-8")
            created = False
            try:
                with destination.open("xb") as stream:
                    created = True
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                exported = destination.read_bytes()
                import hashlib
                import json as json_module
                parsed = json_module.loads(exported.decode("utf-8"))
                if (
                    hashlib.sha256(exported).digest() != hashlib.sha256(payload).digest()
                    or parsed.get("profile_id") != candidate_id
                    or len(parsed.get("tasks", [])) + len(parsed.get("result_shares", [])) != total
                ):
                    raise ValueError("Task metadata export verification failed")
                QMessageBox.information(
                    self, "Task metadata exported",
                    f"Verified {total} metadata record(s). SHA-256: {hashlib.sha256(exported).hexdigest()}\n"
                    "The original task database records were retained.",
                )
                return True
            except FileExistsError:
                QMessageBox.warning(self, "Export file already exists", "Choose a new filename; existing files are never overwritten.")
                return False
            except (OSError, ValueError, UnicodeError) as exc:
                if created:
                    destination.unlink(missing_ok=True)
                QMessageBox.warning(self, "Task export failed", str(exc))
                return False

        def backups_disposed(candidate_id, backup_paths):
            destination_root = QFileDialog.getExistingDirectory(
                self, "Export recovery backups before removing assistant", str(Path.home())
            )
            if not destination_root:
                return False
            roots = [
                settings.conversation_root,
                settings.backup_root,
            ]
            roots = [root for root in roots if root]
            destination_path = Path(destination_root).expanduser().resolve()
            for managed_root in roots:
                managed_path = Path(managed_root).expanduser().resolve()
                if destination_path == managed_path or managed_path in destination_path.parents:
                    QMessageBox.warning(
                        self, "Choose an external export folder",
                        "Recovery backups must be copied outside the managed conversation and backup folders.",
                    )
                    return False
            transfer = StorageItemTransferService(roots)
            copied = []
            for source in backup_paths:
                kind = (
                    "legacy_backup"
                    if source == self._assistant_session_store._legacy_backup_path(candidate_id)
                    else "backup"
                )
                filename = build_export_filename(kind, candidate_id, source)
                destination = Path(destination_root) / filename
                try:
                    result = transfer.transfer(source, destination, operation="copy")
                    copied.append(f"{filename} · SHA-256 {result.sha256}")
                except (OSError, ValueError, RuntimeError) as exc:
                    QMessageBox.warning(
                        self, "Recovery backup export incomplete",
                        f"Could not export {source.name}: {exc}\nNo assistant data has been removed.",
                    )
                    return False
            QMessageBox.information(
                self, "Recovery backups verified",
                "Copied and verified:\n" + "\n".join(copied)
                + "\n\nOriginal recovery backups remain until profile removal commits.",
            )
            return True

        try:
            result = lifecycle.remove_custom_profile(
                profile_id,
                confirmed=True,
                active_profile_id=get_active_profile().id,
                runtime_quiescent=runtime_quiescent,
                tasks_disposed=tasks_disposed,
                backups_disposed=backups_disposed,
            )
        except Exception as exc:
            # Registry removal can commit before a later journal/cleanup error.
            # Report the authoritative state; never attempt recovery from this UI path.
            try:
                profile_still_exists = profile_id in initialize_profiles()
                journal_path = lifecycle._journal_path(profile_id)
                status = inspect_profile_removal(profile_still_exists, journal_path)
            except Exception:
                status = {
                    "outcome": "removal_status_unavailable",
                    "journal_path": "",
                    "journal_state": "",
                    "journal_problem": "status_inspection_failed",
                }
            outcome = status["outcome"]
            journal_detail = ""
            if status.get("journal_path"):
                journal_detail += f"\nRecovery journal: {status['journal_path']}"
            if status.get("journal_state"):
                journal_detail += f"\nJournal state: {status['journal_state']}"
            if status.get("journal_problem"):
                journal_detail += f"\nJournal inspection: {status['journal_problem']}"
            if outcome == "removal_committed_review_required":
                QMessageBox.warning(
                    self, "Removal committed — recovery review required",
                    "The assistant is absent from the profile registry, so removal committed. "
                    "Recovery/quarantine data is preserved for operator review. "
                    "No automatic cleanup was attempted." + journal_detail
                    + f"\nOriginal error: {type(exc).__name__}: {exc}",
                )
                self._log.append_log(
                    f"WRN: Assistant {profile_id} removal committed; recovery review required."
                )
            elif outcome == "rollback_review_required":
                QMessageBox.critical(
                    self, "Removal rollback incomplete — review required",
                    "The assistant remains registered, but rollback is incomplete. "
                    "Its journal and archived data were preserved. Do not retry removal "
                    "until the recovery state has been reviewed." + journal_detail
                    + f"\nOriginal error: {type(exc).__name__}: {exc}",
                )
            elif outcome == "profile_retained_review_required":
                QMessageBox.warning(
                    self, "Assistant retained — removal review required",
                    "The assistant remains registered and a removal journal remains. "
                    "No cleanup was attempted." + journal_detail
                    + f"\nOriginal error: {type(exc).__name__}: {exc}",
                )
            elif outcome == "removal_committed":
                QMessageBox.information(
                    self, "Assistant removal committed",
                    "The assistant is absent from the profile registry and no pending "
                    "recovery journal was found. The removal transaction reported an "
                    "error after its committed state was observed; review application logs "
                    "before taking further action."
                    + f"\nOriginal error: {type(exc).__name__}: {exc}",
                )
                self._log.append_log(
                    f"INF: Assistant {profile_id} removal committed; no pending journal found."
                )
            elif outcome == "removal_status_unavailable":
                QMessageBox.critical(
                    self, "Removal status unavailable",
                    "BATMAN could not safely determine the final removal state. "
                    "Preserve the profile, journal and quarantine data for manual review. "
                    "Do not retry or clean up automatically."
                    + f"\nOriginal error: {type(exc).__name__}: {exc}",
                )
            else:
                QMessageBox.warning(
                    self, "Assistant was not removed",
                    "The assistant remains registered; removal did not commit. "
                    "No profile data was intentionally cleaned up."
                    + f"\nDetails: {type(exc).__name__}: {exc}",
                )
            return

        if self._agent_task_runtime is not None:
            try:
                self._agent_task_runtime.hub.unregister(profile_id)
            except Exception:
                pass
        if self._agent_dispatcher is not None:
            try:
                self._agent_dispatcher.forget_profile_context(profile_id)
            except Exception:
                pass
        if self._agent_task_panel is not None:
            self._agent_task_panel.close()
            self._agent_task_panel.deleteLater()
            self._agent_task_panel = None
        if self._assistant_conversation_hub is not None:
            self._assistant_conversation_hub.close()
            self._assistant_conversation_hub.deleteLater()
            self._assistant_conversation_hub = None
        try:
            remaining_profiles = initialize_profiles()
            self._assistant_session_registry.refresh_profile_catalog(remaining_profiles.keys())
        except Exception as exc:
            QMessageBox.warning(
                self, "Assistant removed; refresh required",
                "The profile was removed, but the open session catalog could not be refreshed. "
                + str(exc),
            )
        from PyQt6.QtCore import QSignalBlocker
        blocker = QSignalBlocker(self._profile_selector)
        index = self._profile_selector.findData(profile_id)
        if index >= 0:
            self._profile_selector.removeItem(index)
        active_id = get_active_profile().id
        active_index = self._profile_selector.findData(active_id)
        if active_index >= 0:
            self._profile_selector.setCurrentIndex(active_index)
        del blocker
        self._sync_profile_remove_button()
        self._log.append_log(f"SYS: Custom assistant {profile.display_name} removed after verified data disposition.")
        if result.get("cleanup_pending"):
            QMessageBox.warning(
                self, "Assistant removed — cleanup pending",
                "The profile removal committed. Quarantined profile data remains " + nl + "and requires recovery review; BATMAN has not attempted automatic cleanup. "
                + str(result.get("recovery_journal", "")),
            )
        else:
            QMessageBox.information(self, "Assistant removed", "The custom assistant was removed. Its verified conversations remain in the archive.")

    def _tick_clock(self):
        self._clock_lbl.setText(time.strftime("%H:%M:%S"))
        self._date_lbl.setText(time.strftime("%a %d %b %Y"))
        # Anything held for quiet hours goes out here, once its time has come.
        try:
            self._notifier.release()
        except Exception:                       # noqa: BLE001 — a clock tick must not raise
            pass

    def notify_system(self, text: str, priority: str = "normal") -> dict:
        """One notice, through the policy: shown now, or held until quiet hours end."""
        return self._notifier.notify(str(text), priority=priority)

    @staticmethod
    def _subtitle(display: str) -> str:
        return ("Just A Rather Very Intelligent System"
                if display.replace(".", "") == "JARVIS" else "Personal AI Assistant")

    def _fit_side_columns(self) -> None:
        """Side columns grow with the window, within limits, so the centre keeps
        the space a larger window was opened for."""
        W = self.width()
        if hasattr(self, "_left_panel"):
            self._left_panel.setFixedWidth(max(190, min(250, int(W * 0.19))))
        if hasattr(self, "_right_panel"):
            self._right_panel.setFixedWidth(max(290, min(400, int(W * 0.27))))
        # The network graph is the first thing to give up its space: below this
        # height the gauges and the task list need it more, and the rate itself
        # is still in STATUS.
        if hasattr(self, "_net_panel"):
            self._net_panel.setVisible(self.height() >= 820 and LOOK.module_on("network"))
        if hasattr(self, "_status_panel"):
            self._status_panel.setVisible(self.height() >= 900 and LOOK.module_on("status"))
        if hasattr(self, "_sys_panel"):
            self._sys_panel.setVisible(LOOK.module_on("systems"))
        if hasattr(self, "_apps_panel"):
            self._apps_panel.setVisible(_OS == "Windows" and LOOK.module_on("windows"))
        if hasattr(self, "_tasks_panel"):
            self._tasks_panel.setVisible(LOOK.module_on("tasks"))
        if hasattr(self, "_left_panel"):
            self._left_panel.setVisible(any(
                LOOK.module_on(k) for k in ("systems", "windows", "network", "status", "tasks")))
        QTimer.singleShot(0, self._update_connectors)

    def _refresh_identity_rows(self) -> None:
        """Engine and voice, read from config — on start and whenever they change."""
        try:
            from memory.config_manager import get_provider_mode, get_voice
            mode = str(get_provider_mode() or "gemini")
            engine = "GEMINI LIVE" if mode == "gemini" else f"LOCAL {mode.upper()}"
            voice = str(get_voice() or "--").upper()
        except Exception:
            engine, voice = "GEMINI LIVE", "--"
        self._engine_label = engine
        if hasattr(self, "_row_engine"):
            self._row_engine.set_value(engine, "PRI")
            self._row_voice.set_value(voice)
        self._refresh_status_strip()

    def _refresh_status_strip(self) -> None:
        if not hasattr(self, "_status_strip"):
            return
        mic = ("MIC · MUTED", "MUTED_C") if self._muted else ("MIC · LIVE", "GREEN")
        self._status_strip.set_items([
            (f"ENGINE · {getattr(self, '_engine_label', 'GEMINI LIVE')}", "GREEN"),
            mic,
            (f"PROTOCOL · {APP_PROTOCOL}", "PRI"),
        ])

    def _build_left_panel(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        w.setFixedWidth(200)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        sysp = HoloPanel("SYSTEMS", "LIVE")
        self._sys_panel = sysp
        sysp.set_side("left", 1)
        grid_w = QWidget()
        grid_w.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(2)
        self._g_cpu = RingGauge("CPU")
        self._g_mem = RingGauge("MEMORY")
        self._g_gpu = RingGauge("GPU")
        self._g_disk = RingGauge("DISK")
        for i, g in enumerate((self._g_cpu, self._g_mem, self._g_gpu, self._g_disk)):
            grid.addWidget(g, i // 2, i % 2)
        sysp.body.addWidget(grid_w)
        lay.addWidget(sysp)

        # The open apps, as tiles: a click brings that app to the front
        # (actions/window_control - never the assistant's own windows).
        self._apps_panel = HoloPanel("WINDOWS", "")
        self._apps_panel.set_side("left", 2)
        self._app_tiles = AppTiles()
        self._app_tiles.picked.connect(self._focus_app)
        self._apps_panel.body.addWidget(self._app_tiles)
        self._apps_panel.setVisible(_OS == "Windows")
        lay.addWidget(self._apps_panel)

        self._net_panel = HoloPanel("NETWORK", "--")
        self._net_panel.set_side("left", 3)
        self._net_spark = Sparkline(samples=60, floor=0.25)
        self._net_panel.body.addWidget(self._net_spark)
        lay.addWidget(self._net_panel)

        stp = HoloPanel("STATUS", "")
        self._status_panel = stp
        stp.set_side("left", 4)
        os_name = {"Windows": "WINDOWS", "Darwin": "MACOS", "Linux": "LINUX"}.get(_OS, _OS.upper())
        self._row_uptime = DataRow("UPTIME", "--:--", "GREEN")
        self._row_temp = DataRow("CPU TEMP", "--")
        self._row_proc = DataRow("PROCESSES", "--")
        self._row_net = DataRow("NETWORK", "--")
        self._row_os = DataRow("PLATFORM", os_name)
        self._row_engine = DataRow("ENGINE", "--", "PRI")
        self._row_voice = DataRow("VOICE", "--")
        for row in (self._row_uptime, self._row_temp, self._row_proc, self._row_net, self._row_os,
                    self._row_engine, self._row_voice):
            stp.body.addWidget(row)
        lay.addWidget(stp)

        # Background tasks (core/tasks). Read from the engine every two seconds —
        # an in-memory list, no disk — and hidden rows cost nothing to paint.
        self._tasks_panel = HoloPanel("TASKS", "")
        self._tasks_panel.set_side("left", 5)
        rows_box = QWidget()
        rows_box.setStyleSheet("background: transparent;")
        rows_lay = QVBoxLayout(rows_box)
        rows_lay.setContentsMargins(0, 0, 4, 0)
        rows_lay.setSpacing(6)
        self._task_rows = []
        for _ in range(6):
            row = TaskRow()
            row.clicked.connect(self._open_task)
            row.hide()
            rows_lay.addWidget(row)
            self._task_rows.append(row)
        self._tasks_empty = QLabel("No background tasks yet.")
        self._tasks_empty.setFont(px_font(10))
        self._tasks_empty.setWordWrap(True)
        self._tasks_empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        rows_lay.addWidget(self._tasks_empty)
        rows_lay.addStretch()
        # Scrolls rather than grows: the column must fit an 580-pixel-high
        # window, and a task list that pushes the gauges into each other is
        # worse than one that scrolls.
        scroll = QScrollArea()
        scroll.setWidget(rows_box)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setMinimumHeight(24)

        # Routines (core/routines) share the panel, switched from its header: the
        # column has no room for another panel, and both lists answer the same
        # question — what is the assistant doing without being asked.
        from PyQt6.QtWidgets import QStackedWidget
        r_box = QWidget()
        r_box.setStyleSheet("background: transparent;")
        r_lay = QVBoxLayout(r_box)
        r_lay.setContentsMargins(0, 0, 4, 0)
        r_lay.setSpacing(6)
        self._routine_rows = []
        for _ in range(12):
            row = RoutineRow()
            row.clicked.connect(self._open_routine)
            row.toggled.connect(self._toggle_routine)
            row.hide()
            r_lay.addWidget(row)
            self._routine_rows.append(row)
        self._routines_empty = QLabel("No routines yet. Ask for one by voice — "
                                      "\"every weekday at 08:30, tell me the weather\".")
        self._routines_empty.setFont(px_font(10))
        self._routines_empty.setWordWrap(True)
        self._routines_empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        r_lay.addWidget(self._routines_empty)
        r_lay.addStretch()
        r_scroll = QScrollArea()
        r_scroll.setWidget(r_box)
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.Shape.NoFrame)
        r_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        r_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())
        r_scroll.viewport().setStyleSheet("background: transparent;")
        r_scroll.setMinimumHeight(24)

        self._tasks_stack = QStackedWidget()
        self._tasks_stack.setStyleSheet("background: transparent;")
        self._tasks_stack.addWidget(scroll)
        self._tasks_stack.addWidget(r_scroll)
        self._tasks_panel.body.addWidget(self._tasks_stack)

        self._panel_switch = QPushButton("ROUTINES")
        self._panel_switch.setAccessibleName("Switch between tasks and routines")
        self._panel_switch.setAccessibleDescription("Show scheduled routines. The task list is currently displayed.")
        self._panel_switch.setFixedSize(76, 20)
        self._panel_switch.setFont(px_font(9, QFont.Weight.DemiBold))
        self._panel_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        self._panel_switch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._panel_switch.setStyleSheet(btn_css("dim", align="center"))
        self._panel_switch.clicked.connect(self._flip_tasks_panel)
        self._tasks_panel.add_header_widget(self._panel_switch)
        lay.addWidget(self._tasks_panel, stretch=1)
        self._tasks_tmr = QTimer(self)
        self._tasks_tmr.timeout.connect(self._refresh_tasks)
        self._tasks_tmr.start(2000)
        self._refresh_identity_rows()
        return w

    def _flip_tasks_panel(self) -> None:
        to_routines = self._tasks_stack.currentIndex() == 0
        self._tasks_stack.setCurrentIndex(1 if to_routines else 0)
        self._tasks_panel.set_title("ROUTINES" if to_routines else "TASKS")
        self._panel_switch.setText("TASKS" if to_routines else "ROUTINES")
        self._panel_switch.setAccessibleDescription(
            "Show background tasks. Scheduled routines are currently displayed."
            if to_routines else
            "Show scheduled routines. The task list is currently displayed."
        )
        self._refresh_tasks()

    def _refresh_routines(self) -> None:
        import time as _time
        try:
            from core.routines import desktop
            eng = desktop.engine()
            items = eng.list() if eng else []
        except Exception:
            eng, items = None, []

        def when(r: dict) -> str:
            try:
                text = eng.describe(r)
            except Exception:
                text = ""
            if r["trigger"]["type"] == "time" and r.get("next_ts") and r.get("enabled"):
                text = f"next {_time.strftime('%a %H:%M', _time.localtime(r['next_ts']))} · {text}"
            return text

        def order(r: dict):
            timed = r["trigger"]["type"] == "time"
            return (not r.get("enabled"), timed, float(r.get("next_ts") or 0) if timed else 0.0)

        items.sort(key=order)
        for i, row in enumerate(self._routine_rows):
            r = dict(items[i], _when=when(items[i])) if i < len(items) else None
            row.set_routine(r)
            row.setVisible(r is not None)
        self._routines_empty.setVisible(not items)
        on = sum(1 for r in items if r.get("enabled"))
        self._tasks_panel.set_code(f"{on} ON" if items else "")

    def _toggle_routine(self, rid: str, enabled: bool) -> None:
        try:
            from core.routines import desktop
            eng = desktop.engine()
            if eng is None:
                return
            r = eng.update(rid, enabled=bool(enabled))
            if r.get("builtin") == "briefing":
                # The MORNING BRIEF switch in the drawer tells the same story.
                desktop.mirror_brief_switch(r["enabled"])
                self._update_brief_btn(r["enabled"])
        except Exception as e:
            self._log.append_log(f"SYS: Routine not changed — {e}")
        self._refresh_routines()

    def _open_routine(self, rid: str) -> None:
        import time as _time
        try:
            from core.routines import desktop
            eng = desktop.engine()
            r = eng.get(rid) if eng else None
        except Exception:
            eng, r = None, None
        if not r:
            return
        stamp = lambda ts: _time.strftime("%Y-%m-%d %H:%M", _time.localtime(ts))  # noqa: E731
        lines = [r["name"], "", f"When: {eng.describe(r)}"]
        if r["trigger"]["type"] == "time" and r.get("next_ts") and r.get("enabled"):
            lines.append(f"Next: {stamp(r['next_ts'])}")
        what = {"say": "Says", "prompt": "Carries out", "task": "Background task"}.get(r["kind"])
        if what and r.get("text"):
            lines.append(f"{what}: {r['text']}")
        for key, value in (r.get("options") or {}).items():
            if isinstance(value, list):
                lines.append(f"{key}:")
                lines += [f"  · {v}" for v in value]
            elif value not in ("", None):
                lines.append(f"{key}: {value}")
        state = "on" if r.get("enabled") else "off"
        lines.append(f"State: {state}{' · held back in quiet hours' if r.get('quiet') else ''}"
                     f" · ran {int(r.get('runs') or 0)} times")
        if r.get("last_run"):
            lines.append(f"Last: {stamp(r['last_run'])} — {r.get('last_result') or ''}")
        lines += ["", "Change it by voice — \"move the briefing to 08:30\", "
                      "\"turn the check-in off\", \"remind me every Friday at 17:00\"."]
        self._show_content("ROUTINE", "\n".join(lines)[:4000])

    def _refresh_tasks(self) -> None:
        if getattr(self, "_tasks_stack", None) is not None and self._tasks_stack.currentIndex() == 1:
            self._refresh_routines()
            return
        try:
            from core.tasks import desktop
            eng = desktop.engine()
            tasks = eng.list(12) if eng else []
        except Exception:
            tasks = []
        active = [t for t in tasks if t["status"] in ("running", "waiting_quota", "queued", "scheduled")]
        shown = (active + [t for t in tasks if t not in active])[:len(self._task_rows)]
        for i, row in enumerate(self._task_rows):
            task = shown[i] if i < len(shown) else None
            row.set_task(task)
            row.setVisible(task is not None)
        self._tasks_empty.setVisible(not shown)
        self._tasks_panel.set_code(f"{len(active)} ACTIVE" if active else "")

    def _open_task(self, tid: str) -> None:
        try:
            from core.tasks import desktop
            eng = desktop.engine()
            t = eng.get(tid) if eng else None
        except Exception:
            t = None
        if not t:
            return
        if t["status"] == "done":
            body = f"{t['title']}\n\n{(t.get('result') or '').strip()}"
            if t.get("report"):
                body += f"\n\n— Full report: {t['report']}"
        else:
            head = (f"{t['title']}\n\n{t['status']} · {t['used']['seconds'] / 60:.1f}/"
                    f"{t['budget']['minutes']} min · {t['used']['rounds']} rounds")
            if t.get("error"):
                head += f"\n{t['error']}"
            lines = [f"· {e['text']}" for e in (t.get("events") or [])[-14:]
                     if e.get("kind") in ("progress", "tool", "note", "state", "finding")]
            body = head + "\n\n" + "\n".join(lines)
        self._show_content("BACKGROUND TASK", body[:4000])

    def _build_right_panel(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        w.setFixedWidth(300)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        comm = HoloPanel("COMMUNICATIONS", "LOG")
        comm.set_side("right", 6)
        self._comm_panel = comm
        self._log = LogWidget()
        comm.body.addWidget(self._log)
        lay.addWidget(comm, stretch=1)

        cmd = HoloPanel("COMMAND", "INPUT")
        cmd.set_side("right", 7)
        self._cmd_panel = cmd
        self._drop_zone = FileDropZone()
        self._drop_zone.file_selected.connect(self._on_file_selected)
        cmd.body.addWidget(self._drop_zone)

        self._file_hint = QLabel("No file loaded")
        self._file_hint.setFont(px_font(10))
        self._file_hint.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._file_hint.setWordWrap(True)
        cmd.body.addWidget(self._file_hint)

        cmd.body.addWidget(self._build_input_row())

        row = QHBoxLayout()
        row.setSpacing(8)
        self._mute_btn = IconButton("mic", 38, "MIC ACTIVE", "GREEN")
        self._mute_btn.setAccessibleName("Mute or unmute microphone")
        self._mute_btn.setAccessibleDescription(
            "Toggle microphone input for the active assistant session."
        )
        self._mute_btn.setToolTip("Mute or unmute the microphone  [F4]")
        self._mute_btn.clicked.connect(self._toggle_mute)
        self._style_mute_btn()
        row.addWidget(self._mute_btn, 1)
        self._interrupt_btn = IconButton("stop", 38, "INTERRUPT", "MUTED_C")
        self._interrupt_btn.setAccessibleName("Interrupt assistant response")
        self._interrupt_btn.setAccessibleDescription(
            "Stop the active assistant's current speech or response."
        )
        self._interrupt_btn.setToolTip("Stop the assistant mid-sentence  [ESC]")
        self._interrupt_btn.clicked.connect(self._do_interrupt)
        row.addWidget(self._interrupt_btn, 1)
        cmd.body.addLayout(row)
        lay.addWidget(cmd)
        return w

    def _build_quick_drawer(self) -> QWidget:
        """Floating panel under the gear: the things you set once."""
        self._BTN_PRI, self._BTN_DIM = btn_css("primary"), btn_css("dim")
        w = HoloPanel("SETUP", "", parent=self.centralWidget())
        w.setObjectName("QuickDrawer")
        w.hide()
        lay = w.body
        lay.setSpacing(5)

        def _btn(text, slot, style=None, accessible_name=None, description=None):
            b = QPushButton(text)
            b.setAccessibleName(accessible_name or text)
            b.setAccessibleDescription(description or f"Open {accessible_name or text}.")
            b.setFixedHeight(30)
            b.setFont(px_font(11, QFont.Weight.DemiBold, spacing=1.2))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(style or self._BTN_DIM)
            b.clicked.connect(slot)
            lay.addWidget(b)
            return b

        _btn("◉  REMOTE CONTROL", self._open_remote, self._BTN_PRI,
             "Open remote control", "Open the local remote-control connection and access panel.")
        _btn("⊞  CREATE DESKTOP SHORTCUT", self._create_desktop_shortcut,
             accessible_name="Create desktop shortcut",
             description="Create a BATMAN desktop shortcut for the current installation.")
        self._autostart_btn = _btn(
            "◉  AUTO-START: OFF", self._toggle_autostart,
            accessible_name="Toggle BATMAN auto-start",
            description="Enable or disable launching BATMAN when this user signs in.")
        _btn("⚙  CUSTOMISE ASSISTANT", self._open_customize,
             accessible_name="Customize assistant",
             description="Edit the active assistant's name, voice and user-facing preferences.")
        _btn("🎧  AUDIO DEVICES", self._open_audio_devices,
             accessible_name="Open audio devices",
             description="Choose microphone and speaker devices and review audio routing.")
        _btn("🗂  WORKSPACE", self._open_workspace,
             accessible_name="Open the workspace",
             description="The files you dropped, with their measured size, and a way to take one out without deleting it.")
        _btn("✔  CHECK THE LAST ANSWER", self._open_quality,
             accessible_name="Check the last answer",
             description="Score the last reply against the cases you keep, and see what it missed.")
        _btn("🗜  COMPRESS THIS CONVERSATION", self._open_compress,
             accessible_name="Compress this conversation",
             description="Shorten the older part of the conversation into a summary, keeping the originals in an archive file.")
        _btn("💰  COST & PRIVACY", self._open_cost,
             accessible_name="Cost and privacy",
             description="Where the model's data goes, and whether a price is known for it.")
        _btn("📋  COPY SETTINGS", self._open_copy_settings,
             accessible_name="Copy settings between assistants",
             description="Copy one assistant's settings to another, with every difference settled by name first.")
        _btn("⚖  CHECK MY INSTRUCTIONS", self._open_conflicts,
             accessible_name="Check my instructions",
             description="Find instructions that tell the assistant opposite things and show them.")
        _btn("📡  OFFLINE", self._open_offline,
             accessible_name="What works offline",
             description="Which features work without a connection, which work with less, and which need the internet.")
        _btn("🖥  THIS MACHINE", self._open_machine,
             accessible_name="What this machine can carry",
             description="The machine's memory and cores, the class it falls in, and every feature that would be switched off with its reason.")
        _btn("🔗  CONTINUE ELSEWHERE", self._open_continuity,
             accessible_name="Continue on another device",
             description="What the other device changed, which records clash, and where you were - settling one keeps the version you did not choose.")
        _btn("🧑‍🤝‍🧑  PEOPLE", self._open_people,
             accessible_name="People on this machine",
             description="Everyone on this machine, the folder each one owns, and a way to add, switch or take a person off without deleting anything.")
        _btn("🛍  AUTOMATIONS", self._open_marketplace,
             accessible_name="Automation marketplace",
             description="What the catalogue offers, what each one asks for, what is installed, and what cannot be used.")
        _btn("☁  CLOUD MODELS", self._open_cloud_consent,
             accessible_name="Cloud models",
             description="Which hosted model this build can reach, exactly what it would be sent, and the yes or no for it.")
        _btn("⏻  WAKE THE COMPUTER", self._open_wake,
             accessible_name="Wake the computer",
             description="Send the saved wake packet, and see what it answered — a send is not proof the computer woke.")
        _btn("🗂  BROWSER TABS", self._open_tabs_screen,
             accessible_name="See the browser tabs that are open",
             description="What the real browser has open right now, with a way to bring one to the front or close it. Nothing is started from here.")
        _btn("🧑‍💼  ASSISTANTS", self._open_assistant_list,
             accessible_name="See every assistant",
             description="Every assistant, its id, and the character it speaks in. Read only: making one is the \"+\" beside the assistant selector in the header.")
        _btn("🧍  CHECK AN AVATAR FILE", self._open_avatar_check,
             accessible_name="Check an avatar file",
             description="Read a VRM or GLB back and name everything a rig would miss, without changing it.")
        _btn("🔐  WHAT MAY BE TOUCHED", self._open_permissions,
             accessible_name="What may be touched",
             description="Every standing resource grant, one resource at a time, and a way to take one back.")
        _btn("🔍  CHECK A LOG FILE", self._open_log_check,
             accessible_name="Check a log file",
             description="Read a log back and name any line that still carries a prompt, a conversation, a password or a key.")
        _btn("⬆  CHECK AN UPDATE", self._open_update,
             accessible_name="Check an update bundle",
             description="Verify an update bundle file by file and show what it would change, without applying it.")
        _btn("🛠  DEVELOPER CONSOLE", self._open_developer_console,
             accessible_name="Developer console",
             description="Every capability a plugin may ask for and which tools declare it, plus a checker for a plugin folder that changes nothing.")
        _btn("📊  STATUS", self._open_status,
             accessible_name="Open the status board",
             description="What the app, the assistants, the models and the machine are doing, with the reason for any section that has no source.")
        _btn("🔁  WORKFLOWS", self._open_workflows,
             accessible_name="Open workflows",
             description="Open a workflow file, see every step in the order it would run, and what it would touch.")
        _btn("🧠  MEMORY", self._open_memory_panel,
             accessible_name="Open memory settings",
             description="Review memory settings and the active assistant's saved context.")
        _btn("🧩  PLUGINS", self._open_plugin_manager,
             accessible_name="Open plugin manager",
             description="Review available integrations and their connection state.")
        _btn("🧩  PLUGIN ADMIN", self._open_plugin_admin,
             accessible_name="Install and manage plugins",
             description="Install a plugin, switch it on or off, or take it out. Nothing is deleted: a removed plugin moves into old/.")
        _btn("⚙  PLUGIN SETTINGS", self._open_plugin_settings,
             accessible_name="Open plugin settings",
             description="Configure settings for supported connected plugins.")
        _btn("🔒  UNLOCK PIN", self._set_unlock_pin,
             accessible_name="Set unlock PIN",
             description="Set or change the local application unlock PIN.")
        # The button is built here with the rest of the drawer; the panel behind
        # it — and the whole providers package — is imported on the click. The
        # drawer used to stutter for a measured 2.104 seconds because a state
        # check imported openwakeword while it was being built, and adding a
        # second thing that does that would undo the fix rather than repeat it.
        # "&&": a single & in a button label is Qt's shortcut marker, and it
        # was being drawn as an underscore — "ENGINE _PROVIDERS".
        _btn("🔌  ENGINE && PROVIDERS", self._open_providers)

        w.adjustSize()
        return w

    def _build_controls_drawer(self) -> QWidget:
        """The switches that get flicked every day, in their own panel."""
        w = HoloPanel("CONTROLS", "", parent=self.centralWidget())
        w.setObjectName("QuickDrawer")
        w.hide()
        lay = w.body
        lay.setSpacing(5)

        def _row(button, style=None):
            button.setFixedHeight(30)
            button.setFont(px_font(11, QFont.Weight.DemiBold, spacing=1.2))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            if style:
                button.setStyleSheet(style)
            lay.addWidget(button)
            return button

        fs_btn = _row(QPushButton("⛶  FULLSCREEN  [F11]"), self._BTN_DIM)
        fs_btn.setAccessibleName("Toggle fullscreen")
        fs_btn.setAccessibleDescription("Switch BATMAN between windowed and fullscreen display.")
        fs_btn.clicked.connect(self._toggle_fullscreen)

        self._brief_btn = _row(QPushButton())
        self._brief_btn.setAccessibleName("Toggle compact interface")
        self._brief_btn.setAccessibleDescription("Show or hide secondary panels to reduce interface density.")
        self._brief_btn.clicked.connect(self._toggle_brief)

        self._wake_btn = _row(QPushButton())
        self._wake_btn.setAccessibleName("Toggle wake word")
        self._wake_btn.setAccessibleDescription("Enable or disable wake-word detection for the assistant.")
        self._wake_btn.clicked.connect(self._toggle_wake_word)
        self._wake_sleep_btn = _row(QPushButton())
        self._wake_sleep_btn.setAccessibleName("Manually wake or sleep assistant")
        self._wake_sleep_btn.setAccessibleDescription("Change the assistant between awake and standby states.")
        self._wake_sleep_btn.clicked.connect(self._tap_wake_manual)
        # Neutral until the real state lands from the background warm-up.
        self._wake_btn.setText("🎙  WAKE WORD")
        self._wake_btn.setStyleSheet(self._BTN_DIM)
        self._wake_sleep_btn.hide()

        self._ptt_btn = _row(QPushButton())
        self._ptt_btn.setAccessibleName("Toggle push to talk")
        self._ptt_btn.setAccessibleDescription("Enable or disable push-to-talk microphone control.")
        self._ptt_btn.clicked.connect(self._toggle_ptt)
        self._refresh_talk_btns()

        self._hud_btn = _row(QPushButton())
        self._hud_btn.setAccessibleName("Change HUD display style")
        self._hud_btn.setAccessibleDescription("Switch the central display between the available HUD styles.")
        self._hud_btn.clicked.connect(self._toggle_hud_style)
        self._refresh_hud_btn()

        w.adjustSize()
        return w

    def _warm_wake_state(self) -> None:
        """Work out the wake-word state off the UI thread, once.

        It used to be resolved when the drawer opened, and that made opening the
        drawer take two seconds the first time — measured at 2.10s, all of it
        `import openwakeword` dragging in onnxruntime behind it. The button
        count had nothing to do with it; the Qt thread was simply waiting on an
        import. Afterwards the same check costs about a millisecond, so it only
        ever needed to happen somewhere other than in front of the user.
        """
        def work():
            try:
                self._wake_state()
            except Exception:
                pass
            self._wake_btns_sig.emit()
        threading.Thread(target=work, daemon=True, name="wake-state-warm").start()

    # ── Mark 58 Deck: open apps and weather, looked up off the UI thread ──────
    def _poll_apps(self) -> None:
        if self._apps_busy or not self.isVisible():
            return
        self._apps_busy = True

        def work():
            apps = []
            try:
                from core import appidentity, screenview
                from actions.window_control import _label
                own = appidentity.own_pids()
                seen = set()
                for row in screenview.taskbar_windows():
                    if row.get("pid") in own:
                        continue
                    name = _label(row)
                    if name.lower() in seen:
                        continue
                    seen.add(name.lower())
                    apps.append((name, bool(row.get("minimized"))))
            except Exception as e:
                print(f"[Deck] open apps not read: {type(e).__name__}: {e}")
            finally:
                self._apps_busy = False
            try:
                self._apps_sig.emit(apps)
            except RuntimeError:
                pass                       # the window was closed meanwhile
        threading.Thread(target=work, name="deck-apps", daemon=True).start()

    def _show_apps(self, apps: list) -> None:
        self._app_tiles.set_apps(apps)
        self._apps_panel.set_code(f"{len(apps)} OPEN" if apps else "")

    def _focus_app(self, name: str) -> None:
        def work():
            try:
                from actions.window_control import window_control
                print(f"[Deck] {window_control({'action': 'focus', 'app': name})[:120]}")
            except Exception as e:
                print(f"[Deck] could not bring {name} forward: {e}")
        threading.Thread(target=work, name="deck-focus", daemon=True).start()

    def _toggle_drawer(self, checked: bool):
        if checked:
            self._close_popups()
            self._close_controls()
            self._position_quick_drawer()
            self._quick_drawer.show()
            self._quick_drawer.raise_()
        else:
            self._quick_drawer.hide()

    def _toggle_controls(self, checked: bool):
        if checked:
            self._close_popups()
            self._close_setup()
            self._refresh_wake_btns()   # cheap now: the state was warmed at boot
            self._position_ctrl_drawer()
            self._ctrl_drawer.show()
            self._ctrl_drawer.raise_()
        else:
            self._ctrl_drawer.hide()

    def _close_setup(self):
        if hasattr(self, "_quick_drawer"):
            self._quick_drawer.hide()
        if hasattr(self, "_drawer_btn"):
            self._drawer_btn.setChecked(False)

    def _close_controls(self):
        if hasattr(self, "_ctrl_drawer"):
            self._ctrl_drawer.hide()
        if hasattr(self, "_ctrl_btn"):
            self._ctrl_btn.setChecked(False)

    def _place_drawer(self, drawer, left: int):
        _W = 250
        drawer.setFixedWidth(_W)
        drawer.adjustSize()
        cw = self.centralWidget()
        h = drawer.sizeHint().height()
        top_min = self._header.height() + 2 if hasattr(self, "_header") else 60
        if hasattr(self, "_dock"):
            bottom = self._dock.mapTo(cw, QPoint(0, 0)).y() + 6
            top = max(top_min, bottom - h)
        else:
            top = top_min
        left = max(12, min(left, cw.width() - _W - 12))
        drawer.setGeometry(left, top, _W, h)

    def _position_quick_drawer(self):
        if hasattr(self, "_quick_drawer"):
            left = 12
            try:
                left = self._drawer_btn.mapTo(self.centralWidget(), QPoint(0, 0)).x() - 8
            except Exception:
                pass
            self._place_drawer(self._quick_drawer, left)

    def _position_ctrl_drawer(self):
        # Under its own header button rather than under the other one's.
        if hasattr(self, "_ctrl_drawer"):
            left = 12
            try:
                left = max(12, self._ctrl_btn.mapTo(self.centralWidget(),
                                                    QPoint(0, 0)).x() - 8)
            except Exception:
                pass
            self._place_drawer(self._ctrl_drawer, left)

    def _build_input_row(self) -> QWidget:
        box = CommandFrame()
        row = QHBoxLayout(box)
        row.setContentsMargins(12, 0, 4, 0)
        row.setSpacing(6)
        prompt = QLabel("›")
        prompt.setFont(px_font(20, QFont.Weight.Light))
        prompt.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        row.addWidget(prompt)

        self._input = QLineEdit()
        self._input.setAccessibleName("Message BATMAN")
        self._input.setAccessibleDescription(
            "Enter a question or command for the currently active assistant. Press Enter to send."
        )
        self._input.setPlaceholderText("Type a command or question…")
        self._input.setFont(px_font(13))
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: transparent; color: {C.WHITE};
                border: none; padding: 0;
                selection-background-color: {C.PRI_GHO};
            }}
        """)
        self._input.returnPressed.connect(self._send)
        row.addWidget(self._input, stretch=1)

        send = IconButton("send", 32)
        send.setAccessibleName("Send message")
        send.setAccessibleDescription("Send the text in the message field to the active assistant.")
        send.setToolTip("Send  [Enter]")
        send.clicked.connect(self._send)
        row.addWidget(send)
        return box

    def _build_content_panel(self) -> QWidget:
        """
        Panel below the HUD — shows search results, news, briefings, reviews.
        Hidden by default; appears when show_content() is called.
        """
        w = HoloPanel("BRIEFING", "")
        w.setAccessibleName("Briefing panel")
        w.setAccessibleDescription("Read-only search results, news, documents and assistant briefings.")
        w.setObjectName("ContentPanel")
        w.hide()
        # The panel paints its own title and time; these stand in for the
        # labels that used to hold them, so everything that sets them still does.
        self._content_title_lbl = PanelText(w, "title")
        self._content_ts_lbl = PanelText(w, "code")

        dismiss = IconButton("close", 22)
        dismiss.setAccessibleName("Dismiss briefing panel")
        dismiss.setAccessibleDescription("Close the current briefing and return to the main HUD.")
        dismiss.setToolTip("Dismiss")
        dismiss.clicked.connect(w.hide)
        w.add_header_widget(dismiss)

        self._content_display = QTextEdit()
        self._content_display.setAccessibleName("Briefing content")
        self._content_display.setAccessibleDescription("Read-only search results, news, documents and assistant briefings.")
        self._content_display.setReadOnly(True)
        self._content_display.setFont(px_font(13))
        self._content_display.setMinimumHeight(60)
        self._content_display.setFrameShape(QFrame.Shape.NoFrame)
        self._content_display.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._content_display.setStyleSheet(f"""
            QTextEdit {{
                background: transparent;
                color: {C.TEXT};
                border: none;
                selection-background-color: {C.PRI_GHO};
            }}
        """ + scroll_css())
        w.body.addWidget(self._content_display)

        self._runtime_restart_btn = QPushButton("↻  RESTART BATMAN")
        self._runtime_restart_btn.setAccessibleName("Restart BATMAN after runtime cleanup")
        self._runtime_restart_btn.setAccessibleDescription("Start a fresh BATMAN process after the stopped runtime has been cleaned up.")
        self._runtime_restart_btn.setFixedHeight(34)
        self._runtime_restart_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._runtime_restart_btn.setStyleSheet(f"""
            QPushButton {{
                color: {C.BG}; background: {C.PRI};
                border: none; border-radius: 5px; padding: 5px 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {C.WHITE}; }}
            QPushButton:disabled {{ color: {C.TEXT_DIM}; background: {C.BG}; }}
        """)
        self._runtime_restart_btn.setToolTip(
            "Start a fresh BATMAN process after the stopped runtime has been cleaned up"
        )
        self._runtime_restart_btn.clicked.connect(self._request_runtime_restart)
        self._runtime_restart_btn.hide()
        w.body.addWidget(self._runtime_restart_btn)

        self._runtime_shutdown_retry_btn = QPushButton("↻  RETRY SHUTDOWN")
        self._runtime_shutdown_retry_btn.setAccessibleName("Retry BATMAN shutdown")
        self._runtime_shutdown_retry_btn.setAccessibleDescription("Retry cleanup after a background task or routine has stopped.")
        self._runtime_shutdown_retry_btn.setFixedHeight(34)
        self._runtime_shutdown_retry_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._runtime_shutdown_retry_btn.setStyleSheet(self._runtime_restart_btn.styleSheet())
        self._runtime_shutdown_retry_btn.setToolTip(
            "Retry cleanup after a background task or routine has stopped"
        )
        self._runtime_shutdown_retry_btn.clicked.connect(self._request_runtime_shutdown_retry)
        self._runtime_shutdown_retry_btn.hide()
        w.body.addWidget(self._runtime_shutdown_retry_btn)
        return w

    def _reveal_below_hud(self, panel: QWidget, want: int) -> None:
        """Show a panel under the HUD at a usable height.

        Checked every time, not only the first: showing the quiz gives the
        content panel a height of 0 while leaving it "visible", so the next
        search result, review or finished task landed in a panel nobody could
        see."""
        panel.show()
        split = self._center_split
        idx = split.indexOf(panel)
        sizes = split.sizes()
        if idx < 0 or sizes[idx] >= 60:
            return
        total = sum(sizes) or split.height()
        new = [0] * len(sizes)
        new[0] = max(total - want, 120)
        new[idx] = want
        split.setSizes(new)

    def _show_runtime_failure(self, error_type: str):
        """Show the stopped-runtime notice and its explicit restart action."""
        safe_type = str(error_type or "RuntimeError")[:80]
        self._show_content(
            "Assistant runtime stopped",
            "The assistant stopped after a non-transient failure.\n"
            f"Error type: {safe_type}\n"
            "Automatic retry is paused. Review the terminal/error log and "
            "configuration before restarting."
        )
        self._runtime_restart_btn.setEnabled(True)
        self._runtime_restart_btn.show()

    def allow_runtime_close(self) -> None:
        """Permit a later close event after runtime and owned resources stop."""
        self._runtime_close_allowed = True
        self._close_request_pending = False
        self._shutdown_retry_pending = False

    def _show_runtime_shutdown_retry(self) -> None:
        """Keep the window available until owned background resources stop."""
        self._shutdown_retry_pending = True
        self._runtime_close_allowed = False
        self._runtime_shutdown_retry_btn.setEnabled(True)
        self._runtime_shutdown_retry_btn.show()

    def _request_runtime_shutdown_retry(self) -> None:
        callback = getattr(self, "on_runtime_shutdown_retry", None)
        if not callable(callback):
            self._log.append_log(
                "ERR: Shutdown retry is unavailable because the runtime controller is not ready."
            )
            return
        self._runtime_shutdown_retry_btn.setEnabled(False)
        callback()

    def _request_runtime_restart(self):
        """Ask the app controller to perform a clean process handoff."""
        callback = getattr(self, "on_runtime_restart", None)
        if not callable(callback):
            self._log.append_log(
                "ERR: Restart is unavailable because the runtime controller is not ready."
            )
            return
        self._runtime_restart_btn.setEnabled(False)
        callback()

    def _show_content(self, title: str, text: str):
        """Slot — runs on Qt main thread. Updates and shows the content panel."""
        import time as _time
        # The panel opens below the head, so the head looks down at it. It is a
        # tiny thing that answers "did that land?" before you read a word.
        self.hud.glance(0.0, -0.85, hold=1.3)
        # Only the app's own label is upper-cased ("NEWS — …"); what follows the
        # dash is a search or a name in the user's language, and str.upper()
        # applies English rules to it (Turkish "istanbul" -> "ISTANBUL").
        label, dash, rest = str(title or "").partition(" — ")
        self._content_title_lbl.setText((label.upper() + dash + rest)[:48])
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        self._content_display.setPlainText(text)
        self._content_display.moveCursor(
            self._content_display.textCursor().MoveOperation.Start
        )
        self._reveal_below_hud(self._content_panel, 220)

    # ── the coding agent, live ───────────────────────────────────────────────
    # The panel under the head shows a coding job while it runs: what was asked,
    # the plan, every file with its state, and the steps as they happen. Drawn
    # from a snapshot the job publishes on every step, so this slot never reads
    # anything a worker thread is still changing.
    _JOB_STATES = {
        "waiting": ("TEXT_DIM", "○"), "writing": ("PRI", "✎"),
        "done": ("GREEN", "✓"), "fixing": ("ACC2", "↻"),
        "skipped": ("TEXT_DIM", "–"), "failed": ("RED", "✕"),
        "broken": ("RED", "!"),
    }
    _JOB_PHASES = ("reading", "planning", "writing", "checking", "testing")

    def _show_code_job(self, job: dict):
        """Slot — Qt main thread. Draws the coding agent's progress."""
        import time as _time
        if not job:
            return
        e = self._esc
        col = lambda name: getattr(C, name, C.TEXT)
        status = job.get("status", "")
        finished = job.get("finished")
        took = (finished or _time.time()) - job.get("started", _time.time())

        # Phase strip: where in the job it is, readable at a glance.
        strip = []
        phases = list(job.get("phases") or self._JOB_PHASES)
        here = phases.index(status) if status in phases else (
            len(phases) if finished else -1)
        for i, ph in enumerate(phases):
            c = C.GREEN if i < here else (C.PRI if i == here else C.TEXT_DIM)
            mark = "●" if i <= here else "○"
            strip.append(f'<span style="color:{c};">{mark} {ph.upper()}</span>')
        if finished:
            fin = C.GREEN if status == "done" else (C.RED if status == "failed" else C.ACC2)
            strip.append(f'<span style="color:{fin};"><b>● {e(status.upper())}</b></span>')

        parts = [f'<div style="color:{C.TEXT}; font-family:Courier New;">',
                 f'<div style="color:{C.TEXT_DIM};">{"  ".join(strip)}'
                 f'&nbsp;&nbsp;·&nbsp;&nbsp;{took:.0f}s</div>',
                 f'<div style="margin-top:6px;"><span style="color:{C.TEXT_DIM};">'
                 f'REQUEST&nbsp;</span>{e(job.get("request", ""))}</div>']
        if job.get("summary"):
            parts.append(
                f'<div style="color:{C.WHITE}; border-left:2px solid {C.PRI};'
                f' padding-left:8px; margin:8px 0;">{e(job["summary"])}</div>')
        files = job.get("files") or {}
        if files:
            parts.append(f'<div style="color:{C.TEXT_DIM}; margin-top:4px;">FILES</div>')
            for path, f in files.items():
                cname, mark = self._JOB_STATES.get(f.get("state", ""), ("TEXT_DIM", "·"))
                verb = "new " if f.get("action") == "create" else ""
                parts.append(
                    f'<div><span style="color:{col(cname)};">{mark}</span>&nbsp;'
                    f'<span style="color:{C.WHITE};">{e(path)}</span>&nbsp;'
                    f'<span style="color:{C.TEXT_DIM};">{verb}{e(f.get("what", ""))[:110]}'
                    f'</span></div>')
        # Newest first, so the latest step sits under the plan and the whole
        # state of the job is visible without scrolling in a 220-pixel panel.
        steps = job.get("steps") or []
        if steps:
            parts.append(f'<div style="color:{C.TEXT_DIM}; margin-top:8px;">'
                         f'STEPS — newest first</div>')
            for t, msg in reversed(steps[-14:]):
                parts.append(f'<div><span style="color:{C.TEXT_DIM};">{float(t):6.1f}s'
                             f'</span>&nbsp;{e(msg)}</div>')
        parts.append("</div>")

        # Only the app's own label is upper-cased — the folder name after the
        # dash is the user's, in their language (see _show_content).
        title = (f"CODE AGENT — {job.get('folder', '')} · {job.get('model', '')}")[:48]
        first = self._content_title_lbl.text() != title
        self._content_title_lbl.setText(title)
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        bar = self._content_display.verticalScrollBar()
        keep = 0 if first else bar.value()
        self._content_display.setHtml("".join(parts))
        # setHtml jumps to the top; put the reader back where they were.
        bar.setValue(keep)
        if first:
            self.hud.glance(0.0, -0.85, hold=1.3)
        self._reveal_below_hud(self._content_panel, 260)

    # ── document review ──────────────────────────────────────────────────────
    # Rendered as rich text into the content panel that already exists, rather
    # than into a panel of its own. A review is read, not clicked, so QTextEdit
    # gives scrolling, selection and copy for nothing, and the HUD gains no
    # widget it has to lay out. Severity decides colour and order here because
    # that is presentation; the plugin supplies no styling and knows no palette,
    # which is also what lets a re-theme repaint a review correctly.

    # Severity is marked by a symbol and a colour, not by a word. The findings
    # themselves are in the user's language, and "[SERIOUS]" sitting inside a
    # Turkish sentence is the kind of seam this project tries not to have —
    # while translating the tag would mean a table per language, which is worse.
    # A shape carries it in every language, and shape plus colour still reads
    # for someone who cannot separate red from amber. What the marks mean
    # arrives the way everything else does: JARVIS says it out loud.
    _REVIEW_MARKS = {"serious": ("RED", "▲"), "caution": ("ACC2", "●"), "note": ("PRI_DIM", "·")}

    @staticmethod
    def _esc(s) -> str:
        return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace("\n", "<br>"))

    def _show_review(self, title: str, summary: str, findings, unclear):
        """Slot — Qt main thread. Lays a document review into the content panel."""
        e = self._esc
        parts = [f'<div style="color:{C.TEXT}; font-family:{DISPLAY_CSS}; font-size:13px;">']

        if summary:
            parts.append(
                f'<div style="color:{C.WHITE}; border-left:2px solid {C.PRI};'
                f' padding-left:8px; margin-bottom:10px;">{e(summary)}</div>')

        for f in (findings or []):
            key, mark = self._REVIEW_MARKS.get(f.get("severity"), ("PRI_DIM", "·"))
            colour = getattr(C, key)
            parts.append(f'<div style="margin-bottom:11px;">')
            parts.append(
                f'<span style="color:{colour}; font-weight:bold;">{mark}</span> '
                f'<span style="color:{C.WHITE}; font-weight:bold;">'
                f'{e(f.get("heading"))}</span>')
            if f.get("detail"):
                parts.append(f'<div style="margin-left:12px;">{e(f["detail"])}</div>')
            if f.get("quote"):
                # The document's own wording, visually separated from the
                # explanation so the two are never mistaken for each other.
                parts.append(
                    f'<div style="margin-left:12px; color:{C.TEXT_DIM};'
                    f' border-left:1px solid {C.BORDER}; padding-left:7px;">'
                    f'&ldquo;{e(f["quote"])}&rdquo;</div>')
            if f.get("suggestion"):
                parts.append(
                    f'<div style="margin-left:12px; color:{C.PRI};">'
                    f'&rarr; {e(f["suggestion"])}</div>')
            parts.append('</div>')

        if unclear:
            parts.append(
                f'<div style="margin-top:6px; border-top:1px solid {C.BORDER};'
                f' padding-top:7px; color:{C.TEXT_MED};">'
                'The document does not settle:</div>')
            for u in unclear:
                parts.append(
                    f'<div style="margin-left:12px; color:{C.TEXT_MED};">'
                    f'&middot; {e(u)}</div>')
        parts.append('</div>')

        import time as _time
        self.hud.glance(0.0, -0.85, hold=1.3)
        # Left as written, not upper-cased. The other content-panel titles are
        # the app's own English labels, but this one is the document's name in
        # the user's language, and str.upper() applies English casing rules to
        # it: Turkish "Sözleşmesi" comes back "SÖZLEŞMESI", having lost the
        # dotted capital İ. Python has no locale-aware upper to reach for, and
        # imposing one language's rules on all of them is the bug, not the fix.
        self._content_title_lbl.setText((title or "Document")[:48])
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        self._content_display.setHtml("".join(parts))
        self._content_display.moveCursor(
            self._content_display.textCursor().MoveOperation.Start)
        self._reveal_below_hud(self._content_panel, 260)

    # ── quiz panel ───────────────────────────────────────────────────────────
    # An interactive twin of the content panel. The plugin only ever hands over
    # questions; everything about asking, marking and reporting happens here,
    # and the finished result is pushed back into the conversation the same way
    # a dropped file is — as a message JARVIS reads and responds to. That keeps
    # the tool call short (it returns the moment the board is up) and leaves the
    # talking to the assistant, in the user's own language.

    def _quiz_btn(self, text: str, primary: bool = False) -> QPushButton:
        b = QPushButton(text)
        b.setAccessibleName(text.strip())
        b.setAccessibleDescription("Activate this primary quiz action." if primary else "Select this quiz answer option.")
        b.setFont(px_font(12, QFont.Weight.DemiBold if primary else QFont.Weight.Normal,
                          spacing=1.0 if primary else 0.0))
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(30)
        b.setStyleSheet(btn_css("primary" if primary else "dim"))
        return b

    def _build_quiz_panel(self) -> QWidget:
        w = HoloPanel("QUIZ", "")
        w.setAccessibleName("Interactive quiz panel")
        w.setAccessibleDescription("Question-based quiz. The current question and progress are announced as the quiz advances.")
        w.setObjectName("QuizPanel")
        w.hide()
        self._quiz_title_lbl = PanelText(w, "title")
        self._quiz_count_lbl = PanelText(w, "code")

        quit_btn = IconButton("close", 22)
        quit_btn.setAccessibleName("Close quiz panel")
        quit_btn.setAccessibleDescription("Close the quiz and return to the main HUD.")
        quit_btn.setToolTip("Dismiss")
        quit_btn.clicked.connect(self._hide_quiz)
        w.add_header_widget(quit_btn)

        lay = w.body
        lay.setSpacing(8)

        self._quiz_q_lbl = QLabel("")
        self._quiz_q_lbl.setAccessibleName("Current quiz question")
        self._quiz_q_lbl.setAccessibleDescription("The question currently awaiting an answer.")
        self._quiz_q_lbl.setWordWrap(True)
        self._quiz_q_lbl.setFont(px_font(15))
        self._quiz_q_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        lay.addWidget(self._quiz_q_lbl)

        self._quiz_answers = QWidget()
        self._quiz_answers.setAccessibleName("Quiz answer choices")
        self._quiz_answers.setAccessibleDescription("Choose one of the available answers or enter a free-text response.")
        self._quiz_answers.setStyleSheet("background: transparent;")
        self._quiz_answers_lay = QVBoxLayout(self._quiz_answers)
        self._quiz_answers_lay.setContentsMargins(0, 2, 0, 0)
        self._quiz_answers_lay.setSpacing(5)
        lay.addWidget(self._quiz_answers)

        self._quiz_note_lbl = QLabel("")
        self._quiz_note_lbl.setAccessibleName("Quiz feedback")
        self._quiz_note_lbl.setAccessibleDescription("Feedback about the submitted quiz answer.")
        self._quiz_note_lbl.setWordWrap(True)
        self._quiz_note_lbl.setFont(px_font(12))
        self._quiz_note_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._quiz_note_lbl.hide()
        lay.addWidget(self._quiz_note_lbl)

        foot = QHBoxLayout()
        foot.addStretch()
        self._quiz_next_btn = self._quiz_btn("NEXT  →", primary=True)
        self._quiz_next_btn.setAccessibleName("Next quiz question")
        self._quiz_next_btn.setAccessibleDescription("Move to the next quiz question after reviewing the current feedback.")
        self._quiz_next_btn.setFixedWidth(120)
        self._quiz_next_btn.clicked.connect(self._quiz_next)
        self._quiz_next_btn.hide()
        foot.addWidget(self._quiz_next_btn)
        lay.addLayout(foot)

        self._quiz = None
        return w

    def _show_quiz(self, topic: str, questions, grader=None):
        """Slot — Qt main thread. Puts a fresh quiz on the board."""
        if not questions:
            return
        self._quiz = {
            "topic": topic or "",
            "questions": list(questions),
            "grader": grader,
            "i": 0,
            "results": [],
            "answered": False,
        }
        self._quiz_title_lbl.setText((topic or "quiz").upper()[:48])
        self.hud.glance(0.0, -0.85, hold=1.3)
        self._reveal_below_hud(self._quiz_panel, 250)
        self._quiz_render()

    def _hide_quiz(self):
        self._quiz = None
        self._quiz_panel.hide()

    def _quiz_clear_answers(self):
        while self._quiz_answers_lay.count():
            item = self._quiz_answers_lay.takeAt(0)
            child = item.widget()
            if child is not None:
                child.setParent(None)
                child.deleteLater()

    def _quiz_render(self):
        q = self._quiz["questions"][self._quiz["i"]]
        n, total = self._quiz["i"] + 1, len(self._quiz["questions"])
        self._quiz_count_lbl.setText(f"{n} / {total}")
        self._quiz_panel.setAccessibleDescription(f"Quiz progress: question {n} of {total}.")
        self._quiz_q_lbl.setText(q.get("question", ""))
        self._quiz_q_lbl.setAccessibleDescription(f"Question {n} of {total}. {q.get('question', '')}")
        self._quiz_note_lbl.hide()
        self._quiz_next_btn.hide()
        self._quiz["answered"] = False
        self._quiz_clear_answers()

        opts = q.get("options") or []
        if opts:
            for text in opts:
                b = self._quiz_btn("   " + text)
                b.clicked.connect(lambda _=False, t=text: self._quiz_submit(t))
                self._quiz_answers_lay.addWidget(b)
        else:
            row = QWidget(); row.setStyleSheet("background: transparent;")
            h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(6)
            field = QLineEdit()
            field.setAccessibleName("Your quiz answer")
            field.setAccessibleDescription("Enter a free-text answer, then press Enter or activate Answer.")
            field.setFont(hud_font(9))
            field.setPlaceholderText("your answer")
            field.setStyleSheet(f"""
                QLineEdit {{
                    background: {C.PANEL2}; color: {C.WHITE};
                    border: 1px solid {C.BORDER}; border-radius: 2px; padding: 4px 7px;
                }}
                QLineEdit:focus {{ border-color: {C.PRI_DIM}; }}
            """)
            send = self._quiz_btn("ANSWER", primary=True)
            send.setAccessibleName("Submit quiz answer")
            send.setAccessibleDescription("Submit the text entered in the quiz answer field.")
            send.setFixedWidth(90)
            field.returnPressed.connect(lambda: self._quiz_submit(field.text()))
            send.clicked.connect(lambda: self._quiz_submit(field.text()))
            h.addWidget(field, stretch=1)
            h.addWidget(send)
            self._quiz_answers_lay.addWidget(row)
            field.setFocus()

    def _quiz_submit(self, given: str):
        if self._quiz is None or self._quiz["answered"]:
            return
        self._quiz["answered"] = True
        q = self._quiz["questions"][self._quiz["i"]]
        grader = self._quiz.get("grader")
        verdict = None
        if callable(grader):
            try:
                verdict = grader(q, given)
            except Exception:
                verdict = None
        self._quiz["results"].append({
            "question": q.get("question", ""),
            "type": q.get("type", ""),
            "given": str(given or "").strip(),
            "answer": q.get("answer", ""),
            "correct": verdict,
        })

        for i in range(self._quiz_answers_lay.count()):
            wdg = self._quiz_answers_lay.itemAt(i).widget()
            if wdg is not None:
                wdg.setEnabled(False)

        if verdict is True:
            mark, colour = "✓  correct", C.GREEN
        elif verdict is False:
            mark, colour = "✕  " + str(q.get("answer", "")), C.RED
        else:
            # Open answers and near-miss gap-fills are JARVIS's to judge. Saying
            # so is honest; marking it wrong here would be a guess.
            mark, colour = "…  noted — I'll go over this one with you", C.ACC2
        note = q.get("note") or ""
        self._quiz_note_lbl.setText(mark + (("\n" + note) if note else ""))
        self._quiz_note_lbl.setStyleSheet(f"color: {colour}; background: transparent;")
        self._quiz_note_lbl.show()

        last = self._quiz["i"] >= len(self._quiz["questions"]) - 1
        self._quiz_next_btn.setText("FINISH  →" if last else "NEXT  →")
        self._quiz_next_btn.show()
        self._quiz_next_btn.setFocus()

    def _quiz_next(self):
        if self._quiz is None:
            return
        if self._quiz["i"] >= len(self._quiz["questions"]) - 1:
            self._quiz_finish()
        else:
            self._quiz["i"] += 1
            self._quiz_render()

    def _quiz_finish(self):
        if self._quiz is None:
            return
        topic = self._quiz["topic"]
        results = self._quiz["results"]
        right = sum(1 for r in results if r["correct"] is True)
        unsure = sum(1 for r in results if r["correct"] is None)
        total = len(results)
        self._quiz_panel.hide()
        self._quiz = None

        self._log.append_log(f"QUIZ: {topic or 'quiz'} — {right}/{total} correct")

        # Hand it back to JARVIS as a message, not as a tool return: the tool
        # call ended minutes ago. This is the same channel a dropped file uses.
        lines = [f"[QUIZ_DONE] topic={topic or 'general'} | "
                 f"auto-marked {right}/{total} correct"
                 + (f", {unsure} still need your marking" if unsure else "")]
        for i, r in enumerate(results, 1):
            state = ("correct" if r["correct"] is True
                     else "wrong" if r["correct"] is False else "NEEDS MARKING")
            lines.append(
                f"{i}. [{r['type']}] {r['question']} | they answered: "
                f"{r['given'] or '(blank)'} | expected: {r['answer']} | {state}")
        lines.append(
            "Mark every question flagged NEEDS MARKING yourself — accept an answer "
            "that means the same thing. Then tell them how they did in their own "
            "language: the score, what they got wrong and why, in a couple of "
            "sentences. Offer another round only if it fits. "
            "Remember something only if it would still matter next week — that they "
            "are working through a subject, or keep missing the same thing. A score "
            "from one session is not worth a memory, and a memory per quiz would "
            "bury the things that are.")
        msg = "\n".join(lines)
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def _build_footer(self) -> QWidget:
        """The dock: status on the left, the round buttons in the middle,
        the shortcuts on the right. The two drawers are split by how often a
        thing is touched: the ones you set once behind SETUP, the everyday
        switches behind CONTROLS."""
        dock = Dock()
        self._dock = dock
        self._drawer_btn = dock.add_button(DockButton("gear", "SETUP"))
        self._drawer_btn.setCheckable(True)
        self._drawer_btn.setToolTip("Setup — things you set once")
        self._drawer_btn.clicked.connect(self._toggle_drawer)
        self._ctrl_btn = dock.add_button(DockButton("sliders", "CONTROLS"))
        self._ctrl_btn.setCheckable(True)
        self._ctrl_btn.setToolTip("Controls — the everyday switches")
        self._ctrl_btn.clicked.connect(self._toggle_controls)
        b = dock.add_button(DockButton("look", "LOOK"))
        b.setToolTip("Appearance — colour, centre, panels, motion")
        b.clicked.connect(self._open_appearance)
        b = dock.add_button(DockButton("plug", "PLUGINS"))
        b.setToolTip("Plugins")
        b.clicked.connect(self._open_plugin_manager)
        b = dock.add_button(DockButton("chip", "MEMORY"))
        b.setToolTip("What the assistant remembers")
        b.clicked.connect(self._open_memory_panel)
        self._fs_btn = dock.add_button(DockButton("expand", "SCREEN"))
        self._fs_btn.setToolTip("Fullscreen  [F11]")
        self._fs_btn.clicked.connect(self._toggle_fullscreen)
        dock.finish()
        self._status_strip = dock
        dock.set_right("F4 MUTE  ·  F11 FULLSCREEN  ·  ESC INTERRUPT")
        self._refresh_status_strip()
        return dock

    # ── Mark 58: modules, lines to the core, start-up, appearance ────────────
    def _modules(self):
        """(look key, panel, side) for every panel that stands round the core."""
        out = []
        for key, name in (("systems", "_sys_panel"), ("windows", "_apps_panel"),
                          ("network", "_net_panel"), ("status", "_status_panel"),
                          ("tasks", "_tasks_panel")):
            if hasattr(self, name):
                out.append((key, getattr(self, name), "left"))
        for name in ("_comm_panel", "_cmd_panel"):
            if hasattr(self, name):
                out.append(("", getattr(self, name), "right"))
        return out

    def _update_connectors(self) -> None:
        try:
            root = self.centralWidget()
            if not isinstance(root, HudRoot):
                return
            hud = self.hud
            showing = (LOOK.hud and hud.isVisible()
                       and self._hud_cam_stack.currentWidget() is hud)
            if not showing:
                root.set_geometry_hints([], None)
                hud.set_connectors([])
                return
            gx, gy, r = hud.core_geometry()
            off = hud.mapTo(root, QPoint(0, 0))
            cx, cy = gx + off.x(), gy + off.y()
            R = r * (1.18 if hud.hud_style == "deck" else 1.05)
            lines = []
            for _key, panel, side in self._modules():
                if not panel.isVisible() or panel.height() < 40:
                    continue
                n = panel.node_point()
                q = panel.mapTo(root, QPoint(int(n.x()), int(n.y())))
                lines.append(connector(QPointF(q), -1 if side == "left" else 1, cx, cy, R))
            root.set_geometry_hints(lines, (cx, cy, r))
            hud.set_connectors([[QPointF(pt.x() - off.x(), pt.y() - off.y()) for pt in l]
                                for l in lines])
        except Exception as e:
            print(f"[HUD] lines to the core not drawn: {e}")

    def _start_boot(self) -> None:
        try:
            self.hud.start_boot()
            i = 0
            for _key, panel, _side in self._modules():
                if panel.isVisible():
                    panel.start_reveal(180 + i * 120)
                    i += 1
        except Exception as e:
            print(f"[HUD] start-up build skipped: {e}")

    def _on_look_changed(self, key: str) -> None:
        self._fit_side_columns()
        root = self.centralWidget()
        root.update()
        for w in root.findChildren(QWidget):
            w.update()
        QTimer.singleShot(0, self._update_connectors)

    def _open_appearance(self) -> None:
        if self._appearance_overlay is not None:
            try:
                self._appearance_overlay.hide()
                self._appearance_overlay.deleteLater()
            except RuntimeError:
                pass
        self._close_setup()
        self._close_controls()
        cfg = _read_full_config()
        ov = AppearanceOverlay(self.hud.hud_style, cfg.get("ui_color", "") or DEFAULT_UI_COLOR,
                               parent=self.centralWidget())
        ov.centre_picked.connect(self._set_hud_style)
        ov.accent_picked.connect(self._set_accent)
        ov.custom_colour.connect(self._open_customize)
        ov.avatar_creator_requested.connect(self._open_avatar_creator)
        ov.closed.connect(lambda o=ov: self._appearance_closed(o))
        self._appearance_overlay = ov
        self._centre_overlay(ov)

    def _open_workspace(self) -> None:
        """Show what has been dropped into the workspace. The screen files nothing on its own."""
        from gui.workspace_screen import WorkspaceScreen
        screen = WorkspaceScreen(workspace=self._workspace_store(), parent=self)
        self._workspace_screen = screen
        screen.show()

    def _workspace_store(self):
        """The one workspace of this install, kept with the app's own data."""
        from core import multimodal
        from core.paths import config_dir
        return multimodal.Workspace(Path(config_dir()) / "workspace")

    def _file_into_workspace(self, path) -> None:
        """File a dropped file. A file that cannot be filed is reported, never half-filed."""
        try:
            from core.multimodal import file_into
            file_into(self._workspace_store(), path)
        except Exception as exc:                          # noqa: BLE001 — the drop still works
            try:
                self._log.append_log(f"ERR: workspace — {exc}")
            except Exception:                              # noqa: BLE001
                pass

    def _open_quality(self) -> None:
        """Score the last reply against the person's own cases. It settles nothing for them."""
        from gui.quality_screen import QualityScreen
        answer, cases_path = "", None
        try:
            from core.paths import config_dir
            from core.quality_eval import CASES_FILE
            cases_path = Path(config_dir()) / CASES_FILE
            from core.runtime_identity import runtime_profile
            registry = getattr(self, "_assistant_session_registry", None)
            if registry is not None:
                sessions = registry.list_sessions(profile_id=runtime_profile().id)
                if sessions:
                    for message in reversed(list(sessions[0].messages)):
                        role = getattr(message, "role", "")
                        if role in ("assistant", "model"):
                            answer = getattr(message, "content", "") or ""
                            break
        except Exception as exc:                          # noqa: BLE001 — the screen still opens
            self._log.append_log(f"ERR: could not read the last answer — {exc}")
        screen = QualityScreen(cases_path=cases_path, answer=answer, parent=self)
        self._quality_screen = screen
        screen.show()

    def _open_compress(self) -> None:
        """Fold the conversation the app is holding, with the originals archived first."""
        from gui.compress_screen import CompressScreen
        messages, archive = [], None
        try:
            from core.runtime_identity import runtime_profile
            profile = runtime_profile()
            registry = getattr(self, "_assistant_session_registry", None)
            if registry is not None:
                sessions = registry.list_sessions(profile_id=profile.id)
                if sessions:
                    messages = list(sessions[0].messages)
                    from core.paths import config_dir
                    archive = Path(config_dir()) / "conversation-archive" / (
                        f"{sessions[0].session_id}.json")
        except Exception as exc:                          # noqa: BLE001 — the screen still opens
            self._log.append_log(f"ERR: could not read the conversation — {exc}")

        def save_summary(text: str) -> None:
            from memory.memory_manager import save_session_summary
            save_session_summary(text)

        screen = CompressScreen(messages=messages, archive_path=archive,
                                on_summary=save_summary, parent=self)
        self._compress_screen = screen
        screen.show()

    def _open_cost(self) -> None:
        """Say where the words go and whether the price is known - from facts, not estimates."""
        from gui.cost_screen import CostScreen
        base_url, model = "", ""
        try:
            from core.llm_client import get_llm_settings
            base_url, model = get_llm_settings()
        except Exception as exc:                          # noqa: BLE001 — the screen still opens
            self._log.append_log(f"ERR: could not read the model settings — {exc}")
        screen = CostScreen(base_url=base_url, model=model, parent=self)
        self._cost_screen = screen
        screen.show()

    def _open_offline(self) -> None:
        """Say what works without a connection, from a real attempt rather than a guess."""
        from gui.offline_screen import OfflineScreen
        screen = OfflineScreen(parent=self)
        self._offline_screen = screen
        screen.show()

    def _open_machine(self) -> None:
        """Say what this machine can carry, and what that would switch off."""
        from gui.machine_screen import MachineScreen
        screen = MachineScreen(parent=self)
        self._machine_screen = screen
        screen.show()

    def _open_tabs_screen(self) -> None:
        """Show the tabs the controlled browser has open; opening one is not this screen's job."""
        from gui.browser_tabs_screen import BrowserTabsScreen
        screen = BrowserTabsScreen(parent=self)
        self._browser_tabs_screen = screen
        screen.show()

    def _open_assistant_list(self) -> None:
        """Show every assistant there is. Creating one stays in the header's own dialog."""
        from gui.assistant_list_screen import AssistantListScreen
        screen = AssistantListScreen(parent=self)
        self._assistant_list_screen = screen
        screen.show()

    def _open_avatar_check(self) -> None:
        """Read an avatar file back and name what a rig would miss."""
        from gui.avatar_check_screen import AvatarCheckScreen
        screen = AvatarCheckScreen(parent=self)
        self._avatar_check_screen = screen
        screen.show()

    def _open_permissions(self) -> None:
        """Every standing resource grant, and revoking one. It cannot grant."""
        from gui.permissions_screen import PermissionsScreen
        screen = PermissionsScreen(parent=self)
        self._permissions_screen = screen
        screen.show()

    def _open_log_check(self) -> None:
        """Read a log file back and name anything that should not have got into it."""
        from gui.log_check_screen import LogCheckScreen
        screen = LogCheckScreen(parent=self)
        self._log_check_screen = screen
        screen.show()

    def _open_update(self) -> None:
        """Check an update bundle and show the plan. It applies nothing."""
        from gui.update_screen import UpdateScreen
        screen = UpdateScreen(parent=self)
        self._update_screen = screen
        screen.show()

    def _open_developer_console(self) -> None:
        """Show the capability vocabulary and check a plugin folder without changing it."""
        from gui.developer_console import DeveloperConsole
        screen = DeveloperConsole(parent=self)
        self._developer_console = screen
        screen.show()

    def _open_wake(self) -> None:
        """Send the wake packet by the saved route, and never call a send a wake."""
        from gui.wake_screen import WakeScreen
        screen = WakeScreen(parent=self)
        self._wake_screen = screen
        screen.show()

    def _open_status(self) -> None:
        """Show the status board, built from the modules that own each fact."""
        from gui.status_screen import StatusScreen
        screen = StatusScreen(parent=self)
        self._status_screen = screen
        screen.show()

    def _open_workflows(self) -> None:
        """Show a workflow step by step, and say plainly that nothing here runs it."""
        from gui.workflow_screen import WorkflowScreen
        screen = WorkflowScreen(parent=self)
        self._workflow_screen = screen
        screen.show()

    def _open_continuity(self) -> None:
        """Show what the other device changed, and where the person was."""
        from gui.continuity_screen import ContinuityScreen, default_states
        local, remote = default_states()
        screen = ContinuityScreen(local, remote, parent=self)
        self._continuity_screen = screen
        screen.show()
        return None

    def _open_people(self) -> None:
        """Show the people on this machine, and let the person switch by clicking."""
        from gui.people_screen import PeopleScreen
        screen = PeopleScreen(parent=self)
        self._people_screen = screen
        screen.show()
        return None

    def _open_marketplace(self) -> None:
        """Show the automation catalogue: what it offers and what is already installed."""
        from gui.marketplace_screen import MarketplaceScreen
        screen = MarketplaceScreen(parent=self)
        self._marketplace_screen = screen
        screen.show()
        return None

    def _open_cloud_consent(self) -> None:
        """Show what a hosted model would take, and record the answer for one model."""
        from gui.cloud_consent_screen import CloudConsentScreen
        from core.assistant_profiles import initialize_profiles
        from core.active_profile import get_active_profile
        try:
            who = str(get_active_profile().get("id") or "alfred")
        except Exception:
            who = "alfred"
        screen = CloudConsentScreen(profile_id=who, parent=self)
        self._cloud_consent_screen = screen
        screen.show()

    def _open_copy_settings(self) -> None:
        """Copy one assistant's settings to another, without overwriting anything silently."""
        from gui.assistant_copy_screen import AssistantCopyScreen
        screen = AssistantCopyScreen(parent=self)
        self._copy_screen = screen
        screen.show()

    def _open_conflicts(self) -> None:
        """Show the contradictions in what the assistants were told, and settle none of them."""
        from gui.conflict_screen import ConflictScreen
        try:
            from core.assistant_profiles import initialize_profiles
            profiles = initialize_profiles()
        except Exception as exc:                          # noqa: BLE001 — the screen still opens
            self._log.append_log(f"ERR: could not read the assistants — {exc}")
            profiles = ()
        screen = ConflictScreen(profiles=profiles, parent=self)
        self._conflict_screen = screen
        screen.show()

    def _open_avatar_creator(self) -> None:
        from gui.avatar_creator import AvatarCreatorDialog
        dialog = AvatarCreatorDialog(self)
        dialog.use_as_hud.connect(self._show_full_body_avatar)
        dialog.exec()

    def _show_full_body_avatar(self, profile_id: str) -> None:
        from core.avatar_creator_installer import AvatarCreatorInstaller
        from core.avatar_creator_server import AvatarCreatorServer
        from core.avatar_model_store import AvatarModelStore
        from core.avatar_profiles import AvatarProfileStore
        from core.paths import config_dir
        from gui.avatar_creator import AvatarHudWidget, QWebEngineView
        if QWebEngineView is None:
            self._log.append_log("SYS: In-app full-body avatars require PyQt6-WebEngine.")
            return
        self._restore_holographic_head(clear_preference=True)
        server = None
        try:
            installer = AvatarCreatorInstaller()
            models = AvatarModelStore()
            if not models.has_model(profile_id):
                # Nothing is locked: open the studio for this assistant instead of refusing.
                self._open_avatar_creator()
                return
            if not installer.is_installed():
                raise RuntimeError("Avatar Studio is not available in this build.")
            server = AvatarCreatorServer(installer, models)
            server.start()
            models.set_hud_enabled(profile_id, True)
            url = server.preview_url(profile_id)
            expression = AvatarProfileStore(config_dir()).load(profile_id).expression
            widget = AvatarHudWidget(
                url, profile_id, self._hud_cam_stack, expression=expression
            )
            widget.set_state(getattr(self.hud, "state", "IDLE"))
            widget.set_speaking(bool(getattr(self.hud, "speaking", False)))
            widget.return_requested.connect(self._restore_holographic_head)
            self._avatar_hud_server = server
            self._avatar_hud_widget = widget
            self._avatar_hud_profile_id = profile_id
            self._hud_cam_stack.addWidget(widget)
            self._hud_cam_stack.setCurrentWidget(widget)
            self._log.append_log(f"SYS: {profile_id.upper()} full-body avatar is now the main HUD visual.")
        except Exception as exc:
            if server is not None:
                server.stop()
            self._log.append_log(f"ERR: Could not activate full-body avatar — {exc}")

    def _restore_holographic_head(self, clear_preference: bool = True) -> None:
        profile_id = self._avatar_hud_profile_id
        widget = self._avatar_hud_widget
        self._avatar_hud_widget = None
        self._avatar_hud_profile_id = None
        if widget is not None:
            if self._hud_cam_stack.indexOf(widget) >= 0:
                self._hud_cam_stack.setCurrentWidget(self.hud)
                self._hud_cam_stack.removeWidget(widget)
            widget.deleteLater()
        server = self._avatar_hud_server
        self._avatar_hud_server = None
        if server is not None:
            server.stop()
        if clear_preference and profile_id:
            try:
                from core.avatar_model_store import AvatarModelStore
                AvatarModelStore().set_hud_enabled(profile_id, False)
            except Exception as exc:
                self._log.append_log(f"ERR: Could not clear full-body HUD preference — {exc}")

    def _load_saved_full_body_avatar(self) -> None:
        try:
            from core.runtime_identity import runtime_profile
            from core.avatar_model_store import AvatarModelStore
            profile_id = runtime_profile().id
            models = AvatarModelStore()
            if not models.hud_enabled(profile_id):
                return
            if not models.has_model(profile_id):
                models.set_hud_enabled(profile_id, False)
                return
            self._show_full_body_avatar(profile_id)
        except Exception as exc:
            self._log.append_log(f"ERR: Could not restore saved full-body avatar — {exc}")

    def _appearance_closed(self, ov) -> None:
        self._appearance_overlay = None
        try:
            again = bool(ov.property("reopen"))
        except RuntimeError:
            again = False
        if again:
            QTimer.singleShot(0, self._open_appearance)

    def _set_hud_style(self, style: str) -> None:
        """Show the centre the person picked - and if that is the one already showing, move on.

        Ahmed, 31 Dec: he pressed FACE while FACE was already showing and nothing happened. The
        rule now lives in core.hud_centre.next_style, so a press always lands somewhere.
        """
        from core.hud_centre import label, next_style
        from memory.config_manager import get_hud_style, save_hud_style
        want = next_style(style, get_hud_style())
        save_hud_style(want)
        self.hud.hud_style = want
        self.hud.update()
        self._refresh_hud_btn()
        try:
            if self._appearance_overlay is not None:
                self._appearance_overlay.set_centre(want)
        except (AttributeError, RuntimeError):
            pass
        try:
            self._log.append_log(f"SYS: HUD centre — {label(want)}")
        except Exception:                                  # noqa: BLE001 — the log is not the point
            pass
        notice = self.hud.centre_notice()
        if notice:
            try:
                self._log.append_log(f"ERR: {notice}")
            except Exception:                              # noqa: BLE001
                pass
        QTimer.singleShot(0, self._update_connectors)

    def _set_accent(self, hx: str) -> None:
        self._preview_ui_color(hx)
        try:
            from memory.config_manager import update_config
            update_config(ui_color=hx.strip().lower())
        except Exception as e:
            self._log.append_log(f"ERR: Colour not saved — {e}")
        self._on_look_changed("accent")

    def _on_file_selected(self, path: str):
        self._current_file = path
        p    = Path(path)
        if p.is_file():
            self._file_into_workspace(path)
        cat  = _file_category(p)
        icon, _ = _FILE_ICONS.get(cat, _FILE_ICONS["unknown"])
        if cat == "folder":
            n = self._drop_zone._folder_files
            self._file_hint.setText(
                f"{icon}  {p.name}  ·  {n} files  ·  Tell {self._assistant_name} "
                f"what to change in it")
            self._log.append_log(f"FOLDER: {p.name} ({n} files) loaded")
            if self.on_text_command:
                msg = (
                    f"[FOLDER_UPLOADED] path={path} | name={p.name} | files={n} | "
                    f"Briefly tell the user the project folder '{p.name}' is loaded "
                    f"and that you can improve, fix or extend it with the coding "
                    f"model — ask what they want changed. When they say, call "
                    f"dev_agent with mode='improve' and their request as the "
                    f"description."
                )
                threading.Thread(target=self.on_text_command, args=(msg,),
                                 daemon=True).start()
            return
        size = _fmt_size(p.stat().st_size)
        self._file_hint.setText(f"{icon}  {p.name}  ·  {size}  ·  Tell {self._assistant_name} what to do with it")
        self._log.append_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            msg = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the file '{p.name}' "
                f"({size}) has been uploaded and ask what they'd like to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def notify_phone_connected(self) -> None:
        if self._remote_overlay and self._remote_overlay.isVisible():
            self._remote_overlay.mark_connected()

    def _open_remote(self):
        if not self.on_remote_clicked:
            self._log.append_log("SYS: Dashboard not running — remote unavailable.")
            return
        result = self.on_remote_clicked()
        if not result:
            self._log.append_log("SYS: Could not generate remote key.")
            return
        url    = result[0]
        key    = result[1]
        auto   = result[2] if len(result) >= 3 else ""
        manual = result[3] if len(result) >= 4 else url
        berr   = result[4] if len(result) >= 5 else ""
        if self._remote_overlay:
            try:
                self._remote_overlay._do_close()
            except RuntimeError:
                pass
        cw  = self.centralWidget()
        ow, oh = RemoteKeyOverlay._OW, RemoteKeyOverlay._OH
        ov  = RemoteKeyOverlay(url, key, auto_login_url=auto, manual_url=manual,
                               expiry_secs=600, parent=cw,
                               bind_error=berr)
        ov.set_new_key_callback(self.on_remote_clicked)
        ov.closed.connect(lambda: setattr(self, '_remote_overlay', None))
        self._show_popup(ov, ow, oh)
        self._remote_overlay = ov
        self._log.append_log(f"SYS: Remote key generated — manual: {manual or url}")

    # ── Auto-start ──────────────────────────────────────────────────────────────

    def _check_autostart(self) -> bool:
        """Returns True if auto-start is currently registered on this OS."""
        try:
            if _OS == "Windows":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
                try:
                    winreg.QueryValueEx(key, "JARVIS_AI")
                    return True
                except FileNotFoundError:
                    return False
                finally:
                    winreg.CloseKey(key)
            elif _OS == "Darwin":
                return (Path.home() / "Library" / "LaunchAgents"
                        / "com.jarvis.assistant.plist").exists()
            else:
                return (Path.home() / ".config" / "autostart" / "jarvis.desktop").exists()
        except Exception:
            return False

    def _toggle_autostart(self):
        currently_on = self._check_autostart()
        try:
            script = str(Path(__file__).resolve().parent.parent / "main.py")
            if _OS == "Windows":
                import winreg
                reg = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
                if currently_on:
                    winreg.DeleteValue(reg, "JARVIS_AI")
                else:
                    pythonw = Path(sys.executable).parent / "pythonw.exe"
                    exe = str(pythonw if pythonw.exists() else sys.executable)
                    winreg.SetValueEx(reg, "JARVIS_AI", 0, winreg.REG_SZ,
                                      f'"{exe}" "{script}"')
                winreg.CloseKey(reg)
            elif _OS == "Darwin":
                plist_dir = Path.home() / "Library" / "LaunchAgents"
                plist_dir.mkdir(parents=True, exist_ok=True)
                plist = plist_dir / "com.jarvis.assistant.plist"
                if currently_on:
                    plist.unlink(missing_ok=True)
                else:
                    plist.write_text(
                        '<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                        '<plist version="1.0"><dict>\n'
                        '  <key>Label</key><string>com.jarvis.assistant</string>\n'
                        '  <key>ProgramArguments</key><array>\n'
                        f'    <string>{sys.executable}</string>\n'
                        f'    <string>{script}</string>\n'
                        '  </array>\n'
                        '  <key>RunAtLoad</key><true/>\n'
                        '</dict></plist>\n'
                    )
            else:
                desk_dir = Path.home() / ".config" / "autostart"
                desk_dir.mkdir(parents=True, exist_ok=True)
                desk = desk_dir / "jarvis.desktop"
                if currently_on:
                    desk.unlink(missing_ok=True)
                else:
                    desk.write_text(
                        "[Desktop Entry]\n"
                        f"Name={self._assistant_name}\n"
                        f"Exec={sys.executable} {script}\n"
                        "Type=Application\nTerminal=false\n"
                        "X-GNOME-Autostart-enabled=true\n"
                    )
            enabled = not currently_on
            self._update_autostart_btn(enabled)
            self._log.append_log(
                f"SYS: Auto-start {'enabled' if enabled else 'disabled'}.")
        except Exception as e:
            self._log.append_log(f"ERR: Auto-start failed — {e}")

    def _update_autostart_btn(self, enabled: bool):
        if not hasattr(self, '_autostart_btn'):
            return
        self._autostart_btn.setText("◉  AUTO-START: ON" if enabled else "◉  AUTO-START: OFF")
        self._autostart_btn.setStyleSheet(btn_css("on" if enabled else "off"))

    def _set_unlock_pin(self):
        """The PIN that opens the lock screen another way (core/inputlock) -
        when Face Lock does not recognise the owner. Only its hash is kept."""
        from PyQt6.QtWidgets import QInputDialog, QLineEdit, QMessageBox
        from core import inputlock
        pw = QLineEdit.EchoMode.Password
        current = ""
        if inputlock.has_pin():
            current, ok = QInputDialog.getText(self, "Unlock PIN", "Your current PIN:", pw)
            if not ok:
                return
        pin, ok = QInputDialog.getText(
            self, "Unlock PIN",
            "A new PIN (at least 4 characters). It opens the lock screen when Face Lock "
            "does not recognise you:", pw)
        if not ok:
            return
        problem = inputlock.pin_problem(pin)
        if problem:
            QMessageBox.warning(self, "Unlock PIN", f"That PIN cannot be used: {problem}.")
            return
        again, ok = QInputDialog.getText(self, "Unlock PIN", "The same PIN again:", pw)
        if not ok:
            return
        if again.strip() != pin.strip():
            QMessageBox.warning(self, "Unlock PIN", "The two PINs are not the same. Nothing was changed.")
            return
        if inputlock.set_pin(pin, current):
            QMessageBox.information(self, "Unlock PIN", "Saved.")
        else:
            QMessageBox.warning(self, "Unlock PIN", "That is not your current PIN. Nothing was changed.")

    def _toggle_brief(self):
        from memory.config_manager import get_brief_enabled, save_brief_enabled
        new_val = not get_brief_enabled()
        save_brief_enabled(new_val)
        self._update_brief_btn(new_val)
        # The briefing is a routine now (core/routines); the switch drives it.
        try:
            from core.routines import desktop as _routines
            _routines.set_builtin_enabled("briefing", new_val)
        except Exception as e:
            print(f"[Routines] briefing switch not mirrored: {e}")

    # ── Wake word settings ───────────────────────────────────────────────────

    def _wake_state(self) -> dict:
        """Combined state for the two wake-word buttons. Readiness is a cheap,
        deterministic on-disk check now (see core.wake_word.is_ready), so there
        is nothing to cache — the button never flickers to a stale value."""
        if self.wake_get_state:
            try:
                s = self.wake_get_state()
                return {"ready": bool(s.get("ready")),
                        "enabled": bool(s.get("enabled")),
                        "awake": bool(s.get("awake"))}
            except Exception:
                pass
        # Before JarvisLive has wired its callback (drawer built at startup).
        ready, enabled = False, False
        try:
            from core.wake_word import is_ready
            from memory.config_manager import get_wake_word_enabled
            ready, enabled = is_ready(), get_wake_word_enabled()
        except Exception:
            pass
        return {"ready": ready, "enabled": enabled, "awake": True}

    def _refresh_wake_btns(self):
        if not hasattr(self, '_wake_btn'):
            return
        st = self._wake_state()
        _on, _off = btn_css("on"), btn_css("off")
        self._wake_btn.setEnabled(True)
        if not st["ready"]:
            self._wake_btn.setText("⬇  WAKE WORD: DOWNLOAD")
            self._wake_btn.setStyleSheet(_off)
            self._wake_sleep_btn.hide()
        elif st["enabled"]:
            self._wake_btn.setText("🎙  WAKE WORD: ON")
            self._wake_btn.setStyleSheet(_on)
            self._wake_sleep_btn.show()
            self._wake_sleep_btn.setText("😴  SLEEP NOW" if st["awake"] else "👂  WAKE NOW")
            self._wake_sleep_btn.setStyleSheet(_off)
        else:
            self._wake_btn.setText("🎙  WAKE WORD: OFF")
            self._wake_btn.setStyleSheet(_off)
            self._wake_sleep_btn.hide()

    def _refresh_talk_btns(self):
        """Repaint the push-to-talk row from the saved setting."""
        if not hasattr(self, "_ptt_btn"):
            return
        from core.hotkey import chord_label
        from memory.config_manager import get_push_to_talk_enabled

        ptt = get_push_to_talk_enabled()
        self._ptt_btn.setText(f"🎚  PUSH-TO-TALK: {chord_label()}" if ptt
                              else "🎚  PUSH-TO-TALK: OFF")
        self._ptt_btn.setStyleSheet(btn_css("on" if ptt else "off"))
        self._ptt_btn.setToolTip(
            "Microphone stays closed until you hold the key — nothing is sent "
            "while you are not holding it." if ptt
            else "Hold a key to talk instead of streaming the mic continuously.")

    def _refresh_hud_btn(self):
        from memory.config_manager import get_hud_style
        style = get_hud_style()
        # None of them is "off", so all read as active — this is a choice
        # between looks, not a switch with a disabled side. Each tap moves on.
        self._hud_btn.setText({"face": "🧑  HUD: ANIMATED FACE", "core": "◉  HUD: REACTOR CORE"}
                              .get(style, "◎  HUD: DECK CORE"))
        self._hud_btn.setStyleSheet(btn_css("choice"))
        self._hud_btn.setToolTip({
            "face": "An animated head that speaks your words and shows what JARVIS is "
                    "doing. Tap to switch to the reactor core.",
            "core": "A 3-D reactor core that turns with the state and moves with your "
                    "voice. Tap to switch to the deck core.",
        }.get(style, "Rings around the voice: cyan while listening, amber while speaking. "
                     "Tap to switch to the animated head."))

    def _toggle_hud_style(self):
        """Swap the centrepiece. Both objects stay in memory, so the change is
        instant and switching back costs nothing."""
        from memory.config_manager import HUD_STYLES, get_hud_style, save_hud_style
        now = get_hud_style()
        want = HUD_STYLES[(HUD_STYLES.index(now) + 1) % len(HUD_STYLES)] if now in HUD_STYLES else "deck"
        save_hud_style(want)
        try:
            self.hud.hud_style = want
            self.hud.update()
        except Exception:
            pass
        self._refresh_hud_btn()
        self._log.append_log({"face": "SYS: HUD switched to the animated face.",
                              "core": "SYS: HUD switched to the reactor core."}.get(
                                  want, "SYS: HUD switched to the deck core."))

    def _toggle_ptt(self):
        from memory.config_manager import (get_push_to_talk_enabled,
                                           save_push_to_talk_enabled)
        want = not get_push_to_talk_enabled()
        save_push_to_talk_enabled(want)
        scope = None
        if self.on_push_to_talk:
            try:
                scope = self.on_push_to_talk(want)
            except Exception as e:
                self._log.append_log(f"ERR: Push-to-talk failed — {e}")
                save_push_to_talk_enabled(False)
                want = False
        self._apply_ptt_shortcut(want and scope != "global")
        self._refresh_talk_btns()

    def _apply_ptt_shortcut(self, needed: bool):
        """Bind the chord inside the window when no global hook is available.

        On macOS and Linux there is no dependency-free way to read global key
        state, so the chord is at least live whenever this window has focus.
        Qt gives no key-release for a QShortcut, so a press latches the mic open
        and a short timer closes it; held down, auto-repeat keeps pushing that
        timer out, which behaves like holding a key.
        """
        from PyQt6.QtGui import QKeySequence, QShortcut
        from core.hotkey import qt_sequence

        if not needed:
            sc = getattr(self, "_ptt_sc", None)
            if sc is not None:
                sc.setEnabled(False)
                self._ptt_sc = None
            self._ptt_hold(False)
            return
        if getattr(self, "_ptt_sc", None) is not None:
            return

        self._ptt_release = QTimer(self)
        self._ptt_release.setSingleShot(True)
        self._ptt_release.setInterval(420)
        self._ptt_release.timeout.connect(lambda: self._ptt_hold(False))

        def _press():
            self._ptt_hold(True)
            self._ptt_release.start()

        self._ptt_sc = QShortcut(QKeySequence(qt_sequence()), self)
        self._ptt_sc.setAutoRepeat(True)
        self._ptt_sc.activated.connect(_press)

    def _ptt_hold(self, held: bool):
        """Report a windowed press/release to whoever owns the microphone."""
        cb = getattr(self, "ptt_hold", None)
        if cb:
            try:
                cb(bool(held))
            except Exception:
                pass

    def _toggle_wake_word(self):
        st = self._wake_state()
        if not st["ready"]:
            # First time: download openwakeword + model in a worker thread.
            self._wake_btn.setText("⬇  DOWNLOADING… (one-time)")
            self._wake_btn.setEnabled(False)
            def _work():
                try:
                    from core.wake_word import install_and_download
                    ok, msg = install_and_download(
                        logger=lambda m: self._log_sig.emit(f"SYS: {m}"))
                except Exception as e:
                    ok, msg = False, str(e)
                if ok and self.on_wake_toggle:
                    try:
                        self.on_wake_toggle(True)   # auto-enable after a successful download
                    except Exception:
                        pass
                self._wake_dl_sig.emit(ok, msg)
            threading.Thread(target=_work, daemon=True).start()
            return
        # Already downloaded → just flip enabled/disabled through JarvisLive.
        if self.on_wake_toggle:
            try:
                self.on_wake_toggle(not st["enabled"])
            except Exception:
                pass
        self._refresh_wake_btns()

    def _on_wake_install_done(self, ok: bool, msg: str):
        self._log_sig.emit(f"SYS: {'Wake word ready.' if ok else 'Wake word setup failed: ' + msg}")
        self._refresh_wake_btns()

    def _tap_wake_manual(self):
        if self.on_wake_manual:
            try:
                self.on_wake_manual()
            except Exception:
                pass
        self._refresh_wake_btns()

    def _update_brief_btn(self, enabled: bool):
        if not hasattr(self, '_brief_btn'):
            return
        self._brief_btn.setText("☀  MORNING BRIEF: ON" if enabled else "☀  MORNING BRIEF: OFF")
        self._brief_btn.setStyleSheet(btn_css("on" if enabled else "off"))

    def _open_customize(self):
        from memory.config_manager import get_voice
        from core.assistant_profiles import resolve_profile_persona
        cfg = _read_full_config()
        if self._customize_overlay:
            try:
                self._customize_overlay.hide()
            except RuntimeError:
                pass
        cw = self.centralWidget()
        ov = CustomizeOverlay(
            runtime_profile().display_name,
            cfg.get("user_name", ""),
            cfg.get("ui_color", "") or DEFAULT_UI_COLOR,
            get_voice(),
            resolve_profile_persona(runtime_profile()),
            persona_ref=runtime_profile().persona_ref,
            profile_id=runtime_profile().id,
            parent=cw,
        )
        ov.on_preview = self._preview_ui_color
        ov.saved.connect(self._apply_name_update)
        self._show_popup(ov, CustomizeOverlay._OW, CustomizeOverlay._OH)
        self._customize_overlay = ov

    def _preview_ui_color(self, hex_color: str):
        """Live preview — paints the whole interface the new colour (does NOT write to config)."""
        old = current_palette()
        if apply_ui_accent(hex_color):
            retheme_all_widgets(old, current_palette())

    def _apply_name_update(self, name: str, user_name: str, ui_color: str = "",
                           voice: str = "", persona: str = "", persona_ref: str = ""):
        """Update all name/theme-dependent UI elements and persist to config."""
        from core.profile_editor import edit_profile
        current_profile = runtime_profile()
        new_name = name.strip() or current_profile.display_name
        new_persona = " ".join(persona.split()) or current_profile.persona
        profile_changed = (
            new_name != current_profile.display_name
            or new_persona != current_profile.persona
            or persona_ref != current_profile.persona_ref
        )
        try:
            edit_profile(
                current_profile.id,
                display_name=new_name,
                persona=new_persona,
                persona_ref=persona_ref,
            )
        except Exception as exc:
            self._log.append_log(f"ERR: Profile save failed — {exc}")
            # CustomizeOverlay._save() emits synchronously. Keep its inputs
            # and live preview so the user can correct the rejected field.
            overlay = getattr(self, "_customize_overlay", None)
            if overlay is not None:
                overlay._save_error = True
            QMessageBox.warning(self, "Assistant profile not saved", str(exc))
            return
        # The process identity/persona is intentionally frozen until restart.
        # Refresh against the full persisted profile, not only its stable ID.
        self._refresh_profile_restart_state()
        self._assistant_name = current_profile.display_name
        display = self._assistant_name.upper()

        color_changed = False
        if ui_color:
            old = current_palette()
            if apply_ui_accent(ui_color):
                # Live-paint the whole interface (panels, buttons, borders, HUD)
                retheme_all_widgets(old, current_palette())
                color_changed = old["PRI"] != C.PRI

        # Voice change → persist and, if it actually changed, rebuild the Live
        # session so the new voice takes effect (it's fixed at connect time).
        voice_changed = False
        voice_failed = False
        save_failures = []
        deferred_settings = []
        if voice:
            from memory.config_manager import get_voice, save_voice
            try:
                if voice != get_voice():
                    save_voice(voice)
                    voice_changed = True
            except Exception as exc:
                voice_failed = True
                save_failures.append(f"Voice: {exc}")
                # The profile may already be persisted, but keep the form open
                # so the user can retry without re-entering the other fields.
                overlay = getattr(self, "_customize_overlay", None)
                if overlay is not None:
                    overlay._save_error = True

        config_saved = False
        try:
            from memory.config_manager import update_config
            fields = {"user_name": user_name.strip()}
            if ui_color and not voice_failed:
                fields["ui_color"] = ui_color.strip().lower()
            elif ui_color and voice_failed:
                # Do not persist a colour whose live preview will be rolled
                # back if the user cancels this still-open recovery form.
                deferred_settings.append("UI colour deferred until voice save succeeds")
            update_config(**fields)
            config_saved = True
        except Exception as e:
            save_failures.append(f"User name / UI colour: {e}")
            # Preserve the current form and live preview for a safe retry.
            overlay = getattr(self, "_customize_overlay", None)
            if overlay is not None:
                overlay._save_error = True

        if save_failures or deferred_settings:
            reported_items = save_failures + deferred_settings
            details = "\n".join(f"• {item}" for item in reported_items)
            self._log.append_log(
                "ERR: Customize partially saved — " + "; ".join(reported_items)
            )
            QMessageBox.warning(
                self, "Some changes not saved",
                "Assistant profile changes may already be saved. "
                "Review the failed or deferred settings below, correct them, and retry:\n\n"
                + details,
            )
        else:
            if profile_changed:
                self._log.append_log(
                    f"SYS: Assistant profile saved; restart BATMAN to apply — {new_name}"
                )
            else:
                self._log.append_log(f"SYS: Profile unchanged — {display}")
            if color_changed and config_saved:
                self._log.append_log(f"SYS: UI colour applied — {ui_color}")
            if voice_changed:
                self._log.append_log(f"SYS: Voice set — {voice}")

        self._refresh_identity_rows()

        if voice_changed and self.on_voice_change:
            self.on_voice_change()

    def _centre_overlay(self, ov) -> None:
        """Place a floating overlay in the middle of the HUD and show it."""
        self._show_popup(ov)

    # ── Pop-ups: one at a time, always inside the window ─────────────────────
    _POPUP_TYPES = ("SetupOverlay", "CustomizeOverlay", "PluginManagerOverlay",
                    "AudioDeviceOverlay", "MemoryOverlay", "PluginSettingsOverlay",
                    "RemoteKeyOverlay", "ProvidersOverlay", "AppearanceOverlay",
                    "PermissionManagerOverlay", "ResourcePermissionBanner",
                    "ResourcePermissionManagerOverlay")

    def _popups(self) -> list:
        cw = self.centralWidget()
        if cw is None:
            return []
        return [w for w in cw.children()
                if isinstance(w, QWidget) and type(w).__name__ in self._POPUP_TYPES]

    def _close_popups(self, keep=None) -> None:
        """Close every open pop-up except `keep` (and first-run setup, which
        stays until it is done)."""
        for w in self._popups():
            if w is keep or not w.isVisible() or type(w).__name__ == "SetupOverlay":
                continue
            try:
                if hasattr(w, "_do_close"):
                    w._do_close()
                else:
                    w.hide()
            except RuntimeError:
                pass

    def _show_popup(self, ov, w: int | None = None, h: int | None = None) -> None:
        """Show a pop-up: the others close, the drawers close, and it is
        fitted between the header and the dock - now and on every resize."""
        self._close_popups(keep=ov)
        self._close_setup()
        self._close_controls()
        if w is None or h is None:
            ov.adjustSize()
            hint = ov.sizeHint()
            w = w or max(ov.width(), hint.width())
            h = h or max(ov.height(), hint.height())
        ov._want = (int(w), int(h))
        self._fit_popup(ov)
        ov.show()
        ov.raise_()

    def _fit_popup(self, ov) -> None:
        cw = self.centralWidget()
        want_w, want_h = getattr(ov, "_want", (ov.width(), ov.height()))
        top = (self._header.height() + 6) if hasattr(self, "_header") else 8
        bottom = cw.height() - ((self._dock.height() + 4) if hasattr(self, "_dock") else 8)
        if bottom - top < 320:                       # tiny window: use all of it
            top, bottom = 6, cw.height() - 6
        avail_w = max(200, cw.width() - 24)
        if ov.minimumWidth() == ov.maximumWidth() and ov.minimumWidth() > avail_w:
            ov.setFixedWidth(avail_w)
        w = min(want_w, avail_w)
        if ov.minimumWidth() == ov.maximumWidth():
            w = ov.minimumWidth()
        h = max(120, min(want_h, bottom - top))
        ov.setGeometry((cw.width() - w) // 2, top + max(0, (bottom - top - h) // 2), w, h)

    # ── Audio devices ────────────────────────────────────────────────────────

    def _open_audio_devices(self):
        ov = AudioDeviceOverlay(
            parent=self.centralWidget(), get_health=self.get_audio_health
        )
        ov.picked.connect(self._on_audio_devices_applied)
        self._centre_overlay(ov)
        self._audio_overlay = ov            # keep a reference so it isn't GC'd

    def _request_audio_reconnect(self, settings_label: str) -> bool:
        """Request runtime audio reconfiguration without leaking callback errors into Qt."""
        callback = self.on_audio_device_change
        if not callable(callback):
            self._log.append_log(
                f"SYS: {settings_label} saved; reconnect is unavailable."
            )
            return False
        try:
            callback()
        except Exception as exc:
            self._log.append_log(
                f"ERR: {settings_label} saved, but reconnect request failed — {exc}"
            )
            return False
        self._log.append_log(f"SYS: {settings_label} saved — reconnecting.")
        return True

    def _on_audio_devices_applied(self):
        self._request_audio_reconnect("Audio devices")

    # ── Engine & providers ───────────────────────────────────────────────────

    def _open_providers(self):
        """Open the engine panel. Everything it needs is imported on this call.

        A failure here must not take the drawer with it — the folder can be
        deleted, which is the point of it being a folder, and the honest answer
        to that is a line in the log rather than a traceback.
        """
        try:
            ov = ProvidersOverlay(parent=self.centralWidget())
        except ImportError:
            self._log.append_log(
                "SYS: The providers folder is not installed — "
                "the assistant runs on Gemini Live.")
            return
        except Exception as e:
            self._log.append_log(f"SYS: Provider settings unavailable: {e}")
            return
        ov.changed.connect(self._on_providers_applied)
        self._centre_overlay(ov)
        self._providers_overlay = ov        # keep a reference so it isn't GC'd

    def _on_providers_applied(self):
        """Rebuild the session so the new engine takes over.

        Reuses the audio-device callback rather than adding a second one: both
        mean 'the conversation has to be rebuilt', main.py already keeps the
        transcript across such a rebuild through session resumption, and one
        path that is known to work is better than two that look alike."""
        self._refresh_identity_rows()
        self._request_audio_reconnect("Engine settings")

    # ── Memory panel ─────────────────────────────────────────────────────────

    def _open_memory_panel(self):
        ov = MemoryOverlay(parent=self.centralWidget())
        self._centre_overlay(ov)
        self._memory_overlay = ov

    # ── Irreversible-action confirmation ─────────────────────────────────────

    def _show_confirm_banner(self, title: str, detail: str):
        self._hide_confirm_banner()
        ov = ConfirmBanner(title, detail, parent=self.centralWidget())
        ov.answered.connect(self._on_confirm_answered)
        self._centre_overlay(ov)
        self._confirm_overlay = ov

    def _hide_confirm_banner(self):
        ov = getattr(self, "_confirm_overlay", None)
        if ov is not None:
            ov.hide()
            ov.deleteLater()
            self._confirm_overlay = None

    def _on_confirm_answered(self, accepted: bool):
        # Tear the banner down first: core.confirm.resolve() may be about to
        # shut the machine down, and a live widget mid-callback is not where you
        # want to be when that happens.
        self._hide_confirm_banner()
        try:
            from core.confirm import resolve
            resolve(bool(accepted))
        except Exception as e:
            self._log.append_log(f"ERR: Confirmation failed — {e}")

    def _show_permission_banner(self, request_id: str, title: str, detail: str,
                               allow_always: bool):
        self._hide_permission_banner()
        ov = PermissionBanner(request_id, title, detail, allow_always,
                              parent=self.centralWidget())
        ov.answered.connect(self._on_permission_answered)
        self._centre_overlay(ov)
        self._permission_overlay = ov

    def _hide_permission_banner(self):
        ov = getattr(self, "_permission_overlay", None)
        if ov is not None:
            ov.hide()
            ov.deleteLater()
            self._permission_overlay = None

    def _on_permission_answered(self, request_id: str, choice: str):
        self._hide_permission_banner()
        try:
            from core.permissions import resolve_request
            resolve_request(request_id, choice)
        except Exception as exc:
            self._log.append_log(f"ERR: Permission decision failed — {exc}")

    def _show_resource_permission_banner(self, request_id: str, profile_id: str,
                                         resource_type: str, operation: str,
                                         resource_id: str, title: str, detail: str,
                                         allow_always: bool):
        self._hide_resource_permission_banner()
        ov = ResourcePermissionBanner(
            request_id, profile_id, resource_type, operation, resource_id,
            title, detail, allow_always, parent=self.centralWidget()
        )
        ov.answered.connect(self._on_resource_permission_answered)
        self._centre_overlay(ov)
        self._resource_permission_overlay = ov

    def _hide_resource_permission_banner(self):
        ov = getattr(self, "_resource_permission_overlay", None)
        if ov is not None:
            ov.hide()
            ov.deleteLater()
            self._resource_permission_overlay = None

    def _on_resource_permission_answered(self, request_id: str, choice: str):
        self._hide_resource_permission_banner()
        try:
            from core.resource_permission_requests import resolve
            resolve(request_id, choice)
        except Exception as exc:
            self._log.append_log(
                f"ERR: Resource permission decision failed — {type(exc).__name__}"
            )

    def _open_assistant_conversations(self):
        """Open the session switcher; initialize the text provider lazily."""
        try:
            from core.assistant_sessions import AssistantSessionRegistry
            from core.assistant_profiles import initialize_profiles
            from core.active_profile import get_active_profile
            from gui.assistant_conversations import AssistantConversationHub

            profiles = initialize_profiles()
            from PyQt6.QtWidgets import QDialog
            from core.paths import config_dir, data
            from core.storage_settings import (
                LibraryStorageSettings,
                LibraryStorageSettingsStore,
            )
            from core.storage_quota import StorageQuotaManager
            from gui.storage_settings_dialog import StorageSettingsDialog

            settings_store = LibraryStorageSettingsStore(config_dir() / "storage.json")
            try:
                storage_settings = settings_store.load()
            except (OSError, ValueError) as exc:
                QMessageBox.warning(
                    self,
                    "Storage settings unavailable",
                    "BATMAN could not safely read its Library settings. "
                    "No new storage location will be selected automatically. "
                    + str(exc),
                )
                return
            if storage_settings is None:
                defaults = LibraryStorageSettings(
                    conversation_root=str(data("conversations").resolve()),
                    conversation_quota_bytes=10 * 1024 ** 3,
                    archive_root=str(data("deleted_archive").resolve()),
                    archive_quota_bytes=5 * 1024 ** 3,
                    backup_root=str(data("conversation_backups").resolve()),
                    backup_quota_bytes=5 * 1024 ** 3,
                )
                setup_dialog = StorageSettingsDialog(
                    settings_store, defaults=defaults, parent=self
                )
                if setup_dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                storage_settings = setup_dialog.settings

            self._assistant_storage_settings = storage_settings
            self._assistant_storage_settings_store = settings_store
            if self._assistant_storage_quota_manager is None:
                self._assistant_storage_quota_manager = StorageQuotaManager(
                    storage_settings.conversation_root,
                    storage_settings.conversation_quota_bytes,
                    warning_ratio=storage_settings.warning_ratio,
                )
            else:
                self._assistant_storage_quota_manager.set_quota(
                    storage_settings.conversation_quota_bytes
                )
            if storage_settings.backup_root:
                if self._assistant_backup_quota_manager is None:
                    self._assistant_backup_quota_manager = StorageQuotaManager(
                        storage_settings.backup_root,
                        storage_settings.backup_quota_bytes or storage_settings.conversation_quota_bytes,
                        warning_ratio=storage_settings.warning_ratio,
                    )
                else:
                    self._assistant_backup_quota_manager.set_quota(
                        storage_settings.backup_quota_bytes or storage_settings.conversation_quota_bytes
                    )
            else:
                self._assistant_backup_quota_manager = None

            if self._assistant_session_registry is None:
                from core import adult_mode_sessions
                adult_mode_sessions.assert_separate(storage_settings.conversation_root)
                if storage_settings.backup_root:
                    adult_mode_sessions.assert_separate(storage_settings.backup_root)
                from core.assistant_session_store import AssistantSessionStore
                session_store = AssistantSessionStore(
                    storage_settings.conversation_root,
                    quota_manager=self._assistant_storage_quota_manager,
                    backup_directory=storage_settings.backup_root,
                    backup_quota_manager=self._assistant_backup_quota_manager,
                )
                self._assistant_session_store = session_store
                try:
                    migrated_backups, skipped_backups = session_store.migrate_legacy_backups()
                    if migrated_backups:
                        QMessageBox.information(
                            self,
                            "Recovery backups migrated",
                            f"{migrated_backups} legacy recovery backup(s) were copied and verified "
                            "in the selected Backups folder. Original copies were retained.",
                        )
                    if skipped_backups:
                        QMessageBox.warning(
                            self,
                            "Some legacy backups were not migrated",
                            f"{skipped_backups} legacy recovery backup(s) were not copied because "
                            "they were invalid, protected by a clear marker, or already superseded. "
                            "Deletion tombstones trigger cleanup of stale copies; other source files "
                            "and conflicting valid destinations are retained and never overwritten.",
                        )
                except (OSError, ValueError, RuntimeError) as exc:
                    QMessageBox.warning(
                        self,
                        "Recovery backup migration incomplete",
                        "BATMAN could not copy every legacy recovery backup into the selected "
                        "Backups folder. The original files were retained and current primary "
                        "conversation files can still be opened. Check the Backups quota and "
                        "folder permissions. " + str(exc),
                    )
                self._assistant_session_registry = AssistantSessionRegistry(
                    store=session_store,
                    restore_profiles=tuple(profiles),
                )
                recovered_profiles = session_store.recovered_profiles
                if recovered_profiles:
                    recovered_names = [
                        str(getattr(profiles.get(profile_id), "display_name", profile_id))
                        for profile_id in recovered_profiles
                    ]
                    QMessageBox.warning(
                        self,
                        "Conversation backup restored",
                        "Some conversation data could not be read from its latest file. "
                        "BATMAN restored the last valid local backup for: "
                        + ", ".join(recovered_names)
                        + ". Recent changes after that backup may be missing. "
                        "Continue using Conversations to save new changes.",
                    )
            if self._assistant_conversation_hub is None:
                self._assistant_conversation_hub = AssistantConversationHub(
                    self._assistant_session_registry,
                    profiles,
                    self._open_assistant_conversation,
                    on_delete=self._forget_assistant_conversation,
                    on_rename=self._refresh_assistant_conversation_title,
                    on_clear=self._clear_assistant_conversation_history,
                    can_delete=self._can_delete_assistant_conversation,
                    on_storage_settings=self._open_assistant_storage_settings,
                    storage_quota_manager=self._assistant_storage_quota_manager,
                    backup_quota_manager=self._assistant_backup_quota_manager,
                    archive_before_delete=self._archive_assistant_conversation,
                    on_open_archive=self._open_assistant_archive,
                    on_manage_storage=self._open_assistant_storage_review,
                    selected_profile=get_active_profile().id,
                    parent=self,
                )
            self._assistant_conversation_hub.refresh()
            self._assistant_conversation_hub.show()
            self._assistant_conversation_hub.raise_()
            self._assistant_conversation_hub.activateWindow()
        except Exception as exc:
            QMessageBox.warning(
                self, "Conversations unavailable",
                f"Could not open independent conversations ({type(exc).__name__}). "
                "Check the local conversations folder permissions and assistant profile configuration.",
            )

    def _open_assistant_storage_review(self):
        """Let the user select specific conversations for safe manual cleanup."""
        from core.assistant_profiles import initialize_profiles
        from gui.storage_review_dialog import StorageReviewDialog

        settings = getattr(self, "_assistant_storage_settings", None)
        registry = getattr(self, "_assistant_session_registry", None)
        if settings is None or registry is None:
            QMessageBox.warning(
                self, "Storage review unavailable",
                "Open Conversations first to load the Library.",
            )
            return
        try:
            dialog = StorageReviewDialog(
                registry,
                initialize_profiles(),
                settings,
                self._archive_assistant_conversation,
                self._can_delete_assistant_conversation,
                self._forget_assistant_conversation,
                parent=self,
            )
            dialog.exec()
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Storage review unavailable", str(exc))
        hub = getattr(self, "_assistant_conversation_hub", None)
        if hub is not None:
            hub.refresh()

    def _get_assistant_archive_store(self):
        settings = getattr(self, "_assistant_storage_settings", None)
        if settings is None or not settings.archive_root:
            raise RuntimeError("Choose a deleted-conversation archive folder in Storage Settings.")
        from core.conversation_archive import ConversationArchiveStore
        from core.storage_quota import StorageQuotaManager

        if self._assistant_archive_quota_manager is None:
            self._assistant_archive_quota_manager = StorageQuotaManager(
                settings.archive_root,
                settings.archive_quota_bytes or settings.conversation_quota_bytes,
                warning_ratio=settings.warning_ratio,
            )
        if self._assistant_archive_store is None:
            self._assistant_archive_store = ConversationArchiveStore(
                settings.archive_root,
                quota_manager=self._assistant_archive_quota_manager,
            )
        return self._assistant_archive_store

    def _archive_assistant_conversation(self, session):
        """Create and verify an archive copy before the hub deletes a live session."""
        from core.assistant_profiles import initialize_profiles

        profile = initialize_profiles().get(session.profile_id)
        assistant_name = str(getattr(profile, "display_name", session.profile_id))
        return self._get_assistant_archive_store().archive(
            session, assistant_name=assistant_name
        )

    def _open_assistant_archive(self):
        """Browse archived copies without mixing them into live conversation history."""
        from gui.conversation_archive_dialog import ConversationArchiveDialog

        try:
            dialog = ConversationArchiveDialog(
                self._get_assistant_archive_store(),
                self._assistant_session_registry,
                self._open_assistant_conversation,
                parent=self,
            )
            dialog.exec()
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Archive unavailable", str(exc))
        hub = getattr(self, "_assistant_conversation_hub", None)
        if hub is not None:
            hub.refresh()

    def _open_assistant_storage_settings(self):
        """Change quotas immediately; migrate roots only after verified copies."""
        from PyQt6.QtWidgets import QDialog
        from core.storage_quota import StorageQuotaManager
        from gui.storage_settings_dialog import StorageSettingsDialog

        settings = getattr(self, "_assistant_storage_settings", None)
        settings_store = getattr(self, "_assistant_storage_settings_store", None)
        if settings is None or settings_store is None:
            QMessageBox.warning(
                self, "Storage settings unavailable",
                "Open Conversations again to initialize the Library settings.",
            )
            return
        if any(getattr(window, "_busy", False) for window in self._assistant_conversation_windows.values()):
            QMessageBox.warning(
                self, "Storage migration unavailable",
                "Wait for every active assistant response to finish before changing a storage location.",
            )
            return

        dialog = StorageSettingsDialog(
            settings_store,
            current=settings,
            allow_location_change=True,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        updated = dialog.settings
        conversation_changed = updated.conversation_root != settings.conversation_root
        backup_changed = updated.backup_root != settings.backup_root
        archive_changed = updated.archive_root != settings.archive_root
        self._assistant_storage_settings = updated

        if conversation_changed or backup_changed:
            # All session mutations are synchronous. Rebuild both the live and
            # recovery-store adapters together so they cannot keep stale roots.
            for window in list(self._assistant_conversation_windows.values()):
                window.close()
                window.deleteLater()
            self._assistant_conversation_windows.clear()
            old_hub = self._assistant_conversation_hub
            self._assistant_conversation_hub = None
            if old_hub is not None:
                old_hub.close()
                old_hub.deleteLater()
            self._assistant_session_registry = None
            self._assistant_session_store = None
            self._assistant_conversation_service = None
            self._assistant_storage_quota_manager = StorageQuotaManager(
                updated.conversation_root,
                updated.conversation_quota_bytes,
                warning_ratio=updated.warning_ratio,
            )
            if updated.backup_root:
                self._assistant_backup_quota_manager = StorageQuotaManager(
                    updated.backup_root,
                    updated.backup_quota_bytes or updated.conversation_quota_bytes,
                    warning_ratio=updated.warning_ratio,
                )
            else:
                self._assistant_backup_quota_manager = None
            if archive_changed:
                self._assistant_archive_store = None
                self._assistant_archive_quota_manager = None
            migration = dialog.migration_result
            if migration is not None:
                summary = (
                    f"Verified {migration.files_copied} file(s), "
                    f"{migration.bytes_copied / (1024 ** 2):.2f} MB copied.\n"
                    f"New location: {migration.new_root}\n"
                    f"Old location retained: {migration.old_root}. "
                    "Reopen Conversations to load the updated storage adapters."
                )
            else:
                summary = (
                    "The new storage location was saved. Reopen Conversations to "
                    "load the updated conversation and recovery-backup locations."
                )
            QMessageBox.information(self, "Conversation storage updated", summary)
            return

        self._assistant_storage_quota_manager.set_quota(
            updated.conversation_quota_bytes
        )
        self._assistant_storage_quota_manager.set_warning_ratio(
            updated.warning_ratio
        )
        if updated.backup_root:
            if self._assistant_backup_quota_manager is None:
                self._assistant_backup_quota_manager = StorageQuotaManager(
                    updated.backup_root,
                    updated.backup_quota_bytes or updated.conversation_quota_bytes,
                    warning_ratio=updated.warning_ratio,
                )
            else:
                self._assistant_backup_quota_manager.set_quota(
                    updated.backup_quota_bytes or updated.conversation_quota_bytes
                )
                self._assistant_backup_quota_manager.set_warning_ratio(
                    updated.warning_ratio
                )
        if archive_changed:
            self._assistant_archive_store = None
            self._assistant_archive_quota_manager = None
        elif self._assistant_archive_quota_manager is not None:
            self._assistant_archive_quota_manager.set_quota(
                updated.archive_quota_bytes or updated.conversation_quota_bytes
            )
            self._assistant_archive_quota_manager.set_warning_ratio(
                updated.warning_ratio
            )
        hub = getattr(self, "_assistant_conversation_hub", None)
        if hub is not None:
            hub.refresh()
        if archive_changed and dialog.migration_result is not None:
            migration = dialog.migration_result
            QMessageBox.information(
                self, "Archive storage updated",
                f"Verified {migration.files_copied} file(s), "
                f"{migration.bytes_copied / (1024 ** 2):.2f} MB copied.\n"
                f"New location: {migration.new_root}\n"
                f"Old location retained: {migration.old_root}.",
            )

    def _clear_assistant_conversation_history(self, session):
        """Clear one transcript without racing an active provider request."""
        window = self._assistant_conversation_windows.get(session.session_id)
        if window is not None and window._busy:
            raise RuntimeError("Wait for the current assistant response before clearing this history.")
        if self._assistant_conversation_service is None:
            updated = self._assistant_session_registry.clear_history(
                session.session_id, profile_id=session.profile_id
            )
        else:
            updated = self._assistant_conversation_service.clear_history(
                session.session_id, session.profile_id
            )
        if window is not None:
            window._session = updated
            window._render_history()
            window._status.setText("Conversation history cleared.")
        return updated

    def _refresh_assistant_conversation_title(self, session):
        """Keep an already-open window synchronized with the renamed session."""
        window = self._assistant_conversation_windows.get(session.session_id)
        if window is not None:
            window._session = session
            window.setWindowTitle(f"{window._profile_name} — {session.title}")
            window._heading.setText(f"{window._profile_name}  ·  {session.title}")

    def _can_delete_assistant_conversation(self, session):
        """Do not delete a session while its provider request is still active."""
        window = self._assistant_conversation_windows.get(session.session_id)
        if window is not None and window._busy:
            QMessageBox.warning(
                self, "Cannot delete conversation",
                "Wait for the current assistant response before deleting this conversation.",
            )
            return False
        return True

    def _forget_assistant_conversation(self, session_id: str):
        """Purge every visible copy when the user explicitly deletes a session."""
        window = self._assistant_conversation_windows.pop(session_id, None)
        if window is not None:
            window.purge()
            window.close()
            window.deleteLater()

    def _get_assistant_conversation_service(self):
        """Build the text provider only when a conversation sends its first turn."""
        if self._assistant_conversation_service is None:
            from core.assistant_conversations import AssistantConversationService
            self._assistant_conversation_service = AssistantConversationService.from_config(
                self._assistant_session_registry,
                log=lambda message: self._log.append_log(message),
            )
        return self._assistant_conversation_service

    def _open_assistant_conversation(self, session):
        """Open history without requiring a provider until the first send."""
        from gui.assistant_conversations import AssistantConversationWindow
        existing = self._assistant_conversation_windows.get(session.session_id)
        if existing is not None:
            existing._session = session
            existing.setWindowTitle(f"{existing._profile_name} — {session.title}")
            existing._heading.setText(f"{existing._profile_name}  ·  {session.title}")
            existing._render_history()
            existing._set_input_enabled(not bool(session.closed_at))
            existing._status.setText(
                "Closed session — read only." if session.closed_at else "Ready"
            )
            existing.show()
            existing.raise_()
            existing.activateWindow()
            return existing
        from core.assistant_profiles import initialize_profiles
        profile = initialize_profiles()[session.profile_id]
        window = AssistantConversationWindow(
            self._assistant_conversation_service,
            self._assistant_session_registry,
            session,
            profile.display_name,
            service_factory=self._get_assistant_conversation_service,
            parent=self,
        )
        self._assistant_conversation_windows[session.session_id] = window
        window.destroyed.connect(
            lambda *_args, key=session.session_id:
                self._assistant_conversation_windows.pop(key, None)
        )
        window.show()
        window.raise_()
        window.activateWindow()
        return window

    def _open_agent_tasks(self):
        """Open the consent-gated multi-assistant task panel."""
        if self._agent_task_runtime is None:
            try:
                from core import permissions
                from core.agent_runtime import AgentTaskRuntime
                from core.assistant_dispatch import AssistantDispatcher

                permissions.bind(
                    show=lambda rid, title, detail, always:
                        self._permission_sig.emit(rid, title, detail, always),
                    hide=lambda: self._permission_hide_sig.emit(),
                    log=lambda message: self._log_sig.emit(message),
                )
                dispatcher = AssistantDispatcher.from_config(
                    log=lambda message: self._log_sig.emit(message))
                runtime = AgentTaskRuntime()
                dispatcher.register(runtime)
                self._agent_dispatcher = dispatcher
                self._agent_task_runtime = runtime
            except Exception as exc:
                self._log.append_log(
                    f"ERR: Assistant delegation unavailable — {exc}")
                return
        try:
            from gui.agent_tasks import AgentTaskPanel
            if self._agent_task_panel is None:
                self._agent_task_panel = AgentTaskPanel(
                    self._agent_task_runtime, runtime_profile().id, self)
                self._agent_task_panel.finished.connect(
                    lambda *_: self._clear_agent_task_panel())
            self._agent_task_panel.show()
            self._agent_task_panel.raise_()
            self._agent_task_panel.activateWindow()
        except Exception as exc:
            self._log.append_log(f"ERR: Could not open assistant task panel — {exc}")

    def _clear_agent_task_panel(self):
        self._agent_task_panel = None

    def closeEvent(self, event):
        if self._shutdown_retry_pending and not self._runtime_close_allowed:
            self._log.append_log(
                "SYS: Cleanup is still running. Use RETRY SHUTDOWN after it has had time to stop."
            )
            event.ignore()
            return
        # Never let the last-window close terminate the process while the
        # asyncio runtime still owns provider, audio or dashboard resources.
        if not self._runtime_close_allowed:
            callback = getattr(self, "on_runtime_close", None)
            if callable(callback):
                event.ignore()
                if not self._close_request_pending:
                    self._close_request_pending = True
                    self._close_requested_sig.emit()
                return
        # Stop conversation worker callbacks before child dialogs are destroyed.
        # Provider requests may finish later; they must not emit into deleted Qt objects.
        for conversation_window in tuple(self._assistant_conversation_windows.values()):
            conversation_window.prepare_close()
        # Stop periodic UI work only after the shutdown gate permits closing.
        # Timers can otherwise reopen profile-scoped stores during teardown.
        for name in (
            "_clock_tmr", "_metric_tmr", "_apps_tmr", "_tasks_tmr",
            "_video_sync", "_ptt_release",
        ):
            timer = getattr(self, name, None)
            if timer is not None:
                timer.stop()
        task_panel = getattr(self, "_agent_task_panel", None)
        if task_panel is not None:
            task_panel.close()
        runtime = getattr(self, "_agent_task_runtime", None)
        if runtime is not None:
            try:
                runtime.close(wait=False)
            except Exception:
                pass
        self._restore_holographic_head(clear_preference=False)
        super().closeEvent(event)

    def _request_runtime_close(self):
        callback = getattr(self, "on_runtime_close", None)
        if callable(callback):
            callback()
        else:
            self._close_request_pending = False
            self._log.append_log(
                "ERR: Close is waiting because the runtime controller is unavailable."
            )

    def _adult_mode_is_on(self) -> bool:
        """The mode's button exists only once the mode has been turned on."""
        try:
            from core import adult_mode
            return bool(adult_mode.status()["activated"])
        except Exception:
            return False

    def _open_adult_mode_studio(self) -> None:
        """Unlock first, then offer the mode's own screens."""
        from core import adult_mode
        from gui.adult_mode_dialog import unlock_for_use

        if not adult_mode.is_unlocked() and not unlock_for_use(self):
            return
        from PyQt6.QtWidgets import QMenu
        from gui.adult_mode_screens import adult_mode_screens

        menu = QMenu(self)
        for label, opener in adult_mode_screens():
            menu.addAction(label, opener(self))
        button = getattr(self, "_adult_mode_button", None)
        if button is not None:
            menu.exec(button.mapToGlobal(button.rect().bottomLeft()))
        else:  # pragma: no cover - only when the button is missing
            menu.exec()

    def _open_permission_manager(self):
        cw = self.centralWidget()
        ov = PermissionManagerOverlay(parent=cw)
        self._show_popup(ov, ov._OW, 520)
        self._permission_manager_overlay = ov

    def _open_resource_permission_manager(self):
        from gui.overlays import ResourcePermissionManagerOverlay
        cw = self.centralWidget()
        ov = ResourcePermissionManagerOverlay(parent=cw)
        self._show_popup(ov, ov._OW, 560)
        self._resource_permission_manager_overlay = ov

    def _open_plugin_manager(self):
        plugins = self.get_plugins() if self.get_plugins else []
        cw = self.centralWidget()
        ov = PluginManagerOverlay(plugins, parent=cw)
        self._show_popup(ov, ov.sizeHint().width(), ov.sizeHint().height())
        self._plugin_manager_overlay = ov   # keep a reference so it isn't GC'd

    def _open_plugin_admin(self):
        """Install, switch on, switch off and take out plugins - without deleting anything."""
        from gui.plugin_admin_screen import PluginAdminScreen
        screen = PluginAdminScreen(parent=self)
        self._plugin_admin_screen = screen
        screen.show()

    def _open_plugin_settings(self):
        sections = self.get_plugin_settings() if self.get_plugin_settings else []
        cw = self.centralWidget()
        ov = PluginSettingsOverlay(sections, parent=cw)
        self._show_popup(ov, PluginSettingsOverlay._OW, 560)
        self._plugin_settings_overlay = ov   # keep a reference so it isn't GC'd

    # ── Clipboard intelligence ───────────────────────────────────────────────────

    def _on_clipboard_changed(self):
        try:
            text = QApplication.clipboard().text().strip()
            if len(text) >= 10:
                self._clipboard_sig.emit(text)
        except Exception:
            pass

    def _show_clipboard_panel(self, text: str):
        self._clipboard_panel.show_clipboard(text)
        self._position_clipboard_panel()

    def _position_clipboard_panel(self):
        cw = self.centralWidget()
        pw = ClipboardPanel._W
        ph = self._clipboard_panel.sizeHint().height() or ClipboardPanel._H
        x = (cw.width() - pw) // 2
        y = cw.height() - ph - 6
        self._clipboard_panel.setGeometry(x, y, pw, ph)
        self._clipboard_panel.raise_()

    def _on_clipboard_action(self, cmd: str):
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(cmd,), daemon=True).start()

    # ────────────────────────────────────────────────────────────────────────────

    def _do_interrupt(self):
        if self.on_interrupt:
            self.on_interrupt()

    def _toggle_mute(self):
        # A deliberate press settles the question: whatever the video did, or is
        # about to do, the user has now said what they want.
        self._video_auto_muted = False
        self._set_muted(not self._muted)

    def _set_muted(self, muted: bool, note: str = ""):
        muted = bool(muted)
        if muted == self._muted:
            return
        self._muted = muted
        self.hud.muted = muted
        self._style_mute_btn()
        if muted:
            self._apply_state("MUTED")
            self._log.append_log("SYS: Microphone muted." + (f" {note}" if note else ""))
        else:
            self._apply_state("LISTENING")
            self._log.append_log("SYS: Microphone active." + (f" {note}" if note else ""))

    def _style_mute_btn(self):
        if self._muted:
            self._mute_btn.set_look("mic_off", "MIC MUTED", "MUTED_C")
        else:
            self._mute_btn.set_look("mic", "MIC ACTIVE", "GREEN")
        self._refresh_status_strip()

    def _send(self):
        txt = self._input.text().strip()
        if not txt: return
        self._input.clear()
        self._log.append_log(f"You: {txt}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(txt,), daemon=True).start()

    def show_tab_notice(self, text: str, tab_id: str = "") -> bool:
        """Tell the corner where the result is open, and let it bring that tab to the front.

        The window already owns the corner window, so the line belongs there rather than in a
        second place. False when no corner is open: a search that opened tabs without pages has
        nothing to say it in, and inventing a window for the line would be worse than silence.
        """
        corner = getattr(self, "_corner_results", None)
        if corner is None:
            return False

        def bring_to_front(tab: str) -> None:
            from core.browser_tabs import HttpTransport, Tabs
            Tabs(HttpTransport()).switch(tab)

        try:
            corner.notice(text, tab_id, bring_to_front)
        except (RuntimeError, AttributeError):
            return False
        return True

    def show_results(self, query: str, pages, *, character: str = "", picture: str = "") -> bool:
        """Open result pages in front of the character in the corner.

        The window keeps one of these: a second search replaces the pages instead of stacking
        windows in the corner. Closing it leaves the character where it is.
        """
        from gui.avatar_corner import AvatarCorner
        from gui.corner_companion import CornerCompanion

        if not pages:
            return False
        existing = getattr(self, "_corner_results", None)
        if existing is not None:
            try:
                existing.deleteLater()
            except RuntimeError:
                pass
        # The character itself goes small into the corner window, over the browser: Ahmed asked
        # for the avatar to shrink and stay there, not for a copy of it while the big one stays.
        self._restore_corner_avatar()
        corner = AvatarCorner(self._avatar_hud_widget or self.hud)
        hosted = corner.detach()
        self._corner_avatar = corner if hosted else None
        name = character or getattr(self, "_character_name", "") or ""
        window = CornerCompanion(character=name, picture=picture, pages=pages,
                                 avatar=(corner.avatar if hosted else None),
                                 asker=self._page_asker(),
                                 parent=self.centralWidget())
        self._page_answer_sig.connect(window.show_answer)
        window.setWindowTitle(f"Results — {query}" if query else "Results")
        if hosted:
            # The avatar left this space, so say where it went instead of leaving a black hole that
            # reads as a broken HUD. It is a stack page of its own, so the camera and video indices
            # are untouched, and it goes away when the character comes back.
            self._corner_notice = QLabel(
                "The character is in the corner while the results are open.")
            self._corner_notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._corner_notice.setWordWrap(True)
            # Expanding, so a page holding one line does not shrink the space the HUD keeps.
            self._corner_notice.setSizePolicy(QSizePolicy.Policy.Expanding,
                                              QSizePolicy.Policy.Expanding)
            self._corner_notice.setStyleSheet(
                f"color: {C.TEXT_MED}; background: transparent; font-size: 11px;")
            self._hud_cam_stack.addWidget(self._corner_notice)
            self._hud_cam_stack.setCurrentWidget(self._corner_notice)
        window.finished.connect(lambda _=0: self._restore_corner_avatar())
        window.show()
        self._corner_results = window
        return True

    def _page_asker(self):
        """A question about a page goes to the model on this machine, off the GUI thread.

        It returns None straight away - the answer arrives through _page_answer_sig - so the
        interface never freezes waiting for a model.
        """
        def ask(prompt: str):
            def work() -> None:
                try:
                    from core.llm_client import call_llm_text
                    text = call_llm_text(prompt, timeout=120)
                except Exception as exc:            # noqa: BLE001 — the panel shows the reason
                    text = f"{exc}"[:300]
                try:
                    self._page_answer_sig.emit(text or "")
                except RuntimeError:
                    pass
            import threading
            threading.Thread(target=work, daemon=True).start()
            return None
        return ask

    def _restore_corner_avatar(self) -> bool:
        """Put the avatar back in the HUD, exactly where it came from."""
        corner = getattr(self, "_corner_avatar", None)
        self._corner_avatar = None
        notice = getattr(self, "_corner_notice", None)
        self._corner_notice = None
        if notice is not None:
            try:
                self._hud_cam_stack.removeWidget(notice)
                notice.deleteLater()
            except RuntimeError:
                pass
        if corner is None:
            return False
        return corner.restore()

    def corner_results(self):
        return getattr(self, "_corner_results", None)

    def _show_results_on_ui_thread(self, query: str, pages) -> None:
        """The signal's landing place: the corner screen is only ever built on the GUI thread."""
        self.show_results(query, pages)

    def push_visemes(self, frames, hop: float, at: float, generation=None) -> None:
        """Queue speaker-timed mouth frames for delivery on the Qt GUI thread."""
        try:
            self._viseme_push_sig.emit(frames, float(hop), float(at), generation)
        except (TypeError, ValueError, RuntimeError):
            return

    def _push_visemes_on_ui_thread(self, frames, hop: float, at: float, generation=None) -> None:
        """Fan out WebEngine and HUD updates only from the owning GUI thread."""
        self.hud.push_visemes(frames, hop, at, generation)
        widget = self._avatar_hud_widget
        if widget is not None:
            widget.push_visemes(frames, hop, at, generation)

    def clear_visemes(self, generation=None) -> None:
        """Queue generation invalidation for both renderers on the Qt GUI thread."""
        try:
            self._viseme_clear_sig.emit(generation)
        except RuntimeError:
            return

    def _clear_visemes_on_ui_thread(self, generation=None) -> None:
        """Invalidate pending mouth frames on both HUD renderers."""
        self.hud.clear_visemes(generation)
        widget = self._avatar_hud_widget
        if widget is not None:
            widget.clear_visemes(generation)

    def _apply_state(self, state: str):
        self.hud.state    = state
        self.hud.speaking = (state == "SPEAKING")
        if self._avatar_hud_widget is not None:
            self._avatar_hud_widget.set_state(state)
            self._avatar_hud_widget.set_speaking(state == "SPEAKING")
        if hasattr(self, "_state_chip"):
            self._state_chip.set_state(state)

    def _check_config(self) -> bool:
        d = _read_full_config()
        if not d.get("os_system"):
            return False
        providers = d.get("providers") if isinstance(d.get("providers"), dict) else {}
        # A Gemini key, or a choice to run without one: a local engine needs no key.
        return bool(d.get("gemini_api_key") or d.get("local_only")
                    or str(providers.get("mode") or "").lower() == "pipeline")

    def _show_setup(self):
        ov = SetupOverlay(self.centralWidget())
        ov.done.connect(self._on_setup_done)
        self._show_popup(ov, 460, 440)
        self._overlay = ov

    def _on_setup_done(self, key: str, os_name: str):
        # Merged into the settings, never written over them. This used to replace
        # the whole file with these two keys, so re-entering a key after an
        # "API key invalid" error erased every other setting — the wake word, the
        # local engine, plugin credentials, the assistant's name.
        from memory.config_manager import update_config
        fields = {"os_system": os_name, "local_only": not key}
        if key:
            fields["gemini_api_key"] = key
        update_config(**fields)
        try:
            from core import gemini as _gemini
            _gemini.api_key(refresh=True)
        except Exception:
            pass
        if not key:
            QTimer.singleShot(400, self._open_providers)
        self._ready = True
        if self._overlay:
            self._overlay.hide()
            self._overlay = None
        self._apply_state("LISTENING")
        self._assistant_name = runtime_profile().display_name
        self._log.append_log(f"SYS: Initialised. OS={os_name.upper()}. {self._assistant_name} online.")


