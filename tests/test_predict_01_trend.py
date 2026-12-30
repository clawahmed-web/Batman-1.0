"""Predictive Monitoring: a forecast that says when it should not be trusted.

The matrix lists it as not started. The failure worth designing against is a confident
prediction from three noisy points, so this holds the honesty as tightly as the maths.

- too few samples is "not enough data", not a guess;
- a rising line that will cross inside the horizon gives a time and a confidence that
  matches how well the points fit a line;
- a noisy scatter still crosses but comes back low confidence;
- a flat or falling series never crosses;
- a crossing beyond the horizon is reported as beyond it, with no time to act on;
- a series with no time span, a bad timestamp or a non-numeric value is refused.
"""
import unittest
from datetime import datetime, timedelta, timezone

from core import trend_forecast as trend

START = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)


def series(values, *, step_minutes=1):
    return [(START + timedelta(minutes=index * step_minutes), value)
            for index, value in enumerate(values)]


class ForecastTests(unittest.TestCase):
    def test_too_few_samples_is_not_a_prediction(self):
        body = trend.forecast(series([10, 20]), threshold=90)
        self.assertIsNone(body["will_cross"])
        self.assertEqual(body["reason"], "not enough data")
        self.assertEqual(body["needed"], 5)

    def test_a_clean_rise_gives_a_time_and_high_confidence(self):
        body = trend.forecast(series([10, 20, 30, 40, 50]), threshold=70)
        self.assertTrue(body["will_cross"])
        self.assertEqual(body["confidence"], trend.HIGH)
        self.assertEqual(body["at"], START + timedelta(minutes=6))
        self.assertIn("rising", body["reason"])

    def test_a_noisy_rise_still_crosses_but_says_the_fit_is_poor(self):
        # A rising mean with a scatter around it: the line goes up, the points do not
        # look like a line, and the answer has to say so.
        body = trend.forecast(series([10, 90, 20, 80, 30, 85]), threshold=200)
        self.assertTrue(body["will_cross"])
        self.assertEqual(body["confidence"], trend.LOW)

    def test_a_gentle_rise_through_noise_is_reported_as_ok_not_high(self):
        body = trend.forecast(series([10, 35, 20, 45, 30, 60]), threshold=200)
        self.assertEqual(body["confidence"], trend.OK)

    def test_a_flat_series_never_crosses(self):
        body = trend.forecast(series([50, 50, 50, 50, 50]), threshold=90)
        self.assertFalse(body["will_cross"])
        self.assertIn("flat or falling", body["reason"])

    def test_a_falling_series_never_crosses(self):
        body = trend.forecast(series([90, 80, 70, 60, 50]), threshold=95)
        self.assertFalse(body["will_cross"])

    def test_a_crossing_beyond_the_horizon_has_no_time(self):
        body = trend.forecast(series([10, 11, 12, 13, 14]), threshold=1000, horizon_minutes=60)
        self.assertTrue(body["will_cross"])
        self.assertIsNone(body["at"])
        self.assertEqual(body["confidence"], trend.LOW)
        self.assertIn("horizon", body["reason"])

    def test_unsorted_samples_are_sorted_first(self):
        points = series([10, 20, 30, 40, 50])
        body = trend.forecast(list(reversed(points)), threshold=70)
        self.assertEqual(body["at"], START + timedelta(minutes=6))

    def test_a_series_with_no_time_span_is_refused(self):
        points = [(START, 1), (START, 2), (START, 3), (START, 4), (START, 5)]
        with self.assertRaises(trend.ForecastError):
            trend.forecast(points, threshold=10)

    def test_a_bad_sample_is_refused_with_what_it_was(self):
        with self.assertRaises(trend.ForecastError):
            trend.forecast([(START, 1), ("yesterday", 2)], threshold=10)
        with self.assertRaises(trend.ForecastError):
            trend.forecast([(START, 1), (START + timedelta(minutes=1), "high")], threshold=10)


if __name__ == "__main__":
    unittest.main()
