"""All runtime-triggered Qt application quits must be queued to the GUI thread."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ThreadsafeAppQuitTests(unittest.TestCase):
    def test_ui_owns_a_queued_qt_quit_bridge(self):
        source = (ROOT / "app" / "ui.py").read_text(encoding="utf-8")
        self.assertIn("class _AppQuitBridge(QObject):", source)
        self.assertIn("requested = pyqtSignal()", source)
        self.assertIn("self.requested.connect(app.quit, Qt.ConnectionType.QueuedConnection)", source)
        self.assertIn("self._quit_bridge = _AppQuitBridge(self._app)", source)
        self.assertIn("self._quit_bridge.requested.emit()", source)

    def test_runtime_paths_do_not_call_root_quit_directly(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("ui.root.quit()", source)
        self.assertGreaterEqual(source.count("ui.request_app_quit()"), 4)
        self.assertIn("if not ui.wait_for_api_key(close_requested):", source)
        self.assertIn("runtime_stopped.set()", source)

    def test_bridge_is_queued_for_both_setup_cancel_and_runtime_unwind(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("    def runner():", source.index("def main():"))
        end = source.index("    threading.Thread(target=runner", start)
        runner = source[start:end]
        self.assertIn("ui.request_app_quit()", runner)
        self.assertIn("if close_requested.is_set():", runner)
        self.assertIn("run_runtime(jarvis.run, _on_runtime_shutdown)", runner)


if __name__ == "__main__":
    unittest.main()
