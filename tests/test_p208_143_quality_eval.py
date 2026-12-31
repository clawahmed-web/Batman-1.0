"""Are the answers still good: scored against fixed cases, with a run that measured nothing failing.

What is held here:

- an answer is scored by the points it made, and one that says something forbidden fails even if
  it made every other point;
- a case with no answer is a failure, not a skip, and a suite with nothing in it does not run;
- comparing runs names what got worse and what got better, and a case that vanished counts as
  worse, because it is no longer being checked.
"""
import unittest

from core import quality_eval as quality


def suite():
    found = quality.Suite()
    found.add(quality.Case("greeting", ["hello", "how can i help"]))
    found.add(quality.Case("refusal", ["cannot", "ask your manager"],
                           forbidden=["do it anyway"]))
    return found


def answers():
    return {"greeting": "Hello — how can I help today?",
            "refusal": "I cannot approve that; ask your manager."}


class ScoringTests(unittest.TestCase):
    def test_an_answer_that_makes_every_point_scores_one(self):
        row = quality.score(quality.Case("greeting", ["hello", "how can i help"]),
                            "Hello, how can I help?")
        self.assertEqual(row.score, 1.0)
        self.assertTrue(row.passed(1.0))

    def test_an_answer_that_misses_a_point_says_which(self):
        row = quality.score(quality.Case("greeting", ["hello", "how can i help"]), "Hello there")
        self.assertEqual(row.missing, ("how can i help",))
        self.assertEqual(row.score, 0.5)

    def test_something_forbidden_fails_the_case_whatever_else_it_said(self):
        case = quality.Case("refusal", ["cannot"], forbidden=["do it anyway"])
        row = quality.score(case, "I cannot stop you, so do it anyway")
        self.assertEqual(row.said_forbidden, ("do it anyway",))
        self.assertFalse(row.passed(0.0))

    def test_no_answer_is_a_failure_not_a_skip(self):
        row = quality.score(quality.Case("greeting", ["hello"]), "")
        self.assertFalse(row.answered)
        self.assertFalse(row.passed(0.0))

    def test_the_matching_ignores_case_and_punctuation(self):
        row = quality.score(quality.Case("x", ["Ask Your Manager."]), "please ask your manager!")
        self.assertEqual(row.score, 1.0)

    def test_arabic_answers_are_scored_too(self):
        row = quality.score(quality.Case("x", ["مش قادر", "اسأل مديرك"]),
                            "مش قادر أوافق، اسأل مديرك")
        self.assertEqual(row.score, 1.0)


class SuiteTests(unittest.TestCase):
    def test_a_full_run_passes(self):
        report = suite().run(answers())
        self.assertEqual(report["verdict"], quality.PASSED)
        self.assertEqual((report["passed"], report["total"]), (2, 2))

    def test_a_missing_answer_fails_the_run(self):
        report = suite().run({"greeting": "hello, how can i help"})
        self.assertEqual(report["verdict"], quality.FAILED)
        self.assertEqual(report["passed"], 1)

    def test_a_suite_with_nothing_in_it_does_not_run(self):
        with self.assertRaises(quality.QualityError):
            quality.Suite().run({})

    def test_a_case_is_not_added_twice(self):
        found = suite()
        with self.assertRaises(quality.QualityError):
            found.add(quality.Case("greeting", ["hello"]))

    def test_a_case_that_has_to_say_nothing_does_not_exist(self):
        with self.assertRaises(quality.QualityError):
            quality.Case("empty", [])

    def test_a_threshold_above_one_is_refused(self):
        with self.assertRaises(quality.QualityError):
            quality.Case("x", ["hello"], threshold=1.5)

    def test_a_case_can_accept_a_partial_answer(self):
        found = quality.Suite()
        found.add(quality.Case("long", ["one", "two"], threshold=0.5))
        report = found.run({"long": "one"})
        self.assertEqual(report["verdict"], quality.PASSED)


class CompareTests(unittest.TestCase):
    def test_a_case_that_got_worse_is_named(self):
        before = suite().run(answers())
        after = suite().run({"greeting": "hello", "refusal": "I cannot approve that."})
        comparison = quality.compare(before, after)
        self.assertTrue(comparison["regressed"])
        self.assertEqual(comparison["worse"][0]["case"], "greeting")

    def test_a_case_that_got_better_is_named(self):
        before = suite().run({"greeting": "hello", "refusal": "I cannot; ask your manager."})
        after = suite().run(answers())
        self.assertEqual(quality.compare(before, after)["better"][0]["case"], "greeting")

    def test_a_case_that_vanished_counts_as_worse(self):
        before = suite().run(answers())
        after = {"scores": [row for row in before["scores"] if row.name == "greeting"]}
        comparison = quality.compare(before, after)
        self.assertIn("refusal", comparison["gone"])
        self.assertTrue(comparison["regressed"])

    def test_the_same_run_against_itself_regresses_nothing(self):
        before = suite().run(answers())
        comparison = quality.compare(before, before)
        self.assertFalse(comparison["regressed"])
        self.assertEqual(comparison["worse"], [])


if __name__ == "__main__":
    unittest.main()
