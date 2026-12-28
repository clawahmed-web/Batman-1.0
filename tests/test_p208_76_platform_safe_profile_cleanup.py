"""P208.76 platform capability gates for recursive profile cleanup."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import core.profile_lifecycle as lifecycle


class ProfileRemovalPlatformCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-76-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_recursive_cleanup_fails_closed_without_descriptor_safe_rmtree(self):
        target = self.root / "quarantine"
        target.mkdir()
        sentinel = target / "avatar.vrm"
        sentinel.write_bytes(b"preserve-on-unsupported-platform")

        with patch.object(lifecycle.shutil.rmtree, "avoids_symlink_attacks", False, create=True):
            with self.assertRaisesRegex(OSError, "without descriptor-safe rmtree support"):
                lifecycle._remove_path(target)

        self.assertTrue(target.is_dir())
        self.assertEqual(sentinel.read_bytes(), b"preserve-on-unsupported-platform")

    def test_descriptor_safe_recursive_cleanup_removes_owned_tree(self):
        if not getattr(lifecycle.shutil.rmtree, "avoids_symlink_attacks", False):
            self.skipTest("This Python/platform does not provide descriptor-safe shutil.rmtree")
        target = self.root / "quarantine"
        nested = target / "nested"
        nested.mkdir(parents=True)
        (nested / "avatar.vrm").write_bytes(b"owned-avatar")

        lifecycle._remove_path(target)

        self.assertFalse(target.exists())

    def test_regular_file_cleanup_does_not_require_recursive_rmtree(self):
        target = self.root / "journal.tmp"
        target.write_bytes(b"temporary")
        with patch.object(lifecycle.shutil.rmtree, "avoids_symlink_attacks", False, create=True):
            lifecycle._remove_path(target)
        self.assertFalse(target.exists())

    def test_symlink_cleanup_unlinks_link_without_following_target(self):
        target = self.root / "external"
        target.mkdir()
        sentinel = target / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")
        link = self.root / "quarantine-link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Directory symlink creation unavailable: {exc}")

        lifecycle._remove_path(link)

        self.assertFalse(link.is_symlink())
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
