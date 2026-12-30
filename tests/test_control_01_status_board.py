"""Control Center: one board, and a broken section says so instead of looking healthy.

The matrix asks for a single Control Center and the app shows assistants only. An
aggregator's own failure mode is the one that matters here: a section that breaks must
not make the whole board look fine.

- every section that has a working source reports its data unchanged;
- a section with no source is unknown, with the reason;
- a section whose source raises is unknown, with the exception, and the rest still
  report;
- a source that returns something that is not a mapping is unknown too;
- the summary counts what reported, and get() returns a default instead of raising.
"""
import unittest

from core import status_board


def sources(**overrides):
    base = {
        "assistants": lambda: {"count": 3, "active": "alfred"},
        "devices": lambda: {"paired": 1},
        "models": lambda: {"local": "level-a", "cloud": True},
        "resources": lambda: {"memory_mb": 512.0, "cpu": 12.5},
        "offline": lambda: {"online": True},
        "queue": lambda: {"waiting": 2},
    }
    base.update(overrides)
    return base


class BoardTests(unittest.TestCase):
    def test_every_section_reports_its_data_unchanged(self):
        body = status_board.board(sources())
        self.assertEqual(body["unknown"], [])
        self.assertEqual(body["sections"]["assistants"]["data"], {"count": 3, "active": "alfred"})
        self.assertIn("All 6 sections reported", status_board.summary(body))

    def test_a_missing_source_is_unknown_with_a_reason(self):
        all_sources = sources()
        all_sources.pop("models")
        body = status_board.board(all_sources)
        self.assertEqual(body["sections"]["models"]["status"], status_board.UNKNOWN)
        self.assertIn("no source", body["sections"]["models"]["reason"])
        self.assertIn("models", body["unknown"])

    def test_a_broken_section_does_not_blank_the_board(self):
        def broken():
            raise RuntimeError("the phone bridge is not running")
        body = status_board.board(sources(devices=broken))
        self.assertEqual(body["sections"]["devices"]["status"], status_board.UNKNOWN)
        self.assertIn("phone bridge is not running", body["sections"]["devices"]["reason"])
        self.assertEqual(body["sections"]["assistants"]["status"], status_board.OK)
        self.assertEqual(len(body["reported"]), 5)
        self.assertIn("5 of 6", status_board.summary(body))

    def test_a_source_that_returns_the_wrong_shape_is_unknown(self):
        body = status_board.board(sources(queue=lambda: [1, 2, 3]))
        self.assertEqual(body["sections"]["queue"]["status"], status_board.UNKNOWN)
        self.assertIn("list", body["sections"]["queue"]["reason"])

    def test_get_returns_a_default_instead_of_raising(self):
        body = status_board.board(sources(models=lambda: {}))
        self.assertEqual(status_board.get(body, "models", "local", "none"), "none")
        self.assertEqual(status_board.get(body, "assistants", "count", 0), 3)
        self.assertIsNone(status_board.get(body, "nope", "count"))

    def test_a_zero_from_a_section_is_a_real_value_not_an_absence(self):
        body = status_board.board(sources(queue=lambda: {"waiting": 0}))
        self.assertEqual(status_board.get(body, "queue", "waiting", "missing"), 0)


if __name__ == "__main__":
    unittest.main()
