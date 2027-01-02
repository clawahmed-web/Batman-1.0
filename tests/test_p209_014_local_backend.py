"""The private studio's turns run on a model on this machine, and the screen actually has one.

Two things were wrong before this suite: the studio was opened with no backend, so its send button
did nothing at all; and core.model_router had passing tests and no caller anywhere in the app.

These tests hold the fix: the backend the screen gets declares itself local, it asks the router
which model may answer a private task, it refuses with the reason when no local model fits instead
of reaching for a cloud one, and a model that fails or returns nothing comes back as an error on
the result rather than an exception in the middle of a story.

Everything here is pure except the last test, which only needs Qt to check the screen is wired.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import adult_mode_provider as provider
from core import local_model_backend, model_router

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; studio-backend-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def a_request(text: str = "who is at the harbour?") -> provider.ProviderRequest:
    return provider.ProviderRequest(text=text, profile_id="explicit-jarvis", session_id="s-1")


class BackendTests(unittest.TestCase):
    """What the backend is, and what it does with an answer, a failure and a refusal."""

    def test_it_declares_itself_as_running_on_this_machine(self):
        backend = local_model_backend.backend()
        self.assertTrue(backend.descriptor.local)
        self.assertFalse(backend.descriptor.requires_download)
        self.assertEqual(backend.descriptor.name, "this machine")

    def test_the_mode_accepts_it_as_a_backend(self):
        # adult_mode_provider.request refuses anything that does not declare what it is.
        backend = local_model_backend.backend()
        self.assertIsInstance(backend.descriptor, provider.ProviderDescriptor)

    def test_an_answer_comes_back_with_the_text_and_the_model_that_answered(self):
        seen = {}

        def client(prompt, model=""):
            seen["prompt"], seen["model"] = prompt, model
            return "  Mara looks up from the chart.  "

        backend = local_model_backend.backend(client=client, model_name="llama3.2",
                                              provider_name="ollama")
        result = backend.complete(a_request())
        self.assertEqual(result.text, "Mara looks up from the chart.")
        self.assertTrue(result.ok)
        self.assertEqual(seen["model"], "llama3.2")
        self.assertIn("harbour", seen["prompt"])

    def test_the_router_picks_the_model_and_it_is_a_local_one(self):
        picked = {}

        def client(prompt, model=""):
            picked["model"] = model
            return "ok"

        backend = local_model_backend.backend(client=client, model_name="qwen2.5",
                                              provider_name="ollama")
        backend.complete(a_request())
        chosen = model_router.choose(backend.models(), model_router.Need(kind=model_router.PRIVATE))
        self.assertEqual(picked["model"], chosen["model"])
        self.assertTrue(backend.models()[0].is_local)
        self.assertEqual(backend.models()[0].cost_per_1k, 0.0)

    def test_no_local_model_means_a_refusal_and_the_client_is_never_called(self):
        called = []
        backend = local_model_backend.backend(client=lambda prompt, model="": called.append(prompt))
        backend.models = lambda: []                     # nothing on this machine to answer with
        result = backend.complete(a_request())
        self.assertFalse(result.ok)
        self.assertEqual(result.finish_reason, "refused")
        self.assertIn("this machine", result.error)
        self.assertEqual(called, [])

    def test_a_client_that_fails_is_an_error_on_the_result_not_an_exception(self):
        def client(prompt, model=""):
            raise RuntimeError("Cannot connect to Ollama at http://localhost:11434")

        backend = local_model_backend.backend(client=client, model_name="llama3.2")
        result = backend.complete(a_request())
        self.assertFalse(result.ok)
        self.assertIn("Ollama", result.error)

    def test_a_model_that_says_nothing_is_not_a_turn(self):
        backend = local_model_backend.backend(client=lambda prompt, model="": "   ",
                                              model_name="llama3.2")
        result = backend.complete(a_request())
        self.assertFalse(result.ok)
        self.assertEqual(result.finish_reason, "empty")

    def test_a_cancelled_backend_does_not_call_the_model(self):
        called = []
        backend = local_model_backend.backend(client=lambda prompt, model="": called.append(prompt),
                                              model_name="llama3.2")
        backend.cancel()
        self.assertEqual(backend.complete(a_request()).finish_reason, "cancelled")
        self.assertEqual(called, [])

    def test_it_refuses_anything_that_is_not_a_request(self):
        with self.assertRaises(provider.ProviderError):
            local_model_backend.backend().complete("just a string")


@NEEDS_QT
@unittest.skipUnless(__import__("core.adult_mode", fromlist=["available"]).available(),
                     "argon2-cffi is not installed here")
class ScreenTests(unittest.TestCase):
    """The studio screen is opened with that backend, which it never had before."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        from core import adult_mode

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        adult_mode.activate("correct horse battery", confirm_adult=True)

    def test_the_studio_opener_hands_the_screen_a_backend(self):
        from core.i18n import t
        from gui import adult_mode_screens

        qt_app()
        openers = dict(adult_mode_screens.adult_mode_screens())
        studio = openers[t("adult_mode.studio_title")](None)
        try:
            self.assertIsNotNone(studio._backend)
            self.assertTrue(studio._backend.descriptor.local)
        finally:
            studio.close()


if __name__ == "__main__":
    unittest.main()
