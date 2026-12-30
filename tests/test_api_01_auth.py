"""Developer platform: who may call the API, and what a crash report is allowed to say.

The matrix asks for API authentication, version handling and error reports. The quiet
failures are a token stored in the clear and a report that carries the secret:

- a token is shown once and only its hash is kept;
- a token may do what it was given and nothing else;
- an expired token is refused as expired, not as unknown;
- revoking works at once, and revoking nothing is refused;
- an old client is told the version it needs;
- a report keeps the error and the place, and takes the secrets out.
"""
import time
import unittest

from core import api_auth as api


class TokenTests(unittest.TestCase):
    def make(self, **kwargs):
        box = api.Api()
        issued = box.issue("desktop", ["read_files", "run_task"], **kwargs)
        return box, issued

    def test_a_token_is_shown_once_and_only_its_hash_is_kept(self):
        box, issued = self.make()
        token = issued["token"]
        self.assertTrue(token)
        stored = box.tokens["desktop"]
        self.assertNotIn(token, str(stored))
        self.assertIn("hash", stored)

    def test_a_token_may_do_what_it_was_given(self):
        box, issued = self.make()
        allowed = box.verify(issued["token"], "read_files")
        self.assertEqual(allowed["name"], "desktop")

    def test_a_token_may_not_do_anything_else(self):
        box, issued = self.make()
        with self.assertRaises(api.ApiError) as caught:
            box.verify(issued["token"], "delete_files")
        self.assertIn("may not", str(caught.exception))

    def test_a_token_that_is_not_ours_is_refused(self):
        box, _ = self.make()
        with self.assertRaises(api.ApiError):
            box.verify("made-up-token", "read_files")

    def test_an_expired_token_is_refused_as_expired(self):
        box = api.Api()
        issued = box.issue("desktop", ["read_files"], ttl_seconds=1)
        box.tokens["desktop"]["expires_at"] = time.time() - 1
        with self.assertRaises(api.ApiError) as caught:
            box.verify(issued["token"], "read_files")
        self.assertIn("expired", str(caught.exception))

    def test_revoking_stops_the_token_at_once(self):
        box, issued = self.make()
        box.revoke("desktop")
        with self.assertRaises(api.ApiError):
            box.verify(issued["token"], "read_files")

    def test_revoking_a_token_that_is_not_there_is_refused(self):
        with self.assertRaises(api.ApiError):
            api.Api().revoke("ghost")

    def test_two_clients_cannot_share_a_name(self):
        box, _ = self.make()
        with self.assertRaises(api.ApiError):
            box.issue("desktop", ["read_files"])

    def test_a_token_with_no_scopes_is_refused(self):
        with self.assertRaises(api.ApiError):
            api.Api().issue("desktop", [])

    def test_a_token_needs_a_client_name(self):
        with self.assertRaises(api.ApiError):
            api.Api().issue("  ", ["read_files"])

    def test_the_list_of_tokens_carries_nothing_usable_as_a_key(self):
        box, issued = self.make()
        listed = box.list_tokens()
        self.assertEqual([item["name"] for item in listed], ["desktop"])
        self.assertNotIn(issued["token"], str(listed))
        self.assertNotIn("hash", str(listed))


class VersionTests(unittest.TestCase):
    def test_a_current_client_is_accepted(self):
        self.assertEqual(api.Api().check_client(1)["api_version"], api.API_VERSION)

    def test_a_client_that_is_too_old_is_told_what_it_needs(self):
        with self.assertRaises(api.ApiError) as caught:
            api.Api(min_client_version=3).check_client(1)
        self.assertIn("at least 3", str(caught.exception))

    def test_a_version_that_is_not_a_number_is_refused(self):
        with self.assertRaises(api.ApiError):
            api.Api().check_client("new")


class ReportTests(unittest.TestCase):
    def test_a_report_keeps_the_error_and_the_place(self):
        report = api.error_report(RuntimeError("the window was gone"), where="window.py:12",
                                  doing="opening a file")
        self.assertEqual(report["type"], "RuntimeError")
        self.assertEqual(report["where"], "window.py:12")
        self.assertIn("opening a file", report["doing"])

    def test_a_secret_in_the_message_is_taken_out(self):
        report = api.error_report(RuntimeError("failed with sk-abcdef123456"), where="x")
        self.assertNotIn("sk-abcdef123456", str(report))
        self.assertIn("[redacted]", str(report))

    def test_a_secret_in_the_extra_fields_is_taken_out(self):
        report = api.error_report(RuntimeError("boom"), extra={
            "api_key": "abc123", "password": "hunter2", "user": "ahmed",
            "note": "Bearer abcdefghijkl"})
        self.assertEqual(report["extra"]["api_key"], "[redacted]")
        self.assertEqual(report["extra"]["password"], "[redacted]")
        self.assertEqual(report["extra"]["user"], "ahmed")
        self.assertNotIn("abcdefghijkl", report["extra"]["note"])

    def test_a_report_from_something_that_is_not_an_error_is_refused(self):
        with self.assertRaises(api.ApiError):
            api.error_report("not an error")


if __name__ == "__main__":
    unittest.main()
