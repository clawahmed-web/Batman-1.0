"""What a task costs and where its data goes - and no invented numbers.

The two things worth holding it to:

- a cost exists only when there is a price for that exact model; an unknown model gets words, not
  a guess and not a zero;
- where the data goes and how long it is kept are stated, not estimated, and a local model is
  called local.
"""
import unittest

from core import cost_privacy as advisor


def catalog():
    shelf = advisor.Catalog()
    shelf.add(advisor.Price("openai", "gpt-x", per_million_input=3.0, per_million_output=12.0))
    shelf.add(advisor.Price("local", "mira-7b", per_million_input=0.0, per_million_output=0.0,
                            local=True))
    return shelf


def task(**kwargs):
    values = {"provider": "openai", "model": "gpt-x", "input_tokens": 1_000_000,
              "output_tokens": 500_000, "retention": advisor.SESSION}
    values.update(kwargs)
    return advisor.Task(**values)


class CostTests(unittest.TestCase):
    def test_a_known_model_costs_what_it_costs(self):
        advice = advisor.advise(task(), catalog())
        self.assertAlmostEqual(advice.cost, 3.0 + 6.0)

    def test_an_unknown_model_gets_no_number(self):
        advice = advisor.advise(task(model="something-new"), catalog())
        self.assertIsNone(advice.cost)
        self.assertFalse(advice.known())
        self.assertIn("مش معروفة", advice.text())

    def test_an_unknown_model_is_not_priced_at_zero(self):
        advice = advisor.advise(task(model="something-new"), catalog())
        self.assertNotEqual(advice.cost, 0.0)

    def test_a_local_model_costs_nothing_and_says_why(self):
        advice = advisor.advise(task(provider="local", model="mira-7b", local=True), catalog())
        self.assertEqual(advice.cost, 0.0)
        self.assertFalse(advice.leaves_device)

    def test_the_currency_comes_from_the_price(self):
        shelf = advisor.Catalog()
        shelf.add(advisor.Price("x", "y", 1.0, 2.0, currency="EUR"))
        advice = advisor.advise(task(provider="x", model="y"), shelf)
        self.assertEqual(advice.currency, "EUR")


class PrivacyTests(unittest.TestCase):
    def test_a_cloud_task_says_it_leaves_the_machine(self):
        advice = advisor.advise(task(), catalog())
        self.assertTrue(advice.leaves_device)
        self.assertEqual(advice.where, "openai")
        self.assertIn("openai", " ".join(advice.notes))

    def test_the_retention_is_stated_not_guessed(self):
        advice = advisor.advise(task(retention=advisor.DAYS_30), catalog())
        self.assertIn("٣٠ يوم", " ".join(advice.notes))

    def test_no_retention_means_no_sentence_about_keeping_it(self):
        advice = advisor.advise(task(retention=advisor.NONE), catalog())
        self.assertFalse(any("محتفظ" in note for note in advice.notes))

    def test_a_local_alternative_is_pointed_at(self):
        advice = advisor.advise(task(), catalog())
        self.assertTrue(any("محلي" in note for note in advice.notes))

    def test_no_alternative_is_mentioned_when_there_is_none(self):
        shelf = advisor.Catalog()
        shelf.add(advisor.Price("openai", "gpt-x", 3.0, 12.0))
        advice = advisor.advise(task(), shelf)
        self.assertFalse(any("محلي" in note for note in advice.notes))


class ShapeTests(unittest.TestCase):
    def test_negative_tokens_are_refused(self):
        with self.assertRaises(advisor.AdvisorError):
            task(input_tokens=-1)

    def test_a_retention_that_does_not_exist_is_refused(self):
        with self.assertRaises(advisor.AdvisorError):
            task(retention="forever")

    def test_a_price_with_a_missing_field_is_refused(self):
        with self.assertRaises(advisor.AdvisorError):
            advisor.Price("openai", "  ", 1.0, 2.0)

    def test_a_negative_price_is_refused(self):
        with self.assertRaises(advisor.AdvisorError):
            advisor.Price("openai", "x", -1.0, 2.0)

    def test_the_same_price_is_not_added_twice(self):
        shelf = catalog()
        with self.assertRaises(advisor.AdvisorError):
            shelf.add(advisor.Price("openai", "gpt-x", 1.0, 1.0))

    def test_a_comparison_puts_the_known_prices_first_and_cheapest_first(self):
        shelf = catalog()
        rows = advisor.compare([task(model="something-new"), task(), task(provider="local",
                                                                          model="mira-7b")], shelf)
        self.assertEqual([row["model"] for row in rows], ["mira-7b", "gpt-x", "something-new"])

    def test_the_advice_reads_as_a_sentence_a_person_can_use(self):
        advice = advisor.advise(task(), catalog())
        self.assertIn("USD", advice.text())
        self.assertIn("البيانات", advice.text())


if __name__ == "__main__":
    unittest.main()
