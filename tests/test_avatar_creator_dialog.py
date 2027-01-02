from pathlib import Path
import unittest


class AvatarCreatorDialogContractTests(unittest.TestCase):
    def test_appearance_panel_opens_avatar_studio(self):
        root = Path(__file__).resolve().parents[1]
        look = (root / "app" / "gui" / "look.py").read_text(encoding="utf-8")
        window = (root / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("avatar_creator_requested", look)
        self.assertIn("AVATAR STUDIO", look)
        self.assertIn("AvatarCreatorDialog", window)
        self.assertIn("_open_avatar_creator", window)
        self.assertIn("_show_full_body_avatar", window)
        self.assertIn("_restore_holographic_head", window)
        self.assertIn("_load_saved_full_body_avatar", window)
        self.assertIn("set_hud_enabled", window)
        self.assertIn("_avatar_hud_widget.set_speaking", window)
        self.assertIn("AvatarProfileStore(config_dir()).load(profile_id).expression", window)

    def test_dialog_supports_install_open_import_and_preview(self):
        path = Path(__file__).resolve().parents[1] / "app" / "gui" / "avatar_creator.py"
        source = path.read_text(encoding="utf-8")
        for label in ("INSTALL CREATOR", "OPEN CREATOR", "IMPORT VRM", "PREVIEW VRM", "REMOVE VRM"):
            self.assertIn(label, source)
        self.assertIn("AvatarModelStore", source)
        self.assertIn("AvatarCreatorInstaller", source)
        self.assertIn("QDesktopServices.openUrl", source)
        self.assertIn("AvatarPreviewDialog", source)
        self.assertIn("QWebEngineView", source)
        self.assertIn("preview_url", source)
        self.assertIn("AvatarHudWidget", source)
        self.assertIn("USE AS MAIN AVATAR", source)
        self.assertIn("RESET VIEW", source)
        self.assertIn("RELOAD MODEL", source)
        self.assertIn("DEFAULT EXPRESSION", source)
        self.assertIn("AvatarProfileStore", source)
        self.assertIn("use_as_hud", source)



    def test_dialog_initializes_model_store_before_server_and_opens(self):
        try:
            from unittest.mock import Mock, patch
            from PyQt6.QtWidgets import QApplication
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])
        installer = Mock()
        installer.is_installed.return_value = False
        models = Mock()
        models.metadata.return_value = None
        server = Mock()
        with patch.object(avatar_creator, "AvatarCreatorInstaller", return_value=installer), \
             patch.object(avatar_creator, "AvatarModelStore", return_value=models), \
             patch.object(avatar_creator, "AvatarCreatorServer", return_value=server) as server_factory:
            dialog = avatar_creator.AvatarCreatorDialog()
            server_factory.assert_called_once_with(installer, models)
            self.assertIs(dialog.models, models)
            self.assertIs(dialog.server, server)
            self.assertTrue(dialog.windowTitle().endswith("AVATAR STUDIO"))
            dialog.close()
            server.stop.assert_called_once()
        app.processEvents()

    def test_model_store_is_created_before_avatar_server(self):
        path = Path(__file__).resolve().parents[1] / "app" / "gui" / "avatar_creator.py"
        source = path.read_text(encoding="utf-8")
        self.assertLess(source.index("self.models = AvatarModelStore()"),
                        source.index("self.server = AvatarCreatorServer(self.installer, self.models)"))


    def test_embedded_preview_dialog_loads_local_url(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtCore import QUrl
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback
            def emit(self, *args):
                self.callback(*args)

        class FakePage:
            def runJavaScript(self, script):
                self.script = script

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
                # QWebEngine emits loadFinished asynchronously after navigation.
                self.loadFinished.emit(True)
            def page(self):
                return self._page

        url = "http://127.0.0.1:43210/preview/?profile=jarvis"
        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            preview = avatar_creator.AvatarPreviewDialog(url)
            self.assertIsInstance(preview.browser, FakeWebView)
            self.assertEqual(preview.browser.loaded_url.toString(), url)
            preview.set_preview_url("http://127.0.0.1:43210/preview/?profile=edith")
            self.assertEqual(preview.browser.loaded_url.toString(),
                             "http://127.0.0.1:43210/preview/?profile=edith")
            preview.close()
        app.processEvents()



    def test_full_body_hud_widget_loads_local_avatar_and_emits_return(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback

        class FakePage:
            def runJavaScript(self, script):
                self.script = script

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
            def page(self):
                return self._page

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            widget = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=jarvis", "jarvis"
            )
            self.assertEqual(widget.browser.loaded_url.toString(),
                             "http://127.0.0.1:43210/preview/?profile=jarvis")
            returned = []
            widget.return_requested.connect(lambda: returned.append(True))
            widget.return_button.click()
            self.assertEqual(returned, [True])
            widget.close()
        app.processEvents()


    def test_full_body_hud_mouth_follows_speaking_state(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback

        class FakePage:
            def __init__(self):
                self.scripts = []
            def runJavaScript(self, script):
                self.scripts.append(script)

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
            def page(self):
                return self._page

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            widget = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=jarvis", "jarvis"
            )
            widget.set_speaking(True)
            self.assertIn("setBatmanSpeaking(true)", widget.browser.page().scripts[-1])
            widget.set_speaking(False)
            self.assertIn("setBatmanSpeaking(false)", widget.browser.page().scripts[-1])
            widget.close()
        app.processEvents()

    def test_vrm_preview_exposes_speech_reactive_aa_expression(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("window.setBatmanSpeaking", page)
        self.assertIn('import { createBatmanExpressionController } from "./avatar_expression.js";', page)
        self.assertIn("createBatmanExpressionController(nextVrm.expressionManager, expressionMap)", page)
        self.assertIn("window.setBatmanVisemeFrame", page)
        self.assertIn("expressionController.setVisemeFrame(frame)", page)
        self.assertIn("expressionController?.update(delta, activeExpression, 0, blink, activeVisemeFrame)", page)


    def test_vrm_preview_has_a_camera_reset_hook(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("window.resetBatmanAvatarView", page)
        self.assertIn("camera.position.copy(defaultCameraPosition)", page)
        self.assertIn("controls.target.copy(defaultCameraTarget)", page)

    def test_full_body_hud_reset_button_calls_local_camera_reset(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback

        class FakePage:
            def __init__(self):
                self.scripts = []
            def runJavaScript(self, script):
                self.scripts.append(script)

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
            def page(self):
                return self._page

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            widget = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=jarvis", "jarvis"
            )
            widget.reset_button.click()
            self.assertIn("resetBatmanAvatarView", widget.browser.page().scripts[-1])
            widget.close()
        app.processEvents()

    def test_full_body_hud_state_updates_smart_motion_controller(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback

        class FakePage:
            def __init__(self):
                self.scripts = []
            def runJavaScript(self, script):
                self.scripts.append(script)

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
            def page(self):
                return self._page

        self.assertEqual(avatar_creator.normalize_avatar_motion_state("PROCESSING"), "THINKING")
        self.assertEqual(avatar_creator.normalize_avatar_motion_state("MUTED"), "STANDBY")
        self.assertEqual(avatar_creator.normalize_avatar_motion_state("invalid"), "IDLE")

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            widget = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=jarvis", "jarvis"
            )
            widget.set_state("LISTENING")
            self.assertIn('setBatmanState("LISTENING")', widget.browser.page().scripts[-1])
            widget.set_state("THINKING")
            self.assertIn('setBatmanState("THINKING")', widget.browser.page().scripts[-1])
            widget.set_state("PROCESSING")
            self.assertIn('setBatmanState("THINKING")', widget.browser.page().scripts[-1])
            widget.set_state("SPEAKING")
            self.assertTrue(widget._speaking)
            widget.set_state("LISTENING")
            self.assertFalse(widget._speaking)
            widget.set_speaking(True)
            self.assertEqual(widget._state, "SPEAKING")
            widget.set_speaking(False)
            self.assertEqual(widget._state, "LISTENING")
            self.assertFalse(widget._speaking)
            widget.set_state("invalid")
            self.assertIn('setBatmanState("IDLE")', widget.browser.page().scripts[-1])
            widget.set_state("MUTED")
            self.assertIn('setBatmanState("STANDBY")', widget.browser.page().scripts[-1])
            self.assertFalse(widget._speaking)
            window_source = (Path(__file__).resolve().parents[1] / "app" / "gui" / "window.py").read_text(encoding="utf-8")
            self.assertIn("self._avatar_hud_widget.set_state(state)", window_source)
            widget.close()
        app.processEvents()

    def test_avatar_hud_restores_previous_state_after_speech_and_normalizes_aliases(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback

        class FakePage:
            def __init__(self):
                self.scripts = []
            def runJavaScript(self, script):
                self.scripts.append(script)

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
            def page(self):
                return self._page

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            widget = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=jarvis", "jarvis"
            )
            widget.set_state("LISTENING")
            widget.set_speaking(True)
            self.assertEqual(widget._state, "SPEAKING")
            widget.set_speaking(False)
            self.assertEqual(widget._state, "LISTENING")
            widget.set_state("THINKING")
            widget.set_speaking(True)
            widget.set_speaking(False)
            self.assertEqual(widget._state, "THINKING")
            widget.set_state("MUTED")
            self.assertEqual(widget._state, "STANDBY")
            widget.set_state("PROCESSING")
            self.assertEqual(widget._state, "THINKING")
            widget.close()
        app.processEvents()

    def test_vrm_preview_uses_additive_full_body_motion_without_static_bone_overrides(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        motion = (root / "app" / "dashboard" / "static" / "avatar_motion.js").read_text(encoding="utf-8")
        self.assertIn('createBatmanMotionController(THREE, nextVrm, profile, {', page)
        self.assertIn('allowedBones: allowedMotionBones', page)
        self.assertIn('candidateMotionController.setState(motionState)', page)
        self.assertIn('candidateMotionController.setSpeaking(speaking)', page)
        self.assertIn('motionController?.beforeVrmUpdate()', page)
        self.assertIn('motionController?.update(delta)', page)
        self.assertIn('window.setBatmanState', page)
        self.assertIn('normalizeBatmanMotionState', page)
        self.assertIn('resumeMotionState', page)
        self.assertIn('leftUpperArm', motion)
        self.assertIn('rightUpperLeg', motion)
        self.assertNotIn('head.rotation.y =', page)
        self.assertNotIn('chest.rotation.x =', page)
        self.assertIn('clock.elapsedTime % 4.6', page)

    def test_avatar_hud_widget_applies_profile_expression(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback
            def emit(self, *args):
                self.callback(*args)

        class FakePage:
            def __init__(self):
                self.scripts = []
            def runJavaScript(self, script):
                self.scripts.append(script)

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
            def setUrl(self, url):
                self.loaded_url = url
                self.loadFinished.emit(True)
            def page(self):
                return self._page

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            widget = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=edith", "edith",
                expression="happy"
            )
            self.assertIn('setBatmanExpression("happy")',
                          widget.browser.page().scripts[-1])
            widget.set_expression("concerned")
            self.assertIn('setBatmanExpression("concerned")',
                          widget.browser.page().scripts[-1])
            widget.close()
        app.processEvents()

    def test_preview_page_maps_profile_expression_presets(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn('happy: ["happy", 0.18]', page)
        self.assertIn('thinking: ["surprised", 0.10]', page)
        self.assertIn('concerned: ["sad", 0.12]', page)
        self.assertIn('focused: ["angry", 0.10]', page)

    def test_reload_controls_reload_the_local_preview(self):
        try:
            from unittest.mock import patch
            from PyQt6.QtWidgets import QApplication, QWidget
            from gui import avatar_creator
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")

        # QtWebEngine aborts the interpreter when the application was built with an
        # empty argument list; a program name is enough.
        app = QApplication.instance() or QApplication(['batman-tests'])

        class FakeSignal:
            def connect(self, callback):
                self.callback = callback

        class FakePage:
            def runJavaScript(self, script):
                pass

        class FakeWebView(QWidget):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.loadFinished = FakeSignal()
                self._page = FakePage()
                self.reload_count = 0
            def setUrl(self, url):
                self.loaded_url = url
            def page(self):
                return self._page
            def reload(self):
                self.reload_count += 1

        with patch.object(avatar_creator, "QWebEngineView", FakeWebView):
            hud = avatar_creator.AvatarHudWidget(
                "http://127.0.0.1:43210/preview/?profile=jarvis", "jarvis"
            )
            hud.reload_button.click()
            self.assertEqual(hud.browser.reload_count, 1)
            preview = avatar_creator.AvatarPreviewDialog(
                "http://127.0.0.1:43210/preview/?profile=jarvis"
            )
            preview.reload_button.click()
            self.assertEqual(preview.browser.reload_count, 1)
            hud.close()
            preview.close()
        app.processEvents()

    def test_preview_page_reports_webgl_failure_and_context_loss(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("WebGL is unavailable on this device", page)
        self.assertIn("webglcontextlost", page)


    def test_vrm_preview_refits_avatar_after_viewport_resize(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("const initialViewportWidth = Math.max(1, window.innerWidth)", page)
        self.assertIn("const initialViewportHeight = Math.max(1, window.innerHeight)", page)
        self.assertIn("initialViewportWidth / initialViewportHeight", page)
        self.assertIn("renderer.setSize(initialViewportWidth, initialViewportHeight)", page)
        self.assertIn("let avatarBounds = null", page)
        self.assertIn("function fitAvatarCamera()", page)
        self.assertIn("avatarBounds = new THREE.Box3().setFromObject(vrm.scene)", page)
        self.assertIn("const width = Math.max(1, window.innerWidth)", page)
        self.assertIn("const height = Math.max(1, window.innerHeight)", page)
        self.assertIn("camera.aspect = width / height", page)
        self.assertIn("renderer.setSize(width, height)", page)
        self.assertIn("fitAvatarCamera();", page)
        self.assertIn("controls.maxDistance = Math.max(8, radius * 12, fitDistance * 1.25)", page)

    def test_vrm_preview_auto_frames_model_bounds_and_resets_to_fitted_view(self):
        root = Path(__file__).resolve().parents[1]
        page = (root / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("new THREE.Box3().setFromObject(vrm.scene)", page)
        self.assertIn("defaultCameraTarget.copy(center)", page)
        self.assertIn("camera.position.copy(defaultCameraPosition)", page)
        self.assertIn("const radius = Math.max(size.length() * 0.5, 0.25)", page)
        self.assertIn("const horizontalHalfFov = Math.atan(Math.tan(verticalHalfFov) * camera.aspect)", page)
        self.assertIn("const limitingHalfFov = Math.max(0.01, Math.min(verticalHalfFov, horizontalHalfFov))", page)
        self.assertIn("const fitDistance = (radius / Math.sin(limitingHalfFov)) * 1.12", page)
        self.assertIn("camera.near = Math.max(0.01, fitDistance - radius * 1.1)", page)
        self.assertIn("controls.minDistance = Math.max(0.25, radius * 0.35)", page)
        self.assertIn("camera.aspect = width / height", page)
        self.assertIn("renderer.setSize(width, height)", page)
        self.assertIn("fitAvatarCamera();", page)

if __name__ == "__main__":
    unittest.main()
