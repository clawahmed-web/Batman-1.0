from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core import audio_devices


class TopologyChangeDetectorTests(unittest.TestCase):
    def test_requires_two_matching_changed_snapshots(self):
        detector = audio_devices.TopologyChangeDetector(
            initial=("headphones",), confirmations=2
        )

        self.assertFalse(detector.observe(("headphones", "usb mic")))
        self.assertTrue(detector.observe(("headphones", "usb mic")))
        self.assertFalse(detector.observe(("headphones", "usb mic")))

    def test_transient_change_that_returns_to_baseline_is_ignored(self):
        detector = audio_devices.TopologyChangeDetector(
            initial=("built-in",), confirmations=2
        )

        self.assertFalse(detector.observe(("built-in", "usb")))
        self.assertFalse(detector.observe(("built-in",)))
        self.assertFalse(detector.observe(("built-in", "usb")))
        self.assertTrue(detector.observe(("built-in", "usb")))

    def test_new_baseline_can_detect_a_later_removal(self):
        detector = audio_devices.TopologyChangeDetector(
            initial=("built-in",), confirmations=2
        )

        self.assertFalse(detector.observe(("built-in", "usb")))
        self.assertTrue(detector.observe(("built-in", "usb")))
        self.assertFalse(detector.observe(("built-in",)))
        self.assertTrue(detector.observe(("built-in",)))

    def test_missing_initial_snapshot_is_seeded_without_reconnect(self):
        detector = audio_devices.TopologyChangeDetector(confirmations=2)

        self.assertFalse(detector.observe(("default",)))
        self.assertFalse(detector.observe(("default", "headset")))
        self.assertTrue(detector.observe(("default", "headset")))


class AudioTopologySnapshotTests(unittest.TestCase):
    def test_snapshot_includes_endpoints_and_default_device_ids(self):
        fake = types.SimpleNamespace(
            query_devices=lambda: [
                {"name": "Built-in", "max_input_channels": 1,
                 "max_output_channels": 2, "hostapi": 0},
                {"name": "USB headset", "max_input_channels": 1,
                 "max_output_channels": 2, "hostapi": 1},
                {"name": "Pseudo sink", "max_input_channels": 0,
                 "max_output_channels": 0, "hostapi": 0},
            ],
            default=types.SimpleNamespace(device=(1, 0)),
        )
        with patch.dict(sys.modules, {"sounddevice": fake}):
            snapshot = audio_devices.topology_snapshot()

        endpoints, defaults = snapshot
        self.assertEqual(
            endpoints,
            (
                (0, "Built-in", 1, 2, 0),
                (1, "USB headset", 1, 2, 1),
            ),
        )
        self.assertEqual(defaults, (1, 0))

    def test_snapshot_handles_missing_default_device(self):
        fake = types.SimpleNamespace(
            query_devices=lambda: [
                {"name": "Speakers", "max_input_channels": 0,
                 "max_output_channels": 2, "hostapi": 0},
            ],
            default=types.SimpleNamespace(device=None),
        )
        with patch.dict(sys.modules, {"sounddevice": fake}):
            snapshot = audio_devices.topology_snapshot()

        self.assertEqual(snapshot[1], (-1, -1))

    def test_snapshot_does_not_open_or_probe_streams(self):
        fake = types.SimpleNamespace(
            query_devices=lambda: [
                {"name": "Mic", "max_input_channels": 1,
                 "max_output_channels": 0, "hostapi": 0},
            ],
            default=types.SimpleNamespace(device=(0, -1)),
        )
        with patch.dict(sys.modules, {"sounddevice": fake}):
            audio_devices.topology_snapshot()

        self.assertFalse(hasattr(fake, "RawOutputStream"))
        self.assertFalse(hasattr(fake, "InputStream"))


class AudioHotplugIntegrationTests(unittest.TestCase):
    def test_session_starts_topology_watcher(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("tg.create_task(self._watch_audio_topology())", source)
        self.assertIn("async def _watch_audio_topology(self):", source)
        self.assertIn("asyncio.to_thread(audio_devices.topology_snapshot)", source)
        self.assertIn('reason="audio device availability"', source)
        self.assertIn("keep_context=True", source)


if __name__ == "__main__":
    unittest.main()
