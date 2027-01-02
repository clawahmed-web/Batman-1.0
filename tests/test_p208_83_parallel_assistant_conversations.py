"""P208.83 concurrent independent assistant conversation windows and lazy provider."""
import ast
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QMainWindow

from core.assistant_profiles import defaults
from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry


ROOT = Path(__file__).resolve().parents[1]


def _load_open_conversation_method():
    """Compile the exact production MainWindow method without starting unrelated services."""
    source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
    module = ast.parse(source, filename="app/gui/window.py")
    main_window = next(
        node for node in module.body
        if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
    )
    method = next(
        node for node in main_window.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_open_assistant_conversation"
    )
    namespace = {}
    exec(compile(ast.Module(body=[method], type_ignores=[]), "app/gui/window.py", "exec"), namespace)
    return namespace[method.name]


class ParallelFakeProvider:
    def __init__(self, registry, expected_calls=2):
        self.registry = registry
        self.barrier = threading.Barrier(expected_calls)
        self.done = {
            "jarvis": threading.Event(),
            "edith": threading.Event(),
        }
        self._lock = threading.Lock()
        self._active = 0
        self.max_active = 0
        self.calls = []

    def respond(self, session_id, profile_id, text):
        with self._lock:
            self._active += 1
            self.max_active = max(self.max_active, self._active)
            self.calls.append((profile_id, text))
        try:
            self.barrier.wait(timeout=5)
            self.registry.append_exchange(
                session_id,
                profile_id,
                text,
                f"Private reply for {profile_id.upper()}",
            )
            return self.registry.get(session_id, profile_id=profile_id)
        finally:
            with self._lock:
                self._active -= 1
            self.done[profile_id].set()


class ConversationWindowHost(QMainWindow):
    _open_assistant_conversation = None

    def __init__(self, registry, provider):
        super().__init__()
        self._assistant_session_registry = registry
        self._assistant_conversation_service = None
        self._assistant_conversation_windows = {}
        self._provider = provider
        self.provider_construction_count = 0

    def _get_assistant_conversation_service(self):
        if self._assistant_conversation_service is None:
            self.provider_construction_count += 1
            self._assistant_conversation_service = self._provider
        return self._assistant_conversation_service


class ParallelAssistantConversationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])
        cls.open_method = _load_open_conversation_method()
        ConversationWindowHost._open_assistant_conversation = cls.open_method

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profiles = defaults()
        self.store = AssistantSessionStore(self.root / "sessions")
        self.registry = AssistantSessionRegistry(
            lambda profile_id: profile_id in self.profiles,
            max_sessions=16,
            max_messages_per_session=20,
            store=self.store,
            restore_profiles=tuple(self.profiles),
        )
        self.jarvis_session = self.registry.create("jarvis", title="JARVIS private thread")
        self.edith_session = self.registry.create("edith", title="EDITH private thread")
        self.provider = ParallelFakeProvider(self.registry)
        self.host = ConversationWindowHost(self.registry, self.provider)
        self.addCleanup(self._close_windows)
        self.addCleanup(self.host.close)
        self.addCleanup(self.host.deleteLater)

    def _close_windows(self):
        for window in tuple(self.host._assistant_conversation_windows.values()):
            window.prepare_close()
            window.close()

    def _pump_until_idle(self, windows, timeout=5):
        deadline = time.monotonic() + timeout
        while any(window._busy for window in windows) and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.app.processEvents()
        self.assertFalse(any(window._busy for window in windows), "Conversation workers did not finish.")

    def test_two_assistant_windows_send_in_parallel_with_lazy_shared_provider_and_isolated_history(self):
        with patch("core.assistant_profiles.initialize_profiles", return_value=self.profiles):
            jarvis_window = self.host._open_assistant_conversation(self.jarvis_session)
            edith_window = self.host._open_assistant_conversation(self.edith_session)

        self.assertNotEqual(id(jarvis_window), id(edith_window))
        self.assertEqual(set(self.host._assistant_conversation_windows), {
            self.jarvis_session.session_id, self.edith_session.session_id
        })
        self.assertEqual(jarvis_window._profile_name, self.profiles["jarvis"].display_name)
        self.assertEqual(edith_window._profile_name, self.profiles["edith"].display_name)
        self.assertIsNone(self.host._assistant_conversation_service)
        self.assertEqual(self.host.provider_construction_count, 0)

        # Reopening a session focuses the existing window instead of duplicating it.
        with patch("core.assistant_profiles.initialize_profiles", return_value=self.profiles):
            reopened = self.host._open_assistant_conversation(
                self.registry.get(self.jarvis_session.session_id, profile_id="jarvis")
            )
        self.assertIs(reopened, jarvis_window)
        self.assertEqual(len(self.host._assistant_conversation_windows), 2)

        jarvis_window._input.setText("Only JARVIS should receive this.")
        edith_window._input.setText("Only EDITH should receive this.")
        jarvis_window._send()
        edith_window._send()

        self.assertTrue(self.provider.done["jarvis"].wait(5))
        self.assertTrue(self.provider.done["edith"].wait(5))
        self._pump_until_idle((jarvis_window, edith_window))

        self.assertEqual(self.host.provider_construction_count, 1)
        self.assertIs(jarvis_window._service, self.provider)
        self.assertIs(edith_window._service, self.provider)
        self.assertEqual(self.provider.max_active, 2)
        self.assertCountEqual(
            self.provider.calls,
            [
                ("jarvis", "Only JARVIS should receive this."),
                ("edith", "Only EDITH should receive this."),
            ],
        )

        jarvis = self.registry.get(self.jarvis_session.session_id, profile_id="jarvis")
        edith = self.registry.get(self.edith_session.session_id, profile_id="edith")
        self.assertEqual(len(jarvis.messages), 2)
        self.assertEqual(len(edith.messages), 2)
        self.assertIn("Only JARVIS should receive this.", jarvis_window._transcript.toPlainText())
        self.assertIn("Private reply for JARVIS", jarvis_window._transcript.toPlainText())
        self.assertNotIn("Only EDITH should receive this.", jarvis_window._transcript.toPlainText())
        self.assertIn("Only EDITH should receive this.", edith_window._transcript.toPlainText())
        self.assertIn("Private reply for EDITH", edith_window._transcript.toPlainText())
        self.assertNotIn("Only JARVIS should receive this.", edith_window._transcript.toPlainText())

        # Deleting a session while its window is open makes that window read-only.
        self.registry.delete(self.edith_session.session_id, profile_id="edith")
        edith_window._input.setText("This must not reach the provider.")
        edith_window._send()
        self.assertFalse(edith_window._input.isEnabled())
        self.assertIn("deleted", edith_window._status.text().lower())
        self.assertEqual(len(self.provider.calls), 2)


if __name__ == "__main__":
    unittest.main()
