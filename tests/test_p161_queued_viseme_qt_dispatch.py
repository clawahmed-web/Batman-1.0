"""P161 verifies real Qt queued delivery for WebEngine viseme dispatch."""
import ast
import threading
import time
import unittest
from pathlib import Path

try:
    from PyQt6.QtCore import QCoreApplication, QObject, Qt, pyqtSignal, pyqtSlot
except ImportError:  # Core-only discovery jobs do not all install the optional Qt UI.
    QCoreApplication = QObject = Qt = pyqtSignal = pyqtSlot = None

QT_AVAILABLE = QCoreApplication is not None

ROOT = Path(__file__).resolve().parents[1]
WINDOW_PATH = ROOT / "app" / "gui" / "window.py"
SOURCE = WINDOW_PATH.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MAIN_WINDOW = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
)


if QT_AVAILABLE:
    class _Emitter(QObject):
        delivered = pyqtSignal(object)


    class _Receiver(QObject):
        def __init__(self):
            super().__init__()
            self.calls = []
            self.called = threading.Event()

        @pyqtSlot(object)
        def receive(self, payload):
            self.calls.append((threading.get_ident(), payload))
            self.called.set()


class QueuedVisemeQtDispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (QCoreApplication.instance() or QCoreApplication([])) if QT_AVAILABLE else None

    def test_production_viseme_connections_are_explicitly_queued(self):
        required = {
            "_push_visemes_on_ui_thread",
            "_clear_visemes_on_ui_thread",
        }
        found = set()
        for node in ast.walk(MAIN_WINDOW):
            if not isinstance(node, ast.Call):
                continue
            if not isinstance(node.func, ast.Attribute) or node.func.attr != "connect":
                continue
            if not node.args or not isinstance(node.args[0], ast.Attribute):
                continue
            receiver = node.args[0].attr
            if receiver not in required:
                continue
            self.assertGreaterEqual(
                len(node.args), 2,
                f"{receiver} must declare an explicit queued connection",
            )
            mode = node.args[1]
            self.assertIsInstance(mode, ast.Attribute)
            self.assertEqual(mode.attr, "QueuedConnection")
            self.assertIsInstance(mode.value, ast.Attribute)
            self.assertEqual(mode.value.attr, "ConnectionType")
            found.add(receiver)
        self.assertEqual(found, required)

    @unittest.skipUnless(QT_AVAILABLE, "PyQt6 is installed by the dedicated P161 Qt workflow")
    def test_worker_emission_is_delivered_on_receiver_thread(self):
        emitter = _Emitter()
        receiver = _Receiver()
        main_thread = threading.get_ident()
        payload = ([(0.7, 0.6, -0.2)], 0.02, 123.0, 41)
        emitter.delivered.connect(
            receiver.receive, Qt.ConnectionType.QueuedConnection
        )

        worker = threading.Thread(target=lambda: emitter.delivered.emit(payload))
        worker.start()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive(), "emitter worker did not finish")
        self.assertEqual(receiver.calls, [], "queued slot ran before GUI event processing")

        deadline = time.monotonic() + 2
        while not receiver.called.is_set() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.001)

        self.assertTrue(receiver.called.is_set(), "queued slot was not delivered")
        self.assertEqual(len(receiver.calls), 1)
        thread_id, received = receiver.calls[0]
        self.assertEqual(thread_id, main_thread)
        self.assertEqual(received, payload)


if __name__ == "__main__":
    unittest.main()
