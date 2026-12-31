"""Mixed control: the person keeps their character and the big calls, the assistant keeps the rest.

Three things are checked here, and each one is worth having on its own:

- the person runs their own character and every decision that matters; the assistant runs the
  other characters, the world and the pace, and neither side can take the other's;
- a turn that puts an action, a thought, a decision or a line of the person's character on the
  record is refused unless the person chose it - while colour does not need choosing;
- a character only knows what the world showed it, and knowledge cannot arrive because the
  model knows it.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import adult_mode_control as control


def turn(**kwargs):
    values = {"speaker": "mira", "subject": "mira", "kind": control.SPEECH, "text": "hello"}
    values.update(kwargs)
    return control.Turn(**values)


class OwnershipTests(unittest.TestCase):
    def test_the_person_owns_their_character_and_the_big_calls(self):
        session = control.Control("ahmed")
        self.assertEqual(session.owner(control.OWN_CHARACTER), control.USER)
        self.assertEqual(session.owner(control.MAJOR_DECISIONS), control.USER)

    def test_the_assistant_runs_the_other_characters_the_world_and_the_pace(self):
        session = control.Control("ahmed")
        for domain in (control.NPCS, control.WORLD, control.PACING):
            self.assertEqual(session.owner(domain), control.ASSISTANT)

    def test_the_assistant_cannot_take_the_persons_character(self):
        session = control.Control("ahmed")
        with self.assertRaises(control.ControlError):
            session.check(control.OWN_CHARACTER, by=control.ASSISTANT)

    def test_the_assistant_cannot_make_a_major_decision(self):
        session = control.Control("ahmed")
        with self.assertRaises(control.ControlError):
            session.check(control.MAJOR_DECISIONS, by=control.ASSISTANT)

    def test_the_line_holds_the_other_way_too(self):
        session = control.Control("ahmed")
        with self.assertRaises(control.ControlError):
            session.check(control.NPCS, by=control.USER)

    def test_a_domain_that_does_not_exist_is_refused(self):
        session = control.Control("ahmed")
        with self.assertRaises(control.ControlError):
            session.owner("the weather")

    def test_a_session_needs_to_know_which_character_is_the_persons(self):
        with self.assertRaises(control.ControlError):
            control.Control("  ")


class NarrationTests(unittest.TestCase):
    def setUp(self):
        self.session = control.Control("ahmed")

    def test_an_action_for_the_persons_character_is_refused(self):
        review = self.session.review(turn(speaker="ahmed", subject="ahmed", kind=control.ACTION,
                                          text="he signs the letter"))
        self.assertFalse(review)
        self.assertEqual(review.code, control.NARRATION)
        self.assertIn("did not choose", review.why)

    def test_the_same_action_passes_when_the_person_chose_it(self):
        self.assertTrue(self.session.review(
            turn(speaker="ahmed", subject="ahmed", kind=control.ACTION, chosen_by_user=True)))

    def test_a_decision_is_always_the_persons_even_if_the_caller_says_it_is_colour(self):
        with self.assertRaises(control.ControlError):
            turn(speaker="ahmed", subject="ahmed", kind=control.DECISION, substantive=False)
        review = self.session.review(turn(speaker="ahmed", subject="ahmed",
                                          kind=control.DECISION, chosen_by_user=False))
        self.assertFalse(review)
        self.assertEqual(review.code, control.NARRATION)

    def test_colour_does_not_need_choosing(self):
        self.assertTrue(self.session.review(
            turn(speaker="ahmed", subject="ahmed", kind=control.ACTION, substantive=False)))

    def test_a_default_turn_is_treated_as_substantive(self):
        self.assertTrue(turn(speaker="ahmed", subject="ahmed").substantive)

    def test_the_assistant_speaking_for_its_own_character_is_fine(self):
        self.assertTrue(self.session.review(turn(speaker="mira", subject="mira")))

    def test_a_narration_refusal_is_written_down(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "control.log"
            session = control.Control("ahmed", log_path=log)
            session.review(turn(speaker="ahmed", subject="ahmed", kind=control.THOUGHT))
            rows = control.history(log)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["code"], control.NARRATION)

    def test_enforce_stops_instead_of_writing_the_turn(self):
        with self.assertRaises(control.ControlError):
            self.session.enforce(turn(speaker="ahmed", subject="ahmed", kind=control.ACTION))

    def test_a_turn_of_an_unknown_kind_is_refused(self):
        with self.assertRaises(control.ControlError):
            turn(kind="prophecy")


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.knowledge = control.Knowledge()
        self.session = control.Control("ahmed", knowledge=self.knowledge)

    def test_a_character_does_not_know_what_it_was_never_shown(self):
        review = self.session.review(turn(speaker="mira", facts=("the letter",)))
        self.assertFalse(review)
        self.assertEqual(review.code, control.KNOWLEDGE)

    def test_knowledge_that_came_from_a_scene_is_known(self):
        self.knowledge.reveal("mira", "the letter", how=control.SCENE)
        self.assertTrue(self.knowledge.knows("mira", "the letter"))
        self.assertTrue(self.session.review(turn(speaker="mira", facts=("the letter",))))

    def test_being_told_is_a_way_of_knowing(self):
        self.knowledge.reveal("mira", "the letter", how=control.TOLD)
        self.assertTrue(self.knowledge.knows("mira", "the letter"))

    def test_knowledge_cannot_arrive_because_the_model_knows_it(self):
        with self.assertRaises(control.ControlError):
            self.knowledge.reveal("mira", "the letter", how="model")

    def test_knowledge_belongs_to_one_character_and_does_not_spread(self):
        self.knowledge.reveal("mira", "the letter", how=control.SCENE)
        self.assertFalse(self.knowledge.knows("sam", "the letter"))
        self.assertEqual(self.knowledge.known("sam"), ())

    def test_the_way_it_was_learned_is_kept(self):
        self.knowledge.reveal("mira", "the letter", how=control.OBSERVED, at=10.0)
        self.assertEqual(self.knowledge.source_of("mira", "the letter"), {"how": control.OBSERVED,
                                                                        "at": 10.0})

    def test_forgetting_takes_it_back(self):
        self.knowledge.reveal("mira", "the letter", how=control.SCENE)
        self.assertTrue(self.knowledge.forget("mira", "the letter"))
        self.assertFalse(self.knowledge.knows("mira", "the letter"))
        self.assertFalse(self.knowledge.forget("mira", "the letter"))

    def test_the_persons_own_character_is_not_limited_by_the_story(self):
        self.assertTrue(self.session.review(
            turn(speaker="ahmed", subject="ahmed", facts=("anything",), chosen_by_user=True)))


class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.session = control.Control("ahmed")

    def test_the_assistant_offers_choices(self):
        proposal = self.session.propose("where to spend the night",
                                        ["the inn", "the barn"])
        self.assertEqual(proposal["options"], ("the inn", "the barn"))

    def test_the_person_picks_one_of_them(self):
        self.session.propose("where to spend the night", ["the inn", "the barn"])
        decision = self.session.decide("where to spend the night", "the barn", by=control.USER)
        self.assertEqual(decision["choice"], "the barn")

    def test_the_assistant_cannot_pick(self):
        self.session.propose("where to spend the night", ["the inn", "the barn"])
        with self.assertRaises(control.ControlError):
            self.session.decide("where to spend the night", "the inn", by=control.ASSISTANT)

    def test_a_choice_that_was_not_offered_is_refused(self):
        self.session.propose("where to spend the night", ["the inn"])
        with self.assertRaises(control.ControlError):
            self.session.decide("where to spend the night", "the palace", by=control.USER)

    def test_a_proposal_needs_real_choices(self):
        with self.assertRaises(control.ControlError):
            self.session.propose("where to spend the night", [])

    def test_the_decisions_are_written_down(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "control.log"
            session = control.Control("ahmed", log_path=log)
            session.propose("where to spend the night", ["the inn", "the barn"])
            session.decide("where to spend the night", "the inn", by=control.USER)
            rows = control.history(log)
            self.assertEqual([row["event"] for row in rows], ["proposed", "decided"])
            self.assertEqual(rows[1]["choice"], "the inn")

    def test_the_log_is_readable_json_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "control.log"
            session = control.Control("ahmed", log_path=log)
            session.propose("where to spend the night", ["the inn"])
            for line in log.read_text(encoding="utf-8").splitlines():
                json.loads(line)


if __name__ == "__main__":
    unittest.main()
