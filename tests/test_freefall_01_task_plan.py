"""Freefall: a multi-step task with a plan, progress, and an instant stop.

The matrix asks for multi-step computer-use with a plan, progress and an immediate stop.
The stop is the part that has to be right: a task that keeps going after it was told to
stop is worse than one that never started.

- the plan is visible before anything runs, and says which steps need a person;
- the stop is checked before every step, and handed to each step;
- a step that needs approval does not run without it, and the run says which step waits;
- a failing step stops the run, keeps the error, and marks the rest as not run;
- a stopped or failed run picks up from where it stopped, keeping what it already did;
- a plan with no steps or duplicate ids is refused before it runs.
"""
import unittest

from core import task_plan as tp


def build(*ids, approval=()):
    return tp.Plan(steps=[tp.Step(step_id, f"do {step_id}", approval=step_id in approval)
                          for step_id in ids])


class PlanTests(unittest.TestCase):
    def test_a_plan_with_no_steps_is_refused(self):
        with self.assertRaises(tp.PlanError) as caught:
            tp.Plan(steps=[])
        self.assertIn("no steps", str(caught.exception))

    def test_two_steps_with_the_same_id_are_refused(self):
        with self.assertRaises(tp.PlanError) as caught:
            build("open", "open")
        self.assertIn("share the id", str(caught.exception))

    def test_a_step_needs_a_title_a_person_can_read(self):
        with self.assertRaises(tp.PlanError):
            tp.Step("open", "   ")

    def test_the_plan_can_be_seen_before_anything_runs(self):
        plan = build("open", "type", approval=("type",))
        self.assertEqual(tp.dry_run(plan), [
            {"id": "open", "title": "do open", "approval": False},
            {"id": "type", "title": "do type", "approval": True},
        ])


class RunTests(unittest.TestCase):
    def test_the_steps_run_in_order_and_the_progress_adds_up(self):
        plan = build("a", "b", "c")
        seen = []
        tp.run(plan, lambda step, stop: seen.append(step.id) or step.id)
        self.assertEqual(seen, ["a", "b", "c"])
        self.assertEqual(plan.status, tp.FINISHED)
        self.assertEqual(plan.progress(), {"status": tp.FINISHED, "done": 3, "total": 3,
                                           "percent": 100, "next": None, "stopped_at": None})

    def test_a_stop_before_the_first_step_means_nothing_was_done(self):
        plan = build("a", "b")
        tp.run(plan, lambda step, stop: "ran", should_stop=lambda: True)
        self.assertEqual(plan.status, tp.STOPPED)
        self.assertEqual(plan.stopped_at, "a")
        self.assertEqual(plan.done_count, 0)

    def test_a_stop_that_arrives_midway_takes_effect_at_the_next_step(self):
        plan = build("a", "b", "c")
        ran = []
        flags = {"stop": False}

        def stop():
            return flags["stop"]

        def runner_then_stop(step, stop_now):
            ran.append(step.id)
            if step.id == "b":
                flags["stop"] = True
            return step.id

        tp.run(plan, runner_then_stop, should_stop=stop)
        self.assertEqual(ran, ["a", "b"])
        self.assertEqual(plan.status, tp.STOPPED)
        self.assertEqual(plan.stopped_at, "c")
        self.assertEqual([step.state for step in plan.steps], [tp.DONE, tp.DONE, tp.PENDING])

    def test_a_step_that_needs_a_person_does_not_run_without_one(self):
        plan = build("open", "delete", approval=("delete",))
        ran = []
        tp.run(plan, lambda step, stop: ran.append(step.id))
        self.assertEqual(ran, ["open"])
        self.assertEqual(plan.status, tp.NEEDS_APPROVAL)
        self.assertEqual(plan.stopped_at, "delete")

    def test_a_step_that_needs_a_person_runs_once_they_agree(self):
        plan = build("open", "delete", approval=("delete",))
        ran = []
        tp.run(plan, lambda step, stop: ran.append(step.id),
               approved=lambda step: step.id == "delete")
        self.assertEqual(ran, ["open", "delete"])
        self.assertEqual(plan.status, tp.FINISHED)

    def test_a_failing_step_stops_the_run_keeps_the_error_and_marks_the_rest(self):
        plan = build("a", "b", "c")

        def runner(step, stop):
            if step.id == "b":
                raise RuntimeError("the window was not there")
            return step.id

        tp.run(plan, runner)
        self.assertEqual(plan.status, tp.FAILED_RUN)
        self.assertEqual(plan.stopped_at, "b")
        self.assertIn("the window was not there", plan.steps[1].error)
        self.assertEqual([step.state for step in plan.steps], [tp.DONE, tp.FAILED, tp.NOT_RUN])
        self.assertEqual(plan.progress()["done"], 1)

    def test_a_stopped_run_picks_up_where_it_stopped_and_keeps_what_it_did(self):
        plan = build("a", "b")
        ran = []
        tp.run(plan, lambda step, stop: ran.append(step.id), should_stop=lambda: True)
        self.assertEqual(ran, [])
        tp.resume(plan, lambda step, stop: ran.append(step.id))
        self.assertEqual(ran, ["a", "b"])
        self.assertEqual(plan.status, tp.FINISHED)

    def test_a_failed_run_can_be_picked_up_after_the_problem_is_gone(self):
        plan = build("a", "b")
        attempts = {"b": 0}

        def flaky(step, stop):
            if step.id == "b":
                attempts["b"] += 1
                if attempts["b"] == 1:
                    raise RuntimeError("not yet")
            return step.id

        tp.run(plan, flaky)
        self.assertEqual(plan.status, tp.FAILED_RUN)
        tp.resume(plan, flaky)
        self.assertEqual(plan.status, tp.FINISHED)
        self.assertEqual([step.state for step in plan.steps], [tp.DONE, tp.DONE])

    def test_a_finished_plan_is_not_run_again(self):
        plan = build("a")
        tp.run(plan, lambda step, stop: step.id)
        with self.assertRaises(tp.PlanError):
            tp.run(plan, lambda step, stop: step.id)
        with self.assertRaises(tp.PlanError):
            tp.resume(plan, lambda step, stop: step.id)

    def test_the_summary_says_what_each_step_did(self):
        plan = build("a", "b")
        tp.run(plan, lambda step, stop: step.id)
        self.assertEqual(plan.summary(), [
            {"id": "a", "title": "do a", "state": tp.DONE, "error": None},
            {"id": "b", "title": "do b", "state": tp.DONE, "error": None},
        ])

    def test_the_step_gets_the_stop_so_it_can_give_up_inside_itself(self):
        plan = build("long")
        seen = {}

        def runner(step, stop):
            seen["stop"] = callable(stop)
            return "done"

        tp.run(plan, runner)
        self.assertTrue(seen["stop"])


if __name__ == "__main__":
    unittest.main()
