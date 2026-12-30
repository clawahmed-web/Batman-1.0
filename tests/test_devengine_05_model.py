"""The model the loop asks: the app's own client, and a loud failure when it is not there.

- the prompt goes to the client with the system instruction that asks for JSON;
- the answer comes back as it was, not trimmed into shape;
- a client that fails is a loud failure, which the loop turns into "not sure";
- an empty answer is a failure, not an empty proposal;
- an empty prompt is not sent at all.
"""
import unittest

from core import dev_model


class AskTests(unittest.TestCase):
    def test_the_prompt_and_the_system_instruction_reach_the_client(self):
        seen = {}

        def call(prompt, system=None):
            seen["prompt"] = prompt
            seen["system"] = system
            return "{}"

        ask = dev_model.make_ask(call)
        ask("fix the greeting")
        self.assertEqual(seen["prompt"], "fix the greeting")
        self.assertIn("JSON", seen["system"])

    def test_the_answer_is_handed_back_as_it_came(self):
        ask = dev_model.make_ask(lambda prompt, system=None: "  {\"a\": 1}  ")
        self.assertEqual(ask("x"), "  {\"a\": 1}  ")

    def test_a_client_that_fails_is_a_loud_failure(self):
        def call(prompt, system=None):
            raise ConnectionError("ollama is not running")

        ask = dev_model.make_ask(call)
        with self.assertRaises(dev_model.ModelUnavailable) as caught:
            ask("x")
        self.assertIn("ollama is not running", str(caught.exception))

    def test_an_empty_answer_is_a_failure_not_an_empty_proposal(self):
        ask = dev_model.make_ask(lambda prompt, system=None: "   ")
        with self.assertRaises(dev_model.ModelUnavailable):
            ask("x")

    def test_an_empty_prompt_is_not_sent(self):
        asked = []
        ask = dev_model.make_ask(lambda prompt, system=None: asked.append(prompt) or "{}")
        with self.assertRaises(dev_model.ModelUnavailable):
            ask("  ")
        self.assertEqual(asked, [])


if __name__ == "__main__":
    unittest.main()
