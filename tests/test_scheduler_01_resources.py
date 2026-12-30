"""Resource scheduler: who gets the machine, and nobody waits for ever.

The matrix asks for a smart resource scheduler. The two failures that matter are admitting
more than the machine has, and letting a low-priority task wait for ever:

- a task that fits runs, and the totals never go past the budget;
- a task that cannot fit waits and says what it is waiting for;
- a task that could never fit is refused, not queued;
- releasing frees exactly what was taken, and promotes what now fits;
- priority decides, and a task that has waited long enough gains on the ones above it;
- releasing something that is not running is refused.
"""
import unittest

from core import resource_scheduler as sched


def machine():
    return sched.Scheduler(cpu=4, ram_mb=2048, gpu=1)


def task(name, cpu=1, ram=512, gpu=0, priority=5):
    return sched.Task(name, sched.Need(cpu=cpu, ram_mb=ram, gpu=gpu), priority=priority)


class AdmitTests(unittest.TestCase):
    def test_a_task_that_fits_runs(self):
        decision = machine().submit(task("voice"))
        self.assertEqual(decision["decision"], sched.RUN)

    def test_the_totals_never_go_past_the_budget(self):
        box = machine()
        for name in ("a", "b", "c", "d"):
            box.submit(task(name))
        self.assertLessEqual(box.used().cpu, box.budget.cpu)
        self.assertLessEqual(box.used().ram_mb, box.budget.ram_mb)

    def test_a_task_that_does_not_fit_waits_and_says_what_for(self):
        box = machine()
        box.submit(task("model", cpu=3, ram=1024))
        decision = box.submit(task("avatar", cpu=2, ram=512))
        self.assertEqual(decision["decision"], sched.QUEUE)
        self.assertIn("processor", decision["reason"])

    def test_a_task_that_could_never_fit_is_refused_not_queued(self):
        decision = machine().submit(task("huge", cpu=16, ram=512))
        self.assertEqual(decision["decision"], sched.REFUSE)
        self.assertIn("more than the machine has", decision["reason"])
        self.assertEqual(machine().waiting, [])

    def test_the_same_task_cannot_be_submitted_twice(self):
        box = machine()
        box.submit(task("voice"))
        with self.assertRaises(sched.SchedulerError):
            box.submit(task("voice"))

    def test_a_task_with_a_negative_need_is_refused(self):
        with self.assertRaises(sched.SchedulerError):
            sched.Need(cpu=-1)


class ReleaseTests(unittest.TestCase):
    def test_releasing_frees_exactly_what_was_taken(self):
        box = machine()
        box.submit(task("model", cpu=2, ram=1024))
        box.release("model")
        self.assertEqual(box.used().cpu, 0)
        self.assertEqual(box.used().ram_mb, 0)

    def test_releasing_promotes_what_now_fits(self):
        box = machine()
        box.submit(task("model", cpu=4, ram=2048))
        box.submit(task("avatar", cpu=2, ram=512))
        started = box.promote()
        self.assertEqual(started, [])
        box.release("model")
        self.assertEqual(box.state()["running"], ["avatar"])

    def test_releasing_something_that_is_not_running_is_refused(self):
        with self.assertRaises(sched.SchedulerError):
            machine().release("ghost")


class QueueTests(unittest.TestCase):
    def test_priority_decides_who_goes_first(self):
        box = sched.Scheduler(cpu=1, ram_mb=2048)
        box.submit(task("busy", cpu=1, ram=1024))
        box.submit(task("low", cpu=1, ram=256, priority=2))
        box.submit(task("high", cpu=1, ram=256, priority=9))
        box.release("busy")
        self.assertEqual(box.state()["running"], ["high"])

    def test_a_task_that_waited_long_enough_gains_on_the_ones_above_it(self):
        box = sched.Scheduler(cpu=1, ram_mb=2048)
        box.submit(task("busy", cpu=1, ram=1024))
        box.submit(task("low", cpu=1, ram=256, priority=1))
        box.submit(task("high", cpu=1, ram=256, priority=9))
        for _ in range(25):
            box.turn()
        box.release("busy")
        self.assertEqual(box.state()["running"], ["low"])

    def test_a_waiting_task_can_say_what_it_is_waiting_for(self):
        box = machine()
        box.submit(task("model", cpu=4, ram=2048))
        box.submit(task("avatar", cpu=1, ram=256))
        self.assertIn("waiting for", box.waiting_for("avatar"))

    def test_asking_about_a_task_that_is_not_waiting_is_refused(self):
        with self.assertRaises(sched.SchedulerError):
            machine().waiting_for("ghost")

    def test_the_state_says_what_is_running_and_what_is_free(self):
        box = machine()
        box.submit(task("voice", cpu=1, ram=512))
        state = box.state()
        self.assertEqual(state["running"], ["voice"])
        self.assertEqual(state["free"]["cpu"], 3)


if __name__ == "__main__":
    unittest.main()
