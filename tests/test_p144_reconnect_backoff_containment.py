"""Regression tests for reconnect retry backoff and failure containment."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.reconnect_backoff import ReconnectBackoff


class ReconnectBackoffTests(unittest.TestCase):
    def test_exponential_sequence_is_bounded(self):
        policy = ReconnectBackoff()
        self.assertEqual([policy.failure() for _ in range(8)],
                         [6, 12, 24, 48, 60, 60, 60, 60])

    def test_short_connection_flap_does_not_reset_failure_streak(self):
        policy = ReconnectBackoff()
        for _ in range(6):
            policy.failure()
        self.assertFalse(policy.reset_if_stable(2.5, stable_after=30))
        self.assertEqual(policy.current, 60)

    def test_stable_session_resets_consecutive_failure_streak(self):
        policy = ReconnectBackoff()
        for _ in range(6):
            policy.failure()
        self.assertTrue(policy.reset_if_stable(30, stable_after=30))
        self.assertEqual(policy.current, 3)
        self.assertEqual(policy.failure(), 6)

    def test_stability_duration_must_be_non_negative(self):
        with self.assertRaises(ValueError):
            ReconnectBackoff().reset_if_stable(-1)

    def test_explicit_model_transition_can_retry_immediately(self):
        policy = ReconnectBackoff()
        policy.failure()
        self.assertEqual(policy.set_delay(0), 0)
        self.assertEqual(policy.current, 0)

    def test_same_model_quota_wait_remains_fifteen_seconds(self):
        self.assertEqual(ReconnectBackoff().set_delay(15), 15)

    def test_recovery_path_resets_to_base_delay(self):
        policy = ReconnectBackoff()
        policy.failure()
        policy.failure()
        self.assertEqual(policy.reset(), 3)

    def test_explicit_delay_is_capped(self):
        self.assertEqual(ReconnectBackoff().set_delay(120), 60)

    def test_invalid_policy_configuration_is_rejected(self):
        for kwargs in ({"base_delay": -1}, {"base_delay": 10, "max_delay": 5},
                       {"multiplier": 1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ReconnectBackoff(**kwargs)

    def test_negative_explicit_delay_is_rejected(self):
        with self.assertRaises(ValueError):
            ReconnectBackoff().set_delay(-0.1)


class ReconnectBackoffIntegrationTests(unittest.TestCase):
    def test_live_supervisor_uses_policy_and_resets_on_connection(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("from core.reconnect_backoff import ReconnectBackoff", source)
        self.assertIn("self._reconnect_backoff = ReconnectBackoff(", source)
        self.assertIn("self._session_connected_at = time.monotonic()", source)
        self.assertIn("self._reconnect_backoff.reset_if_stable(", source)
        self.assertIn("self._session_connected_at = None", source)
        self.assertIn("retry_delay = self._reconnect_backoff.failure()", source)
        self.assertIn("delay = self._reconnect_backoff.current", source)
        self.assertNotIn("_conn_backoff", source)

    def test_network_failure_uses_reported_backoff_delay(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('f"NET: Temporary provider/network failure — retrying in {retry_delay}s."', source)
        self.assertIn('if classify_failure(e) == "transient":', source)
        self.assertIn("delay = self._reconnect_backoff.current", source)
        self.assertIn("await wait_or_shutdown(self._shutdown_coordinator, delay)", source)
        self.assertIn("async def wait_or_shutdown(", (ROOT / "app" / "core" / "runtime_shutdown.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
