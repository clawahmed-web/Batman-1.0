"""Self-development: the model writes the change, and the engine refuses a bad one.

Stage one of the loop. The model is often wrong, so what matters is what the engine does
with its answer:

- a good answer becomes a plan with the files and the tests to run;
- the model saying it is not sure is a refusal with a reason, not a patch;
- an answer below the confidence bar is refused, and says the number;
- an answer that is not the shape it was asked for is refused;
- a change whose text is missing, or appears twice, is refused - it would land elsewhere;
- a change to a file that was not shown, or to a guarded file, is refused;
- a model that cannot be reached is not a patch.
"""
import json
import unittest

from core import dev_propose as propose

FILE = """def greet(name):
    return "hello " + name
"""

FILES = {"app/core/greeting.py": FILE}


def answer(**overrides):
    body = {
        "confident": True,
        "confidence": 0.9,
        "reason": "the greeting ignores an empty name",
        "changes": [{"path": "app/core/greeting.py",
                     "find": 'return "hello " + name',
                     "replace": 'return "hello " + (name or "you")'}],
    }
    body.update(overrides)
    return json.dumps(body)


def fake(text):
    return lambda prompt: text


class GoodAnswerTests(unittest.TestCase):
    def test_a_good_answer_becomes_a_plan_the_engine_can_apply(self):
        result = propose.propose("empty names break the greeting", files=FILES,
                                 ask=fake(answer()), branch="engine/greeting")
        self.assertEqual(result.plan.files, ["app/core/greeting.py"])
        self.assertEqual(result.plan.tests, ["greeting"])
        self.assertEqual(result.plan.branch, "engine/greeting")
        self.assertIn('(name or "you")', result.changes["app/core/greeting.py"])

    def test_the_prompt_carries_the_problem_the_file_and_the_shape_of_the_answer(self):
        seen = {}

        def ask(prompt):
            seen["prompt"] = prompt
            return answer()

        propose.propose("empty names break the greeting", files=FILES, ask=ask,
                        branch="engine/greeting")
        self.assertIn("empty names break the greeting", seen["prompt"])
        self.assertIn("def greet(name)", seen["prompt"])
        self.assertIn('"changes"', seen["prompt"])

    def test_a_fenced_answer_is_read_as_json(self):
        fenced = "```json\n" + answer() + "\n```"
        result = propose.propose("x", files=FILES, ask=fake(fenced), branch="engine/a")
        self.assertEqual(result.plan.files, ["app/core/greeting.py"])


class RefusalTests(unittest.TestCase):
    def test_a_model_that_says_it_is_not_sure_is_a_refusal_with_a_reason(self):
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, branch="engine/a",
                            ask=fake(answer(confident=False, reason="the fix needs a decision")))
        self.assertIn("needs a decision", str(caught.exception))

    def test_an_answer_below_the_bar_is_refused_and_says_the_number(self):
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, ask=fake(answer(confidence=0.3)), branch="engine/a")
        self.assertIn("30%", str(caught.exception))

    def test_an_answer_that_is_not_json_is_refused(self):
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, ask=fake("I would just change the greeting"),
                            branch="engine/a")
        self.assertIn("shape", str(caught.exception))

    def test_an_answer_with_no_confidence_is_refused(self):
        body = json.loads(answer())
        del body["confidence"]
        with self.assertRaises(propose.NotSure):
            propose.propose("x", files=FILES, ask=fake(json.dumps(body)), branch="engine/a")

    def test_a_proposal_with_no_change_is_refused(self):
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, ask=fake(answer(changes=[])), branch="engine/a")
        self.assertIn("no change", str(caught.exception))

    def test_text_that_is_not_in_the_file_is_refused(self):
        changes = [{"path": "app/core/greeting.py", "find": "return 'hi'", "replace": "x"}]
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, ask=fake(answer(changes=changes)), branch="engine/a")
        self.assertIn("not in", str(caught.exception))

    def test_text_that_appears_twice_is_refused_because_it_would_land_elsewhere(self):
        twice = "value = 1\nvalue = 1\n"
        files = {"app/core/twice.py": twice}
        changes = [{"path": "app/core/twice.py", "find": "value = 1", "replace": "value = 2"}]
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=files, ask=fake(answer(changes=changes)), branch="engine/a")
        self.assertIn("2 times", str(caught.exception))

    def test_a_file_the_model_was_not_shown_is_refused(self):
        changes = [{"path": "app/core/other.py", "find": "x", "replace": "y"}]
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, ask=fake(answer(changes=changes)), branch="engine/a")
        self.assertIn("not shown", str(caught.exception))

    def test_a_guarded_file_is_refused(self):
        files = {"app/core/payments.py": "amount = 1\n"}
        changes = [{"path": "app/core/payments.py", "find": "amount = 1", "replace": "amount = 2"}]
        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=files, ask=fake(answer(changes=changes)), branch="engine/a")
        self.assertIn("never changes", str(caught.exception))

    def test_a_model_that_cannot_be_reached_is_not_a_patch(self):
        def ask(prompt):
            raise TimeoutError("no answer")

        with self.assertRaises(propose.NotSure) as caught:
            propose.propose("x", files=FILES, ask=ask, branch="engine/a")
        self.assertIn("could not be reached", str(caught.exception))

    def test_a_proposal_needs_a_problem_and_a_file(self):
        with self.assertRaises(propose.ProposalError):
            propose.propose("  ", files=FILES, ask=fake(answer()), branch="engine/a")
        with self.assertRaises(propose.ProposalError):
            propose.propose("x", files={}, ask=fake(answer()), branch="engine/a")

    def test_the_bar_can_be_raised_by_the_caller(self):
        with self.assertRaises(propose.NotSure):
            propose.propose("x", files=FILES, ask=fake(answer(confidence=0.7)),
                            branch="engine/a", threshold=0.95)


if __name__ == "__main__":
    unittest.main()
