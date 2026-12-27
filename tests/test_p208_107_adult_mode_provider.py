"""P208.107: the engine's provider contract, exercised with a fake backend."""
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_provider as provider, adult_mode_storage as storage


def _request(**overrides):
    values = {"text": "hello", "profile_id": "explicit-jarvis", "session_id": "s-1"}
    values.update(overrides)
    return provider.ProviderRequest(**values)


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class AdultModeProviderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_the_fake_backend_answers_without_a_model(self):
        backend = provider.FakeBackend(replies=("first", "second"))
        self.assertEqual(provider.request(backend, _request()).text, "first")
        self.assertEqual(provider.request(backend, _request()).text, "second")

    def test_the_request_reaches_the_backend_intact(self):
        backend = provider.FakeBackend()
        provider.request(backend, _request(text="a line"))
        self.assertEqual(backend.requests[0].text, "a line")
        self.assertEqual(backend.requests[0].session_id, "s-1")

    def test_an_empty_request_is_refused(self):
        with self.assertRaises(provider.ProviderError):
            _request(text="   ")

    def test_a_request_needs_its_session_and_profile(self):
        with self.assertRaises(provider.ProviderError):
            _request(profile_id="")
        with self.assertRaises(provider.ProviderError):
            _request(session_id="")

    def test_cancelling_before_the_turn_returns_a_cancelled_result(self):
        backend = provider.FakeBackend()
        backend.cancel()
        result = provider.request(backend, _request())
        self.assertFalse(result.ok)
        self.assertEqual(result.finish_reason, "cancelled")

    def test_a_backend_error_comes_back_as_a_result_not_an_exception(self):
        backend = provider.FakeBackend(fail_with="engine stopped")
        result = provider.request(backend, _request())
        self.assertEqual(result.error, "engine stopped")
        self.assertFalse(result.ok)

    def test_the_fake_backend_opens_no_socket(self):
        def refuse(*_args, **_kwargs):
            raise AssertionError("the fake backend must not reach the network")

        backend = provider.FakeBackend()
        with patch.object(socket, "socket", refuse), patch.object(socket, "create_connection", refuse):
            self.assertTrue(provider.request(backend, _request()).ok)

    def test_a_cloud_backend_needs_recorded_consent(self):
        cloud = provider.FakeBackend(
            descriptor=provider.ProviderDescriptor(
                name="cloud", local=False, requires_download=False, license="vendor"
            )
        )
        with self.assertRaises(provider.CloudConsentRequired):
            provider.request(cloud, _request())
        self.assertEqual(provider.request(cloud, _request(), cloud_consent=True).text,
                         "This is a scripted reply.")

    def test_the_engine_opens_only_while_the_mode_is_unlocked(self):
        adult_mode.lock()
        with self.assertRaises(storage.AdultModeStorageError):
            provider.request(provider.FakeBackend(), _request())

    def test_a_backend_without_a_descriptor_is_refused(self):
        class Nameless:
            def complete(self, item):
                return provider.ProviderResult(text="x")

        with self.assertRaises(provider.ProviderError):
            provider.request(Nameless(), _request())

    def test_the_model_list_shows_the_licence_before_any_download(self):
        rows = provider.descriptors([provider.FakeBackend()])
        self.assertEqual(rows[0]["name"], "fake")
        self.assertFalse(rows[0]["requires_download"])
        self.assertEqual(rows[0]["license"], "test only")

    def test_a_descriptor_must_say_whether_it_is_local(self):
        with self.assertRaises(provider.ProviderError):
            provider.ProviderDescriptor(name="", local=True, requires_download=False)


if __name__ == "__main__":
    unittest.main()
