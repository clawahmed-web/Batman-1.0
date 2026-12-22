"""P169: Qt-safe and truthful audio reconnect callback outcomes."""
from pathlib import Path
import ast
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
METHOD_NODE = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
    for node in node.body
    if isinstance(node, ast.FunctionDef) and node.name == "_request_audio_reconnect"
)
METHOD_MODULE = ast.Module(body=[METHOD_NODE], type_ignores=[])
ast.fix_missing_locations(METHOD_MODULE)
METHOD_NAMESPACE = {}
exec(compile(METHOD_MODULE, "window.py", "exec"), METHOD_NAMESPACE)
request_audio_reconnect = METHOD_NAMESPACE["_request_audio_reconnect"]


class FakeLog:
    def __init__(self):
        self.messages = []

    def append_log(self, message):
        self.messages.append(message)


class AudioReconnectFeedbackTests(unittest.TestCase):
    def make_window_stub(self, callback):
        return SimpleNamespace(
            on_audio_device_change=callback,
            _log=FakeLog(),
        )

    def test_successful_callback_reports_reconnecting(self):
        calls = []
        window = self.make_window_stub(lambda: calls.append("called"))

        result = request_audio_reconnect(window, "Audio devices")

        self.assertTrue(result)
        self.assertEqual(calls, ["called"])
        self.assertEqual(
            window._log.messages,
            ["SYS: Audio devices saved — reconnecting."],
        )

    def test_callback_exception_is_contained_and_reported(self):
        def fail():
            raise RuntimeError("event loop is stopping")

        window = self.make_window_stub(fail)
        result = MainWindow._request_audio_reconnect(window, "Engine settings")

        self.assertFalse(result)
        self.assertEqual(len(window._log.messages), 1)
        self.assertIn("ERR: Engine settings saved, but reconnect request failed", 
                      window._log.messages[0])
        self.assertIn("event loop is stopping", window._log.messages[0])

    def test_missing_callback_reports_saved_but_reconnect_unavailable(self):
        window = self.make_window_stub(None)

        result = MainWindow._request_audio_reconnect(window, "Audio devices")

        self.assertFalse(result)
        self.assertEqual(
            window._log.messages,
            ["SYS: Audio devices saved; reconnect is unavailable."],
        )

    def test_non_callable_callback_is_treated_as_unavailable(self):
        window = self.make_window_stub("not-a-callback")

        result = MainWindow._request_audio_reconnect(window, "Engine settings")

        self.assertFalse(result)
        self.assertIn("reconnect is unavailable", window._log.messages[0])

    def test_both_settings_apply_paths_use_the_guarded_helper(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        audio_start = source.index("    def _on_audio_devices_applied(")
        audio_end = source.index("    # ── Engine & providers", audio_start)
        audio_method = source[audio_start:audio_end]
        self.assertIn('self._request_audio_reconnect("Audio devices")', audio_method)

        provider_start = source.index("    def _on_providers_applied(")
        provider_end = source.index("    # ── Memory panel", provider_start)
        provider_method = source[provider_start:provider_end]
        self.assertIn('self._request_audio_reconnect("Engine settings")', provider_method)
        self.assertNotIn("self.on_audio_device_change()", provider_method)


if __name__ == "__main__":
    unittest.main()
