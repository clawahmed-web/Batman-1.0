"""P208.88 safe read/list adapter regressions."""
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from core import resource_file_access as access


class CaptureBroker:
    def __init__(self):
        self.request_args = None

    def request(self, *args, **kwargs):
        self.request_args = (args, kwargs)
        return "approval_pending"


class SafeFileAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root_patch = patch.object(access, "_ALLOWED_ROOT", self.home)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.profile_patch = patch(
            "core.resource_file_access.runtime_profile_id", return_value="jarvis"
        )
        self.profile_patch.start()
        self.addCleanup(self.profile_patch.stop)

    @unittest.skipIf(os.name == "nt", "Windows native no-follow handle backend is intentionally fail-closed")
    def test_read_request_is_bound_to_trusted_profile_and_exact_file(self):
        target = self.home / "notes.txt"
        target.write_text("private notes", encoding="utf-8")
        broker = CaptureBroker()
        self.assertEqual(
            access.request_file_read(str(target), broker=broker),
            "approval_pending",
        )
        args, _kwargs = broker.request_args
        self.assertEqual(args[:4], ("jarvis", "file", "read", str(target)))
        self.assertEqual(args[4], "Read a local file")
        self.assertIn(str(target), args[5])
        self.assertEqual(args[6](), "private notes")

    @unittest.skipIf(os.name == "nt", "Windows handle-pinned directory enumeration is intentionally fail-closed")
    def test_folder_listing_is_bound_to_exact_folder_and_does_not_follow_links(self):
        folder = self.home / "docs"
        folder.mkdir()
        (folder / "a.txt").write_text("a", encoding="utf-8")
        broker = CaptureBroker()
        self.assertEqual(
            access.request_folder_listing(str(folder), broker=broker),
            "approval_pending",
        )
        args, _kwargs = broker.request_args
        self.assertEqual(args[:4], ("jarvis", "folder", "list", str(folder)))
        self.assertIn("file · 1 bytes: a.txt", args[6]())

    @unittest.skipUnless(os.name == "nt", "Windows-only fail-closed backend check")
    def test_windows_file_and_folder_io_fail_closed_without_native_handles(self):
        file_path = self.home / "safe.txt"
        file_path.write_text("safe", encoding="utf-8")
        folder = self.home / "folder"
        folder.mkdir()
        file_target, file_snapshot = access._canonical_target(str(file_path), "file")
        folder_target, folder_snapshot = access._canonical_target(str(folder), "folder")
        with self.assertRaises(access.ResourceAccessError):
            access._read_file(file_target, file_snapshot)
        with self.assertRaises(access.ResourceAccessError):
            access._list_folder(folder_target, folder_snapshot)

    @unittest.skipIf(os.name == "nt", "Windows folder listing intentionally fails closed")
    def test_folder_listing_marks_child_symlink_without_following_it(self):
        folder = self.home / "docs"
        folder.mkdir()
        secret = self.home / "secret.txt"
        secret.write_text("must not be read", encoding="utf-8")
        link = folder / "shortcut.txt"
        try:
            link.symlink_to(secret)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this runner")
        path, snapshot = access._canonical_target(str(folder), "folder")
        rendered = access._list_folder(path, snapshot)
        self.assertIn("link (not followed): shortcut.txt", rendered)
        self.assertNotIn("must not be read", rendered)

    def test_parent_traversal_is_rejected_before_broker(self):
        broker = CaptureBroker()
        with self.assertRaises(access.ResourceAccessError):
            access.request_file_read(str(self.home / ".." / "outside.txt"), broker=broker)
        self.assertIsNone(broker.request_args)

    def test_outside_home_target_is_rejected(self):
        broker = CaptureBroker()
        with self.assertRaises(access.ResourceAccessError):
            access.request_folder_listing(str(self.home.parent), broker=broker)
        self.assertIsNone(broker.request_args)

    def test_symlinked_file_is_rejected(self):
        target = self.home / "real.txt"
        target.write_text("secret", encoding="utf-8")
        link = self.home / "link.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this runner")
        with self.assertRaises(access.ResourceAccessError):
            access.request_file_read(str(link), broker=CaptureBroker())

    def test_symlinked_parent_is_rejected(self):
        real = self.home / "real"
        real.mkdir()
        alias = self.home / "alias"
        try:
            alias.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this runner")
        with self.assertRaises(access.ResourceAccessError):
            access.request_folder_listing(str(alias), broker=CaptureBroker())

    def test_non_regular_file_and_non_directory_are_rejected(self):
        folder = self.home / "folder"
        folder.mkdir()
        with self.assertRaises(access.ResourceAccessError):
            access.request_file_read(str(folder), broker=CaptureBroker())
        file_path = self.home / "file.txt"
        file_path.write_text("x", encoding="utf-8")
        with self.assertRaises(access.ResourceAccessError):
            access.request_folder_listing(str(file_path), broker=CaptureBroker())

    @unittest.skipIf(os.name == "nt", "Windows file I/O intentionally fails closed")
    def test_file_size_limit_is_enforced_before_open(self):
        target = self.home / "large.bin"
        target.write_bytes(b"x" * (access.MAX_FILE_BYTES + 1))
        path, snapshot = access._canonical_target(str(target), "file")
        with self.assertRaises(access.ResourceAccessError):
            access._read_file(path, snapshot)

    @unittest.skipIf(os.name == "nt", "Windows file I/O intentionally fails closed")
    def test_changed_file_identity_is_rejected(self):
        target = self.home / "notes.txt"
        target.write_text("before", encoding="utf-8")
        path, snapshot = access._canonical_target(str(target), "file")
        target.write_text("after", encoding="utf-8")
        with self.assertRaises(access.ResourceAccessError):
            access._read_file(path, snapshot)

    def test_no_mutation_or_execution_surface_is_exported(self):
        for forbidden in ("write_file", "delete_file", "move_file", "execute_file",
                          "launch_app", "open_url"):
            self.assertFalse(hasattr(access, forbidden))


if __name__ == "__main__":
    unittest.main()
