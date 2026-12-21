from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import audio_devices


class RoutingStatusTests(unittest.TestCase):
    def _fake_sounddevice(self, devices, default=(0, 1), apis=None):
        return types.SimpleNamespace(
            query_devices=lambda: devices,
            query_hostapis=lambda: [{"name": name} for name in (apis or ["MME", "WASAPI"])],
            default=types.SimpleNamespace(device=default),
        )

    def test_selected_microphone_reports_configured_target_and_host_api(self):
        fake = self._fake_sounddevice([
            {"name": "Built-in Mic", "max_input_channels": 1,
             "max_output_channels": 0, "hostapi": 0},
            {"name": "USB Mic", "max_input_channels": 1,
             "max_output_channels": 0, "hostapi": 1},
        ], default=(0, -1))
        with patch.dict(sys.modules, {"sounddevice": fake}):
            status = audio_devices.routing_status("USB Mic", "input")

        self.assertEqual(status["state"], "selected")
        self.assertEqual(status["configured"], "USB Mic")
        self.assertEqual(status["target"], "USB Mic")
        self.assertEqual(status["host_api"], "WASAPI")
        self.assertFalse(status["fallback"])

    def test_missing_saved_output_reports_system_default_fallback(self):
        fake = self._fake_sounddevice([
            {"name": "Built-in Mic", "max_input_channels": 1,
             "max_output_channels": 0, "hostapi": 0},
            {"name": "Laptop Speakers", "max_input_channels": 0,
             "max_output_channels": 2, "hostapi": 0},
        ], default=(0, 1))
        with patch.dict(sys.modules, {"sounddevice": fake}):
            status = audio_devices.routing_status("USB Headset", "output")

        self.assertEqual(status["state"], "fallback")
        self.assertEqual(status["target"], "Laptop Speakers")
        self.assertTrue(status["fallback"])
        self.assertFalse(status["present"])

    def test_system_default_selection_reports_default_endpoint(self):
        fake = self._fake_sounddevice([
            {"name": "Laptop Mic", "max_input_channels": 1,
             "max_output_channels": 0, "hostapi": 0},
            {"name": "USB Speakers", "max_input_channels": 0,
             "max_output_channels": 2, "hostapi": 1},
        ], default=(0, 1))
        with patch.dict(sys.modules, {"sounddevice": fake}):
            status = audio_devices.routing_status("", "output")

        self.assertEqual(status["state"], "system-default")
        self.assertEqual(status["target"], "USB Speakers")
        self.assertEqual(status["host_api"], "WASAPI")

    def test_no_default_output_is_reported_as_unavailable(self):
        fake = self._fake_sounddevice([
            {"name": "Laptop Mic", "max_input_channels": 1,
             "max_output_channels": 0, "hostapi": 0},
        ], default=(0, -1))
        with patch.dict(sys.modules, {"sounddevice": fake}):
            status = audio_devices.routing_status("", "output")

        self.assertEqual(status["state"], "unavailable")
        self.assertIsNone(status["target_index"])

    def test_invalid_direction_is_rejected(self):
        with self.assertRaises(ValueError):
            audio_devices.routing_status("", "monitor")

    def test_status_does_not_open_or_probe_streams(self):
        fake = self._fake_sounddevice([
            {"name": "USB Mic", "max_input_channels": 1,
             "max_output_channels": 0, "hostapi": 1},
        ])
        with patch.dict(sys.modules, {"sounddevice": fake}):
            audio_devices.routing_status("USB Mic", "input")

        self.assertFalse(hasattr(fake, "RawOutputStream"))
        self.assertFalse(hasattr(fake, "InputStream"))


class RoutingDashboardIntegrationTests(unittest.TestCase):
    def test_audio_overlay_has_worker_backed_live_dashboard(self):
        source = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        self.assertIn("_routing_result = pyqtSignal(object)", source)
        self.assertIn("QTimer(self)", source)
        self.assertIn("self._routing_timer.setInterval(4000)", source)
        self.assertIn("threading.Thread(target=_work", source)
        self.assertIn("audio_devices import routing_status", source)
        self.assertIn("FALLBACK — saved device missing", source)
        self.assertIn("Topology only — TEST checks live signal.", source)

    def test_dashboard_does_not_probe_or_open_audio_streams(self):
        source = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        start = source.index("    def _refresh_routing(self):")
        end = source.index("    def _apply_volume(self):", start)
        dashboard = source[start:end]
        self.assertIn("routing_status(input_name, \"input\")", dashboard)
        self.assertIn("routing_status(output_name, \"output\")", dashboard)
        self.assertNotIn("audio_devices.resolve(", dashboard)
        self.assertNotIn("RawInputStream(", dashboard)
        self.assertNotIn("RawOutputStream(", dashboard)


if __name__ == "__main__":
    unittest.main()
