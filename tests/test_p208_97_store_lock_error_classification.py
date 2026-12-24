"""P208.97: platform-specific OS lock error classification."""
import errno
import unittest
from unittest.mock import patch

from core.resource_capabilities import ResourceCapabilityManager


class StoreLockErrorClassificationTests(unittest.TestCase):
    def test_posix_permission_denied_is_not_lock_contention(self):
        with patch("core.resource_capabilities.os.name", "posix"):
            self.assertFalse(
                ResourceCapabilityManager._is_lock_contention(
                    PermissionError(errno.EACCES, "permission denied")
                )
            )

    def test_posix_would_block_is_lock_contention(self):
        with patch("core.resource_capabilities.os.name", "posix"):
            self.assertTrue(
                ResourceCapabilityManager._is_lock_contention(
                    BlockingIOError(errno.EAGAIN, "resource temporarily unavailable")
                )
            )

    def test_windows_access_denied_is_lock_contention(self):
        with patch("core.resource_capabilities.os.name", "nt"):
            self.assertTrue(
                ResourceCapabilityManager._is_lock_contention(
                    PermissionError(errno.EACCES, "lock is held")
                )
            )

    def test_windows_lock_violation_is_lock_contention(self):
        error = OSError("lock violation")
        error.winerror = 33
        with patch("core.resource_capabilities.os.name", "nt"):
            self.assertTrue(
                ResourceCapabilityManager._is_lock_contention(error)
            )

    def test_unrelated_windows_io_error_is_not_contention(self):
        error = OSError(errno.EIO, "device I/O error")
        error.winerror = 1117
        with patch("core.resource_capabilities.os.name", "nt"):
            self.assertFalse(
                ResourceCapabilityManager._is_lock_contention(error)
            )


if __name__ == "__main__":
    unittest.main()
