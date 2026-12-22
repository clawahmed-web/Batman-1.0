"""P182: remote pairing controls expose private credential, QR and expiry context."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
PANEL = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "RemoteKeyOverlay"
)


def method(name):
    return next(
        node for node in PANEL.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class RemotePairingAccessibilityTests(unittest.TestCase):
    def test_panel_qr_manual_url_key_and_controls_are_named(self):
        source = ast.unparse(PANEL)
        for label in (
            "Remote phone pairing", "Phone pairing QR code",
            "Manual phone pairing URL", "Temporary phone pairing key",
            "Phone pairing key expiry and connection status",
            "Generate a new phone pairing key", "Dismiss remote phone pairing",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("Keep it private", source)

    def test_qr_and_manual_fallback_are_explained_without_exposing_secret_in_description(self):
        source = ast.unparse(PANEL)
        self.assertIn("Scan this QR code with the phone camera", source)
        self.assertIn("Selectable fallback address", source)
        self.assertIn("one-time key on the phone pairing page", source)
        self.assertNotIn('f"Temporary phone pairing key: {key}"', source)

    def test_expiry_and_connection_status_are_announced(self):
        tick = ast.unparse(method("_tick"))
        connected = ast.unparse(method("mark_connected"))
        self.assertIn("expires in", tick)
        self.assertIn("setAccessibleDescription", tick)
        self.assertIn("self._ctimer.stop()", connected)
        self.assertIn("Phone successfully connected", connected)
        self.assertIn("pairing countdown has stopped", connected)

    def test_new_key_refresh_and_error_states_update_accessible_context(self):
        refresh = ast.unparse(method("_refresh_key"))
        init = ast.unparse(method("__init__"))
        self.assertIn("A new one-time phone pairing key was generated", refresh)
        self.assertIn("Remote pairing connection error", init)
        self.assertIn("Windows firewall blocking remote pairing", init)


if __name__ == "__main__":
    unittest.main()
