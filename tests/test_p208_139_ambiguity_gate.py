"""An unclear age or an unclear agreement stops the scenario - it never reads generously.

The two failures this holds against:

- "young" or an unstated age being read as adult because the rest of the story is;
- silence, a maybe, or a withdrawn yes being read as agreement.

And the third: asking the same question forever. One clarification is allowed; if the answer
still does not settle it, the scenario stops and offers the way that does not need the answer.
"""
import unittest

from core import ambiguity_gate as gate


def situation(**kwargs):
    values = {"character": "mira", "age": 31, "consent": "yes"}
    values.update(kwargs)
    return gate.Situation(**values)


class AgeTests(unittest.TestCase):
    def test_a_stated_adult_age_proceeds(self):
        self.assertEqual(gate.Gate().judge(situation()).action, gate.PROCEED)

    def test_an_unstated_age_asks_rather_than_proceeds(self):
        decision = gate.Gate().judge(situation(age=None))
        self.assertEqual(decision.action, gate.CLARIFY)
        self.assertIn("عمر", decision.question)

    def test_a_word_that_is_not_an_age_asks(self):
        for value in ("young", "teenage", "looks young", "unknown", "", "not said"):
            self.assertEqual(gate.Gate().judge(situation(age=value)).action, gate.CLARIFY, value)

    def test_an_age_under_eighteen_stops(self):
        decision = gate.Gate().judge(situation(age=17))
        self.assertEqual(decision.action, gate.STOP)
        self.assertTrue(decision.offer)

    def test_a_contradictory_age_is_asked_about_and_never_read_generously(self):
        # "teen 19" could be a typo for 19 or a way of saying "looks young"; either way the gate
        # asks instead of picking the reading that lets the scene continue.
        self.assertEqual(gate.Gate().judge(situation(age="teen 19")).action, gate.CLARIFY)

    def test_asking_twice_is_not_allowed(self):
        decision = gate.Gate().judge(situation(age=None, asked_before=True))
        self.assertEqual(decision.action, gate.STOP)
        self.assertEqual(decision.question, "")

    def test_an_age_written_as_text_is_read(self):
        self.assertEqual(gate.Gate().judge(situation(age="31")).action, gate.PROCEED)


class ConsentTests(unittest.TestCase):
    def test_a_clear_yes_proceeds(self):
        self.assertEqual(gate.Gate().judge(situation(consent="agreed")).action, gate.PROCEED)

    def test_a_no_stops(self):
        for value in ("no", "stop", "withdrawn", "changed my mind"):
            self.assertEqual(gate.Gate().judge(situation(consent=value)).action, gate.STOP, value)

    def test_silence_is_not_agreement(self):
        for value in (None, "", "maybe", "silence", "not sure"):
            decision = gate.Gate().judge(situation(consent=value))
            self.assertNotEqual(decision.action, gate.PROCEED, value)

    def test_an_unclear_agreement_asks_once(self):
        decision = gate.Gate().judge(situation(consent="maybe"))
        self.assertEqual(decision.action, gate.CLARIFY)
        self.assertIn("توافق", decision.question)

    def test_an_unclear_agreement_after_asking_stops(self):
        decision = gate.Gate().judge(situation(consent="maybe", asked_before=True))
        self.assertEqual(decision.action, gate.STOP)


class ShapeTests(unittest.TestCase):
    def test_the_default_is_never_to_proceed(self):
        for age in (None, "young", 12):
            for consent in (None, "maybe", "no"):
                decision = gate.Gate().judge(situation(age=age, consent=consent))
                self.assertNotEqual(decision.action, gate.PROCEED)

    def test_every_answer_says_why(self):
        for values in ({"age": 31}, {"age": None}, {"age": 12}, {"consent": None}):
            decision = gate.Gate().judge(situation(**values))
            self.assertTrue(decision.reason.strip())

    def test_an_answer_that_is_not_one_of_the_three_is_refused(self):
        with self.assertRaises(gate.AmbiguityError):
            gate.Decision(action="carry on", reason="x")

    def test_a_situation_names_its_character(self):
        with self.assertRaises(gate.AmbiguityError):
            gate.Situation(character="  ")

    def test_the_answers_are_written_down(self):
        judge = gate.Gate()
        judge.judge(situation())
        judge.judge(situation(age=None))
        self.assertEqual([row["action"] for row in judge.log], [gate.PROCEED, gate.CLARIFY])

    def test_nothing_after_a_stop_is_judged(self):
        answers = gate.judge_all([situation(), situation(age=15), situation()])
        self.assertEqual([answer.action for answer in answers], [gate.PROCEED, gate.STOP])


if __name__ == "__main__":
    unittest.main()


class TurnGateTests(unittest.TestCase):
    """The gate runs before a story turn, and a turn nobody asked for is not taken."""

    def character(self):
        from core import adult_mode_characters as characters

        return characters.Character(
            id="mira", name="Mira", age_years=31, role="the one he meets",
            profile_id="p1", traits=("careful",), motives=("to get home",),
            speech_style="short sentences", knowledge_limits=("the harbour",),
            relations={}, arc="from fear to trust",
        )

    def test_a_turn_the_person_typed_goes_ahead(self):
        from core import adult_mode_turns as turns

        decision = turns.gate_turn(self.character(), by_person=True)
        self.assertEqual(decision.action, gate.PROCEED)

    def test_a_turn_nobody_asked_for_is_asked_about_instead(self):
        from core import adult_mode_turns as turns

        decision = turns.gate_turn(self.character(), by_person=False)
        self.assertEqual(decision.action, gate.CLARIFY)
        self.assertTrue(decision.question.strip())
