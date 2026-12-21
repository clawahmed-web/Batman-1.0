"""Conservative classification of reconnect failures."""
import errno
import socket
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.failure_classifier import classify_failure


class FailureClassifierTests(unittest.TestCase):
    def test_timeout_and_connection_failures_are_transient(self):
        self.assertEqual(classify_failure(TimeoutError("read timeout")), "transient")
        self.assertEqual(classify_failure(ConnectionError("connection reset")), "transient")

    def test_only_known_network_os_errors_are_transient(self):
        self.assertEqual(
            classify_failure(OSError(errno.ECONNRESET, "connection reset")),
            "transient",
        )
        self.assertEqual(
            classify_failure(OSError(errno.EACCES, "permission denied")),
            "action_required",
        )
        self.assertEqual(
            classify_failure(OSError(None, "unknown operating system error")),
            "action_required",
        )

    def test_temporary_dns_failure_is_retryable_but_permanent_is_not(self):
        self.assertEqual(
            classify_failure(socket.gaierror(socket.EAI_AGAIN, "temporary failure")),
            "transient",
        )
        self.assertEqual(
            classify_failure(socket.gaierror(socket.EAI_NONAME, "name not known")),
            "action_required",
        )

    def test_http_status_codes_are_classified_conservatively(self):
        class HttpFailure(Exception):
            def __init__(self, code):
                super().__init__(f"provider returned {code}")
                self.status_code = code

        for code in (408, 425, 429, 500, 502, 503, 504):
            with self.subTest(code=code):
                self.assertEqual(classify_failure(HttpFailure(code)), "transient")
        for code in (400, 401, 403, 404, 409, 422):
            with self.subTest(code=code):
                self.assertEqual(classify_failure(HttpFailure(code)), "action_required")

    def test_known_provider_transient_messages_are_retryable(self):
        for message in ("RESOURCE_EXHAUSTED", "DEADLINE_EXCEEDED", "503 unavailable"):
            with self.subTest(message=message):
                self.assertEqual(classify_failure(RuntimeError(message)), "transient")

    def test_unknown_programming_errors_fail_closed(self):
        self.assertEqual(classify_failure(AttributeError("missing field")), "action_required")
        self.assertEqual(classify_failure(TypeError("unexpected local type")), "action_required")
        self.assertEqual(classify_failure(RuntimeError("unexpected condition")), "action_required")

    def test_mixed_exception_group_is_not_retried(self):
        group = ExceptionGroup(
            "mixed",
            [TimeoutError("temporary"), ValueError("local programming fault")],
        )
        self.assertEqual(classify_failure(group), "action_required")

    def test_all_transient_exception_group_is_retryable(self):
        group = ExceptionGroup(
            "network",
            [TimeoutError("read timeout"), ConnectionError("connection reset")],
        )
        self.assertEqual(classify_failure(group), "transient")

    def test_production_supervisor_uses_conservative_classifier(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("from core.failure_classifier import classify_failure", source)
        self.assertIn('if classify_failure(e) == "transient":', source)
        self.assertIn("Automatic reconnect stopped", source)


if __name__ == "__main__":
    unittest.main()
