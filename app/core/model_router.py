"""Choosing which model answers: by what the task needs, what it costs, and who may see it.

The app can talk to a model on this machine and to models over the network, and today
whichever one is configured answers everything. That is wrong in both directions: a
question that has to stay on the machine can leave it, and a hard task can be handed to
a model too small to do it.

The rules:

* a model is described once - where it runs, what it costs per thousand tokens, how
  much context it holds, and what it can do - and the router only ever picks from that
  list;
* a task says what it needs. An unknown task kind is refused, not defaulted, because a
  default here silently changes who sees the user's data;
* a private task may only go to a model that runs on this machine. If no local model
  fits, the answer is "no", with the reason, never a quiet trip to the network;
* among the models that fit, the cheapest wins; between two that cost the same, the
  smaller one wins, because it is enough for the task and lighter on the machine; and
  a remaining tie is broken by name, so the same question twice gets the same answer;
* a task with a cost ceiling gets the cheapest model under it, or nothing;
* the choice comes back with the reason it was made, so the app can show which model
  actually answered instead of implying it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

LOCAL = "local"
CLOUD = "cloud"

#: What a task can ask for. Anything else is refused.
CHAT = "chat"
TOOLS = "tools"
VISION = "vision"
LONG_DOCUMENT = "long_document"
PRIVATE = "private"
TASK_KINDS = frozenset({CHAT, TOOLS, VISION, LONG_DOCUMENT, PRIVATE})


class RoutingError(RuntimeError):
    """No model fits the task, and the router will not pretend one does."""


@dataclass(frozen=True)
class Model:
    """One model the app may use, described in the terms the router decides on."""

    name: str
    provider: str
    where: str                      # LOCAL or CLOUD
    cost_per_1k: float = 0.0        # in the currency the app bills in; 0 for local
    context: int = 8192             # tokens the model can hold
    abilities: frozenset = field(default_factory=frozenset)

    def __post_init__(self):
        if self.where not in (LOCAL, CLOUD):
            raise RoutingError(f"{self.name!r} runs somewhere that is neither local nor cloud")
        if self.cost_per_1k < 0:
            raise RoutingError(f"{self.name!r} cannot have a negative cost")
        if self.context <= 0:
            raise RoutingError(f"{self.name!r} needs a positive context size")

    @property
    def is_local(self) -> bool:
        return self.where == LOCAL


@dataclass(frozen=True)
class Need:
    """What a task needs from a model, before any model is looked at."""

    kind: str
    tokens: int = 0                 # how much context the task needs
    max_cost_per_1k: float | None = None


def check(need: Need) -> Need:
    """Refuse a need the router cannot answer honestly."""
    if need.kind not in TASK_KINDS:
        raise RoutingError(f"{need.kind!r} is not a kind of task the router knows")
    if need.tokens < 0:
        raise RoutingError("a task cannot need a negative number of tokens")
    if need.max_cost_per_1k is not None and need.max_cost_per_1k < 0:
        raise RoutingError("a cost ceiling cannot be negative")
    return need


def _fits(model: Model, need: Need) -> bool:
    if need.kind == PRIVATE and not model.is_local:
        return False
    if need.kind == TOOLS and "tools" not in model.abilities:
        return False
    if need.kind == VISION and "vision" not in model.abilities:
        return False
    if need.tokens and model.context < need.tokens:
        return False
    if need.max_cost_per_1k is not None and model.cost_per_1k > need.max_cost_per_1k:
        return False
    return True


def choose(models, need: Need) -> dict:
    """Pick the cheapest model that fits, and say why it was picked."""
    need = check(need)
    models = list(models)
    if not models:
        raise RoutingError("there are no models to choose from")
    fitting = [model for model in models if _fits(model, need)]
    if not fitting:
        raise RoutingError(_why_not(models, need))
    # Cheapest first, then the smallest that is enough, then the name, so the same
    # question twice gets the same answer.
    fitting.sort(key=lambda model: (model.cost_per_1k, model.context, model.name))
    chosen = fitting[0]
    reason = f"cheapest of {len(fitting)} model(s) that fit a {need.kind} task"
    if chosen.is_local:
        reason += ", and it runs on this machine"
    return {
        "model": chosen.name,
        "provider": chosen.provider,
        "where": chosen.where,
        "cost_per_1k": chosen.cost_per_1k,
        "reason": reason,
    }


def _why_not(models, need: Need) -> str:
    """Say what each model was missing, so a refusal is actionable."""
    if need.kind == PRIVATE:
        return ("a private task may only use a model on this machine, and no local model"
                " fits it")
    reasons = []
    for model in models:
        missing = []
        if need.kind == TOOLS and "tools" not in model.abilities:
            missing.append("cannot call tools")
        if need.kind == VISION and "vision" not in model.abilities:
            missing.append("cannot see images")
        if need.tokens and model.context < need.tokens:
            missing.append(f"holds {model.context} tokens, the task needs {need.tokens}")
        if need.max_cost_per_1k is not None and model.cost_per_1k > need.max_cost_per_1k:
            missing.append(f"costs {model.cost_per_1k} per 1k, over the ceiling")
        reasons.append(f"{model.name}: " + (", ".join(missing) or "does not fit"))
    return "no model fits this task - " + "; ".join(reasons)


def cheapest(models, need: Need) -> dict | None:
    """The same choice, or None instead of raising, for callers that have a fallback."""
    try:
        return choose(models, need)
    except RoutingError:
        return None
