"""A hosted model is asked about once, on a screen, and nothing leaves before the yes.

The gate is the point: `gemini.client()` builds every cloud call in this app, so the check sits
there. These tests hold the six rules: off until yes, the answer belongs to one model, the screen
names exactly what leaves, refusing is the same size as agreeing, the answer is kept with its date
and can be taken back, and with no key the screen says so instead of promising.
"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import model_consent as consent
from core import paths
from core.i18n import t

try:  # the source-only review jobs have no Qt
    import PyQt6.QtWidgets  # noqa: F401
    HAS_QT = True
except ImportError:
    HAS_QT = False
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here")


class Isolated(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict(os.environ, {"LOCALAPPDATA": str(self.root)}).start()
        (self.root / "Batman" / "config").mkdir(parents=True, exist_ok=True)
        self.addCleanup(patch.stopall)


class TheGateTests(Isolated):
    def test_a_send_stops_when_nobody_said_yes(self):
        with self.assertRaises(consent.CloudConsentRequired):
            consent.require_cloud(consent.GEMINI, profile_id="alfred")

    def test_the_stop_names_the_model_and_what_it_would_take(self):
        try:
            consent.require_cloud(consent.GEMINI, profile_id="alfred")
        except consent.CloudConsentRequired as exc:
            self.assertIn("gemini-live", str(exc))
            self.assertIn("the words you type", str(exc))
        else:
            self.fail("the gate let a send through")

    def test_a_yes_lets_it_through(self):
        consent.record_cloud_consent(consent.GEMINI, profile_id="alfred", accepted=True)
        consent.require_cloud(consent.GEMINI, profile_id="alfred")

    def test_a_no_still_stops_it(self):
        consent.record_cloud_consent(consent.GEMINI, profile_id="alfred", accepted=False)
        with self.assertRaises(consent.CloudConsentRequired):
            consent.require_cloud(consent.GEMINI, profile_id="alfred")

    def test_one_assistants_yes_does_not_open_it_for_another(self):
        consent.record_cloud_consent(consent.GEMINI, profile_id="alfred", accepted=True)
        with self.assertRaises(consent.CloudConsentRequired):
            consent.require_cloud(consent.GEMINI, profile_id="jarvis")

    def test_configured_says_what_each_model_state_is(self):
        self.assertEqual(consent.configured("alfred")[0]["state"], "not asked")
        consent.record_cloud_consent(consent.GEMINI, profile_id="alfred", accepted=False)
        self.assertEqual(consent.configured("alfred")[0]["state"], "refused")

    def test_no_key_is_reported_without_building_a_client(self):
        self.assertFalse(consent.has_key())
        (paths.config_dir() / "api_keys.json").write_text('{"gemini_api_key": "abc"}', encoding="utf-8")
        self.assertTrue(consent.has_key())


@NEEDS_QT
class TheScreenTests(Isolated):
    def build(self, **kwargs):
        from PyQt6.QtWidgets import QApplication
        from gui.cloud_consent_screen import CloudConsentScreen
        self.app = QApplication.instance() or QApplication(['batman-tests'])
        screen = CloudConsentScreen(profile_id="alfred", **kwargs)
        self.addCleanup(screen.deleteLater)
        return screen

    def test_the_screen_names_what_leaves(self):
        screen = self.build()
        self.assertIn("the words you type", str(screen.rows()[0]["sends"]))
        self.assertNotIn("data", " ".join(screen.rows()[0]["sends"]).lower())

    def test_agreeing_is_recorded_with_its_date(self):
        screen = self.build(has_key=True)
        self.assertTrue(screen.allow("gemini-live"))
        row = consent.cloud_consent(consent.GEMINI, profile_id="alfred")
        self.assertTrue(row["accepted"])
        self.assertIsInstance(row["at"], float)

    def test_refusing_is_one_click_too(self):
        screen = self.build(has_key=True)
        self.assertTrue(screen.refuse("gemini-live"))
        self.assertTrue(consent.refusal_remembered(consent.GEMINI, profile_id="alfred"))

    def test_taking_it_back_needs_a_new_answer(self):
        screen = self.build(has_key=True)
        screen.allow("gemini-live")
        self.assertTrue(screen.withdraw("gemini-live"))
        self.assertFalse(consent.may_send(consent.GEMINI, profile_id="alfred"))

    def test_without_a_key_the_screen_says_so_and_offers_nothing(self):
        screen = self.build(has_key=False)
        self.assertFalse(screen.buttons_enabled())
        self.assertIn("no key", screen._status.text() or "")

    def test_without_a_connection_it_says_so(self):
        screen = self.build(online=False, has_key=True)
        self.assertFalse(screen.buttons_enabled())

    def _texts(self, screen):
        from PyQt6.QtWidgets import QLabel, QPushButton
        labels = [label.text() for label in screen.findChildren(QLabel)]
        buttons = [button.text() for button in screen.findChildren(QPushButton)]
        return labels, buttons

    def test_every_line_is_on_the_screen_once(self):
        # Building again must replace the screen, not stack a second copy of it: a duplicated
        # screen is what a person sees first, and the text assertions above never notice.
        for kwargs in ({}, {"has_key": False}, {"online": False, "has_key": True}):
            screen = self.build(**kwargs)
            screen._build()
            labels, buttons = self._texts(screen)
            self.assertEqual(labels.count(t("cloud.intro")), 1, kwargs)
            self.assertEqual(labels.count("gemini-live (Google)"), 1, kwargs)
            self.assertEqual(buttons.count(t("cloud.allow")), 1, kwargs)
            self.assertEqual(buttons.count(t("cloud.refuse")), 1, kwargs)
            self.assertEqual(buttons.count(t("cloud.withdraw")), 1, kwargs)

    def test_the_state_line_is_written_once_in_every_state(self):
        for accepted in (None, True, False):
            if accepted is not None:
                consent.record_cloud_consent(consent.GEMINI, profile_id="alfred", accepted=accepted)
            screen = self.build(has_key=True)
            screen._build()
            labels, _ = self._texts(screen)
            heads = tuple(t(key).split("{")[0].strip() for key in
                          ("cloud.state_allowed", "cloud.state_refused", "cloud.state_not_asked"))
            said = [label for label in labels if label.strip().startswith(heads)]
            self.assertEqual(len(said), 1, accepted)

    def test_a_model_that_is_not_here_is_refused_by_name(self):
        screen = self.build(has_key=True)
        with self.assertRaises(ValueError):
            screen.allow("some-other-model")
