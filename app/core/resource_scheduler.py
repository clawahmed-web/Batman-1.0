"""Which task gets the machine now, and which waits - without starving anyone.

The matrix asks for a smart resource scheduler. On a laptop running a local model, a
voice turn and an avatar at once, the question is not "how much is free" but "who gets it",
and the wrong answer is either two heavy tasks fighting for the same gigabyte or a low
priority task that never runs because something always outranks it.

The rules:

* a task asks for what it needs - processor units, memory in megabytes, and a graphics
  unit - and the scheduler never admits more than the machine has;
* a task that can never fit, even with nothing else running, is refused with the reason,
  not queued forever;
* a task that fits goes in; a task that does not fit waits, and says what it is waiting for;
* the queue is served by priority, and a task that has waited long enough climbs one step
  at a time up to the top; once two tasks are level, the one that has waited longer goes
  first, so nothing sits at the bottom for ever;
* releasing a task frees exactly what it took, and releasing something that is not running
  is refused rather than quietly ignored.
"""
from __future__ import annotations

from dataclasses import dataclass, field

RUN = "run"
QUEUE = "queue"
REFUSE = "refuse"

#: A task gains one step of priority every this many turns of waiting, up to the top.
AGE_TURNS = 3
#: The top of the priority scale; waiting cannot lift a task past it.
TOP_PRIORITY = 9


class SchedulerError(RuntimeError):
    """The scheduler cannot do what was asked."""


@dataclass(frozen=True)
class Need:
    """What a task takes while it runs."""

    cpu: int = 1
    ram_mb: int = 256
    gpu: int = 0

    def __post_init__(self):
        for name in ("cpu", "ram_mb", "gpu"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise SchedulerError(f"a task's {name} is a whole number, zero or more")


@dataclass
class Task:
    """A task asking to run, and how long it has been asking."""

    id: str
    need: Need
    priority: int = 5
    waited: int = 0
    order: int = 0

    def __post_init__(self):
        if not str(self.id or "").strip():
            raise SchedulerError("a task needs an id")
        if not isinstance(self.priority, int) or isinstance(self.priority, bool):
            raise SchedulerError("a priority is a whole number")
        if not 0 <= self.priority <= 9:
            raise SchedulerError("a priority runs from 0 to 9")


class Scheduler:
    """The machine's budget, what is running, and what is waiting."""

    def __init__(self, cpu: int, ram_mb: int, gpu: int = 0):
        self.budget = Need(cpu=cpu, ram_mb=ram_mb, gpu=gpu)
        self.running: dict = {}
        self.waiting: list = []

    # --- the state --------------------------------------------------------

    def used(self) -> Need:
        cpu = sum(task.need.cpu for task in self.running.values())
        ram = sum(task.need.ram_mb for task in self.running.values())
        gpu = sum(task.need.gpu for task in self.running.values())
        return Need(cpu=cpu, ram_mb=ram, gpu=gpu)

    def free(self) -> Need:
        used = self.used()
        return Need(cpu=self.budget.cpu - used.cpu,
                    ram_mb=self.budget.ram_mb - used.ram_mb,
                    gpu=self.budget.gpu - used.gpu)

    def fits(self, need: Need) -> bool:
        free = self.free()
        return (need.cpu <= free.cpu and need.ram_mb <= free.ram_mb
                and need.gpu <= free.gpu)

    def possible(self, need: Need) -> bool:
        """Whether the task could ever run, with nothing else running."""
        return (need.cpu <= self.budget.cpu and need.ram_mb <= self.budget.ram_mb
                and need.gpu <= self.budget.gpu)

    # --- admitting --------------------------------------------------------

    def submit(self, task: Task) -> dict:
        """Take a task: run it, queue it, or refuse it - and say which and why."""
        if task.id in self.running:
            raise SchedulerError(f"{task.id!r} is already running")
        if any(item.id == task.id for item in self.waiting):
            raise SchedulerError(f"{task.id!r} is already waiting")
        task.order = self._next_order()
        if not self.possible(task.need):
            return {"task": task.id, "decision": REFUSE,
                    "reason": "it needs more than the machine has, even on its own"}
        if self.fits(task.need):
            self.running[task.id] = task
            return {"task": task.id, "decision": RUN, "reason": "it fits now"}
        self.waiting.append(task)
        return {"task": task.id, "decision": QUEUE,
                "reason": self._why_waiting(task.need)}

    def _next_order(self) -> int:
        return 1 + max([task.order for task in self.running.values()]
                       + [task.order for task in self.waiting] + [0])

    def _why_waiting(self, need: Need) -> str:
        free = self.free()
        short = []
        if need.cpu > free.cpu:
            short.append(f"{need.cpu - free.cpu} processor unit(s)")
        if need.ram_mb > free.ram_mb:
            short.append(f"{need.ram_mb - free.ram_mb} MB of memory")
        if need.gpu > free.gpu:
            short.append(f"{need.gpu - free.gpu} graphics unit(s)")
        return "waiting for " + ", ".join(short)

    def release(self, task_id: str) -> Need:
        """Free what a task was using, and take the next one that fits."""
        if task_id not in self.running:
            raise SchedulerError(f"{task_id!r} is not running, so it cannot be released")
        task = self.running.pop(task_id)
        self._promote()
        return task.need

    # --- the queue --------------------------------------------------------

    def _score(self, task: Task) -> int:
        """Priority, lifted by waiting, and never past the top of the scale."""
        return min(TOP_PRIORITY, task.priority + task.waited // AGE_TURNS)

    def promote(self) -> list:
        """Start whatever is waiting and fits, best first. Returns what started."""
        return self._promote()

    def _promote(self) -> list:
        started = []
        changed = True
        while changed:
            changed = False
            for task in sorted(self.waiting,
                               key=lambda item: (-self._score(item), item.order, item.id)):
                if self.fits(task.need):
                    self.waiting.remove(task)
                    self.running[task.id] = task
                    started.append(task.id)
                    changed = True
                    break
        return started

    def turn(self) -> list:
        """One pass of time: everyone waiting gets older, then the queue is served."""
        for task in self.waiting:
            task.waited += 1
        return self._promote()

    def waiting_for(self, task_id: str) -> str:
        for task in self.waiting:
            if task.id == task_id:
                return self._why_waiting(task.need)
        raise SchedulerError(f"{task_id!r} is not waiting")

    def state(self) -> dict:
        return {
            "budget": {"cpu": self.budget.cpu, "ram_mb": self.budget.ram_mb,
                       "gpu": self.budget.gpu},
            "running": sorted(self.running),
            "waiting": sorted(task.id for task in self.waiting),
            "free": {"cpu": self.free().cpu, "ram_mb": self.free().ram_mb,
                     "gpu": self.free().gpu},
        }
