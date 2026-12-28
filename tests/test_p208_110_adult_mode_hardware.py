"""P208.110: the machine is read, and a level is suggested without forcing it."""
import builtins
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode_hardware as hardware


def _machine(ram, vram=None, cpus=8):
    return {"cpu_count": cpus, "ram_total_mb": ram, "ram_available_mb": ram // 2, "vram_mb": vram}


class HardwareTests(unittest.TestCase):
    def test_a_strong_machine_suggests_the_large_level(self):
        choice = hardware.suggest(_machine(65536, vram=24576))
        self.assertEqual(choice["tier"], "C")
        self.assertEqual(choice["context_tokens"], 16384)

    def test_a_mid_machine_suggests_the_medium_level(self):
        choice = hardware.suggest(_machine(16384, vram=4096))
        self.assertEqual(choice["tier"], "B")
        self.assertEqual(choice["context_tokens"], 8192)

    def test_a_weak_machine_suggests_the_small_level(self):
        choice = hardware.suggest(_machine(8192))
        self.assertEqual(choice["tier"], "A")
        self.assertEqual(choice["context_tokens"], 4096)

    def test_unknown_video_memory_still_gives_a_level_and_says_so(self):
        choice = hardware.suggest(_machine(32768))
        self.assertEqual(choice["tier"], "B")
        self.assertIn("video memory unknown", choice["reason"])

    def test_the_context_grows_with_the_level(self):
        sizes = [hardware.suggest(_machine(ram))["context_tokens"] for ram in (8192, 16384, 65536)]
        self.assertEqual(sizes, sorted(sizes))

    def test_an_incomplete_reading_is_refused(self):
        with self.assertRaises(hardware.HardwareError):
            hardware.suggest({"cpu_count": 4})

    def test_the_snapshot_carries_what_the_screen_needs(self):
        data = hardware.snapshot()
        for key in ("cpu_count", "ram_total_mb", "ram_available_mb", "vram_mb", "platform", "source"):
            self.assertIn(key, data)
        self.assertGreaterEqual(data["cpu_count"], 1)

    def test_the_snapshot_falls_back_to_the_standard_library(self):
        real_import = builtins.__import__

        def refuse(name, *args, **kwargs):
            if name == "psutil":
                raise ImportError("psutil is not installed")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=refuse):
            data = hardware.snapshot()
        self.assertEqual(data["source"], "stdlib")
        self.assertGreaterEqual(data["cpu_count"], 1)

    def test_suggesting_writes_nothing_to_disk(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        with patch("core.paths.config_dir", return_value=Path(temp.name)):
            hardware.describe(_machine(16384))
            hardware.suggest(_machine(16384))
        self.assertEqual(list(Path(temp.name).iterdir()), [])

    def test_the_screen_rows_include_the_reason(self):
        rows = hardware.describe(_machine(16384, vram=8192))
        names = [row["name"] for row in rows]
        self.assertIn("Suggested level", names)
        self.assertIn("Why", names)

    def test_video_memory_reads_unknown_when_it_is_not_known(self):
        rows = {row["name"]: row["value"] for row in hardware.describe(_machine(8192))}
        self.assertEqual(rows["Video memory"], "unknown")


if __name__ == "__main__":
    unittest.main()
