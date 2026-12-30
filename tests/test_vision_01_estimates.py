"""Vision: showing the confidence, and never turning a guess into a fact.

The matrix asks for the confidence level and the estimates to be shown. The dangerous
mistake is a weak guess worded as a fact, so that is what most of these hold:

- a score outside 0..1 is refused, not clamped;
- an estimate without a label, or with a score that is not a number, is refused;
- a weak guess is still reported, but as a guess;
- nothing found says "no estimate", never "nothing there";
- the whole answer is only as sure as its weakest claim;
- the same label seen twice is one item, and the merge is counted.
"""
import unittest

from core import vision_estimates as ve


def det(label, score):
    return {"label": label, "score": score}


class BandTests(unittest.TestCase):
    def test_the_bands_are_in_order(self):
        self.assertEqual(ve.band(0.99), ve.HIGH)
        self.assertEqual(ve.band(0.85), ve.HIGH)
        self.assertEqual(ve.band(0.70), ve.MEDIUM)
        self.assertEqual(ve.band(0.60), ve.LOW)
        self.assertEqual(ve.band(0.10), ve.UNSURE)


class RefusalTests(unittest.TestCase):
    def test_a_score_above_one_is_refused(self):
        with self.assertRaises(ve.EstimateError) as caught:
            ve.describe([det("chair", 7)])
        self.assertIn("not a probability", str(caught.exception))

    def test_a_negative_score_is_refused(self):
        with self.assertRaises(ve.EstimateError):
            ve.describe([det("chair", -0.2)])

    def test_a_score_that_is_not_a_number_is_refused(self):
        with self.assertRaises(ve.EstimateError):
            ve.describe([det("chair", "very likely")])

    def test_a_true_or_false_score_is_refused_rather_than_read_as_one_or_zero(self):
        with self.assertRaises(ve.EstimateError):
            ve.describe([det("chair", True)])

    def test_an_estimate_without_a_label_says_nothing(self):
        with self.assertRaises(ve.EstimateError) as caught:
            ve.describe([det("  ", 0.9)])
        self.assertIn("without a label", str(caught.exception))


class HonestyTests(unittest.TestCase):
    def test_nothing_found_is_not_nothing_there(self):
        result = ve.describe([])
        self.assertEqual(result["says"], "no estimate")
        self.assertIn("does not mean nothing is there", result["note"])
        self.assertIsNone(result["overall"])

    def test_a_weak_guess_is_shown_as_a_guess_not_as_a_fact(self):
        result = ve.describe([det("car", 0.42)])
        item = result["items"][0]
        self.assertEqual(item["band"], ve.UNSURE)
        self.assertFalse(item["certain"])
        self.assertIn("a guess", item["says"])
        self.assertFalse(ve.may_state_as_fact(result))

    def test_a_strong_estimate_can_be_stated_plainly(self):
        result = ve.describe([det("car", 0.93)])
        self.assertTrue(ve.may_state_as_fact(result))
        self.assertIsNone(result["note"])
        self.assertIn("sure", result["items"][0]["says"])

    def test_the_answer_is_only_as_sure_as_its_weakest_claim(self):
        result = ve.describe([det("car", 0.95), det("child", 0.40)])
        self.assertEqual(result["overall"], ve.UNSURE)
        self.assertFalse(ve.may_state_as_fact(result))

    def test_the_percentage_is_shown_so_a_person_can_judge(self):
        item = ve.describe([det("door", 0.72)])["items"][0]
        self.assertEqual(item["score"], 0.72)
        self.assertIn("72%", item["says"])

    def test_the_strongest_estimate_is_listed_first(self):
        result = ve.describe([det("floor", 0.60), det("person", 0.91)])
        self.assertEqual([item["label"] for item in result["items"]], ["person", "floor"])

    def test_the_same_label_twice_is_one_item_and_the_merge_is_counted(self):
        result = ve.describe([det("car", 0.61), det("car", 0.88)])
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["score"], 0.88)
        self.assertEqual(result["merged"], 1)

    def test_many_labels_are_summarised_without_listing_every_one(self):
        result = ve.describe([det(f"thing{i}", 0.9) for i in range(6)])
        self.assertIn("and 3 more", result["says"])

    def test_a_single_estimate_is_said_as_itself(self):
        result = ve.describe([det("stop sign", 0.88)])
        self.assertEqual(result["says"], result["items"][0]["says"])


if __name__ == "__main__":
    unittest.main()
