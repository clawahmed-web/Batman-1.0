"""Models: picking one by what the task needs, what it costs, and who may see it.

The matrix asks for a router that chooses by task kind, cost and privacy. The rule
that matters most is the one about privacy: a question that has to stay on this
machine must never be answered over the network because no local model was handy.

- an unknown task kind is refused, not defaulted;
- a private task only ever gets a model that runs on this machine, or an error that
  says so;
- among the models that fit, the cheapest wins, and a tie is broken by name;
- a task that needs tools, or sight, or a big context, does not get a model without
  them;
- a cost ceiling is respected, and a refusal names what each model was missing;
- the answer says which model was picked and why.
"""
import unittest

from core import model_router as router

LOCAL_SMALL = router.Model("qwen3-4b", "ollama", router.LOCAL, cost_per_1k=0.0, context=8192,
                           abilities=frozenset({"tools"}))
LOCAL_BIG = router.Model("qwen3-14b", "ollama", router.LOCAL, cost_per_1k=0.0, context=32768,
                         abilities=frozenset({"tools", "vision"}))
CLOUD_CHEAP = router.Model("flash", "gemini", router.CLOUD, cost_per_1k=0.01, context=1000000,
                           abilities=frozenset({"tools", "vision"}))
CLOUD_DEAR = router.Model("pro", "gemini", router.CLOUD, cost_per_1k=0.5, context=1000000,
                          abilities=frozenset({"tools", "vision"}))
FLEET = [LOCAL_SMALL, LOCAL_BIG, CLOUD_CHEAP, CLOUD_DEAR]


class ChoosingTests(unittest.TestCase):
    def test_an_ordinary_question_goes_to_the_cheapest_model_that_fits(self):
        picked = router.choose(FLEET, router.Need(router.CHAT))
        self.assertEqual(picked["model"], "qwen3-4b")
        self.assertEqual(picked["where"], router.LOCAL)
        self.assertIn("cheapest", picked["reason"])

    def test_a_private_task_never_leaves_the_machine(self):
        picked = router.choose(FLEET, router.Need(router.PRIVATE))
        self.assertEqual(picked["where"], router.LOCAL)
        self.assertEqual(picked["model"], "qwen3-4b")

    def test_a_private_task_with_no_local_model_is_refused_rather_than_sent_out(self):
        with self.assertRaises(router.RoutingError) as caught:
            router.choose([CLOUD_CHEAP, CLOUD_DEAR], router.Need(router.PRIVATE))
        self.assertIn("on this machine", str(caught.exception))

    def test_a_task_that_needs_tools_does_not_get_a_model_without_them(self):
        blind = router.Model("plain", "ollama", router.LOCAL, context=8192)
        picked = router.choose([blind, LOCAL_SMALL], router.Need(router.TOOLS))
        self.assertEqual(picked["model"], "qwen3-4b")

    def test_a_task_that_needs_sight_does_not_get_a_model_that_cannot_see(self):
        picked = router.choose(FLEET, router.Need(router.VISION))
        self.assertEqual(picked["model"], "qwen3-14b")

    def test_a_long_document_goes_to_a_model_that_holds_it(self):
        picked = router.choose(FLEET, router.Need(router.LONG_DOCUMENT, tokens=400000))
        self.assertEqual(picked["model"], "flash")

    def test_a_cost_ceiling_is_respected(self):
        with self.assertRaises(router.RoutingError) as caught:
            router.choose([CLOUD_DEAR], router.Need(router.CHAT, max_cost_per_1k=0.05))
        self.assertIn("over the ceiling", str(caught.exception))

    def test_a_ceiling_that_only_one_model_meets_picks_it(self):
        picked = router.choose([CLOUD_CHEAP, CLOUD_DEAR], router.Need(router.CHAT,
                                                                    max_cost_per_1k=0.05))
        self.assertEqual(picked["model"], "flash")

    def test_between_two_models_that_cost_the_same_the_smaller_one_wins(self):
        picked = router.choose([LOCAL_BIG, LOCAL_SMALL], router.Need(router.CHAT))
        self.assertEqual(picked["model"], "qwen3-4b")

    def test_a_remaining_tie_is_broken_by_name_so_the_same_question_agrees(self):
        b = router.Model("bbb", "ollama", router.LOCAL, context=8192)
        a = router.Model("aaa", "ollama", router.LOCAL, context=8192)
        first = router.choose([b, a], router.Need(router.CHAT))
        second = router.choose([a, b], router.Need(router.CHAT))
        self.assertEqual(first["model"], "aaa")
        self.assertEqual(second["model"], "aaa")

    def test_a_refusal_says_what_each_model_was_missing(self):
        with self.assertRaises(router.RoutingError) as caught:
            router.choose([LOCAL_SMALL], router.Need(router.VISION))
        message = str(caught.exception)
        self.assertIn("qwen3-4b", message)
        self.assertIn("cannot see images", message)

    def test_no_models_at_all_is_refused_not_guessed(self):
        with self.assertRaises(router.RoutingError) as caught:
            router.choose([], router.Need(router.CHAT))
        self.assertIn("no models", str(caught.exception))

    def test_an_unknown_task_kind_is_refused(self):
        with self.assertRaises(router.RoutingError) as caught:
            router.choose(FLEET, router.Need("translate_everything"))
        self.assertIn("not a kind of task", str(caught.exception))

    def test_a_negative_cost_ceiling_is_refused(self):
        with self.assertRaises(router.RoutingError):
            router.choose(FLEET, router.Need(router.CHAT, max_cost_per_1k=-1))

    def test_a_model_that_runs_nowhere_real_is_refused(self):
        with self.assertRaises(router.RoutingError):
            router.Model("ghost", "nowhere", "mars", context=8192)

    def test_cheapest_returns_none_instead_of_raising_for_callers_with_a_fallback(self):
        self.assertIsNone(router.cheapest([CLOUD_DEAR], router.Need(router.PRIVATE)))
        self.assertEqual(router.cheapest(FLEET, router.Need(router.CHAT))["model"], "qwen3-4b")


if __name__ == "__main__":
    unittest.main()
