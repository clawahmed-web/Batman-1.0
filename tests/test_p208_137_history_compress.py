"""Folding a long history without losing canon, and without losing where it came from.

The tests are about the two ways a fold goes wrong:

- it drops a canon fact, so the story forgets something it had established;
- it keeps the fact but not the turn that established it, so nobody can check it later.

And the way it must not go wrong at all: the turns that were folded are written out first, so a
fold can be undone.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import history_compress as fold

CANON = {"harbour-closed": "the harbour closed at midnight",
         "mira-wounded": "Mira was wounded in the left arm"}


def turn(identifier, speaker="mira", text="something said", facts=(), at=1.0):
    return fold.Turn(id=identifier, speaker=speaker, text=text, facts=facts, at=at)


def history(count=14):
    turns = [turn(f"t{number:02d}", text=f"line {number}") for number in range(count)]
    turns[1] = turn("t01", facts=("harbour-closed",), text="the harbour is shut")
    turns[2] = turn("t02", facts=("mira-wounded",), text="she took a blade to the arm")
    return turns


class FoldTests(unittest.TestCase):
    def test_the_recent_turns_are_kept_whole(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        self.assertEqual(summary.kept, ["t10", "t11", "t12", "t13"])

    def test_the_older_turns_are_folded_into_one_passage(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        self.assertEqual(len(summary.folded), 1)
        self.assertEqual(len(summary.folded[0]["sources"]), 10)

    def test_the_fold_says_nothing_it_was_not_told(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        self.assertIn("10 earlier turns", summary.folded[0]["text"])

    def test_a_caller_can_supply_the_wording(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4,
                                fold=lambda turns: "they argued about the boat")
        self.assertEqual(summary.folded[0]["text"], "they argued about the boat")

    def test_a_fold_that_says_nothing_is_refused(self):
        with self.assertRaises(fold.CompressionError):
            fold.compress(history(), canon=CANON, keep_recent=4, fold=lambda turns: "  ")


class CanonTests(unittest.TestCase):
    def test_every_canon_fact_is_carried_over(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        self.assertTrue(summary.mentions("harbour-closed"))
        self.assertTrue(summary.mentions("mira-wounded"))

    def test_each_canon_fact_keeps_the_turn_that_established_it(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        entry = {row["fact"]: row for row in summary.canon}["mira-wounded"]
        self.assertEqual(entry["sources"], ["t02"])

    def test_a_canon_fact_nobody_established_is_refused(self):
        canon = dict(CANON)
        canon["a-fact-with-no-turn"] = "something that never happened"
        with self.assertRaises(fold.CompressionError):
            fold.compress(history(), canon=canon, keep_recent=4)

    def test_canon_survives_even_when_its_turn_is_in_the_folded_part(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=2)
        self.assertTrue(summary.mentions("harbour-closed"))
        self.assertNotIn("t01", summary.kept)

    def test_a_dropped_canon_fact_is_caught_by_verify(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        broken = fold.Summary(kept=summary.kept, folded=summary.folded, canon=[],
                              original_count=summary.original_count)
        problems = fold.verify(broken, history(), canon=CANON)
        self.assertTrue(any("dropped" in problem["why"] for problem in problems))

    def test_a_canon_fact_pointing_at_a_missing_turn_is_caught(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        broken = fold.Summary(kept=summary.kept, folded=summary.folded,
                              canon=[{"fact": "harbour-closed", "text": "x",
                                      "sources": ["t99"]}],
                              original_count=summary.original_count)
        problems = fold.verify(broken, history(), canon=CANON)
        self.assertTrue(any("not there" in problem["why"] for problem in problems))


class ArchiveTests(unittest.TestCase):
    def test_the_folded_turns_are_written_out_before_they_leave(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "archive" / "session.jsonl"
            summary = fold.compress(history(), canon=CANON, keep_recent=4, archive_path=path)
            self.assertTrue(Path(summary.archive).is_file())
            rows = [json.loads(line) for line in
                    Path(summary.archive).read_text(encoding="utf-8").splitlines() if line.strip()]
            self.assertEqual(len(rows), 10)
            self.assertEqual(rows[1]["facts"], ["harbour-closed"])

    def test_a_second_fold_does_not_overwrite_the_first_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "archive" / "session.jsonl"
            first = fold.compress(history(), canon=CANON, keep_recent=4, archive_path=path)
            second = fold.compress(history(), canon=CANON, keep_recent=4, archive_path=path)
            self.assertNotEqual(first.archive, second.archive)
            self.assertTrue(Path(first.archive).is_file())
            self.assertTrue(Path(second.archive).is_file())

    def test_nothing_to_fold_writes_no_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "archive" / "session.jsonl"
            summary = fold.compress(history(3), canon=CANON, keep_recent=5, archive_path=path)
            self.assertEqual(summary.archive, "")
            self.assertFalse(path.exists())


class VerifyTests(unittest.TestCase):
    def test_a_sound_fold_verifies(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        self.assertEqual(fold.verify(summary, history(), canon=CANON), [])

    def test_a_turn_dropped_without_being_folded_is_named(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        broken = fold.Summary(kept=summary.kept, folded=summary.folded, canon=summary.canon,
                              original_count=summary.original_count)
        problems = fold.verify(broken, history() + [turn("t99")], canon=CANON)
        self.assertTrue(any("t99" in problem["why"] for problem in problems))

    def test_a_summary_that_does_not_account_for_every_turn_is_named(self):
        summary = fold.compress(history(), canon=CANON, keep_recent=4)
        broken = fold.Summary(kept=summary.kept, folded=summary.folded, canon=summary.canon,
                              original_count=3)
        problems = fold.verify(broken, history(), canon=CANON)
        self.assertTrue(any("account" in problem["why"] for problem in problems))

    def test_an_empty_history_is_refused(self):
        with self.assertRaises(fold.CompressionError):
            fold.compress([], canon=CANON)

    def test_two_turns_with_the_same_id_are_refused(self):
        turns = history() + [turn("t01")]
        with self.assertRaises(fold.CompressionError):
            fold.compress(turns, canon=CANON)


if __name__ == "__main__":
    unittest.main()
