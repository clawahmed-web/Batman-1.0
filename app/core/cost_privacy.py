"""What a task will cost and where its data goes, said before it is run - or not said at all.

The matrix asks for a cost and privacy advisor. The temptation with a cost estimate is to be
helpful: guess a price, round it, present a number. A guessed price is worse than no price,
because a person budgets on it. So the rule here is that a cost exists only when there is a
price for that exact provider and model in the catalog; otherwise the answer is "no price for
this one", in words, and the person decides.

The privacy half is not an estimate at all. Where the data goes and how long it is kept are facts
about the task, and the advisor states them plainly: this machine, or the provider's name; kept
for this session, kept for thirty days, or not stated. And when the catalog holds a local model
that can do the same work, it says so, because "this would cost nothing and stay here" is the
advice a person actually wants.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

NONE = "none"
SESSION = "session"
DAYS_30 = "30d"
# UNKNOWN exists because the app does not know every provider's retention policy, and a screen that
# guessed it would be telling the person where their data lives based on nothing. "Not stated" is a
# true answer; a made-up "30 days" is not.
UNKNOWN = "unknown"
RETENTIONS = (NONE, SESSION, DAYS_30, UNKNOWN)

RETENTION_TEXT = {
    NONE: "مش محتفظ بيها",
    SESSION: "محتفظ بيها طول الجلسة",
    DAYS_30: "محتفظ بيها ٣٠ يوم",
    UNKNOWN: "مدة الاحتفاظ مش معلنة",
}


class AdvisorError(RuntimeError):
    """The task cannot be advised on as asked."""


@dataclass(frozen=True)
class Price:
    """What one provider charges for one model, per million tokens."""

    provider: str
    model: str
    per_million_input: float
    per_million_output: float
    currency: str = "USD"
    local: bool = False

    def __post_init__(self):
        for name in ("provider", "model", "currency"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise AdvisorError(f"a price says its {name}")
        for name in ("per_million_input", "per_million_output"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                raise AdvisorError(f"a price says its {name.replace('_', ' ')}")


@dataclass
class Catalog:
    """The prices that are known. Nothing is priced that was not put here."""

    prices: dict = field(default_factory=dict)

    def add(self, price: Price) -> Price:
        if not isinstance(price, Price):
            raise AdvisorError("a catalog holds prices")
        key = (price.provider.strip().lower(), price.model.strip().lower())
        if key in self.prices:
            raise AdvisorError("that model already has a price; change it instead of adding it")
        self.prices[key] = price
        return price

    def find(self, provider: str, model: str):
        return self.prices.get((str(provider).strip().lower(), str(model).strip().lower()))

    def local_options(self) -> Sequence[Price]:
        return tuple(price for price in self.prices.values() if price.local)


@dataclass(frozen=True)
class Task:
    """One piece of work, and what is known about it before it runs."""

    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    retention: str = NONE
    local: bool = False

    def __post_init__(self):
        for name in ("provider", "model"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise AdvisorError(f"a task says its {name}")
        for name in ("input_tokens", "output_tokens"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise AdvisorError(f"a task says its {name.replace('_', ' ')}")
        if self.retention not in RETENTIONS:
            raise AdvisorError("a task says how long the provider keeps it")


@dataclass(frozen=True)
class Advice:
    """The answer: what it costs if that is known, where it goes, and what to consider."""

    cost: float | None
    currency: str
    leaves_device: bool
    where: str
    retention: str
    notes: Sequence[str] = field(default_factory=tuple)

    def known(self) -> bool:
        return self.cost is not None

    def text(self) -> str:
        money = (f"{self.cost:.4f} {self.currency}" if self.cost is not None
                 else "التكلفة مش معروفة")
        where = ("على الجهاز" if not self.leaves_device else f"بتروح لـ{self.where}")
        return f"{money} — البيانات {where} — {RETENTION_TEXT[self.retention]}"


def advise(task: Task, catalog: Catalog) -> Advice:
    """Say what is known, and say plainly what is not."""
    if not isinstance(task, Task):
        raise AdvisorError("the advisor advises on a task")
    if not isinstance(catalog, Catalog):
        raise AdvisorError("the advisor reads a catalog of prices")
    price = catalog.find(task.provider, task.model)
    notes = []
    local = task.local or bool(price and price.local)

    cost = None
    currency = price.currency if price else ""
    if price is not None:
        cost = (task.input_tokens * price.per_million_input
                + task.output_tokens * price.per_million_output) / 1_000_000
        if local:
            cost = 0.0
            notes.append("النموذج ده بيشتغل على الجهاز، فمفيش فلوس بتتدفع")
    elif local:
        # A model running on this machine costs nothing whether or not a price is on file. Saying
        # "price unknown" for it would be true about the catalog and false about the money.
        cost = 0.0
        notes.append("النموذج ده بيشتغل على الجهاز، فمفيش فلوس بتتدفع")
    else:
        notes.append(f"مفيش سعر مسجّل لـ{task.provider}/{task.model}، فمش هقدّر رقم من عندي")

    leaves = not local
    if leaves:
        notes.append(f"الطلب بيخرج من الجهاز لـ{task.provider}")
    if task.retention != NONE and leaves:
        notes.append(f"المزوّد {RETENTION_TEXT[task.retention]}")
    if task.retention == UNKNOWN:
        notes.append("مدة الاحتفاظ مش معلنة للبرنامج، فمش هقول رقم من عندي")

    if leaves:
        alternatives = [option for option in catalog.local_options() if option.provider != task.provider]
        if alternatives:
            notes.append("فيه نموذج محلي في القايمة، ممكن الشغل ده يفضل على الجهاز ومجاني")

    return Advice(cost=cost, currency=currency, leaves_device=leaves,
                  where="this machine" if not leaves else task.provider,
                  retention=task.retention, notes=tuple(notes))


def compare(tasks: Sequence[Task], catalog: Catalog) -> list:
    """Advise on several tasks at once, cheapest known first, unknown prices last."""
    advices = [(task, advise(task, catalog)) for task in tasks]
    known = [(task, advice) for task, advice in advices if advice.known()]
    unknown = [(task, advice) for task, advice in advices if not advice.known()]
    known.sort(key=lambda pair: pair[1].cost)
    return [{"provider": task.provider, "model": task.model, "cost": advice.cost,
             "leaves_device": advice.leaves_device, "text": advice.text()}
            for task, advice in known + unknown]

# ------------------------------------------------------------------ reading the configured endpoint

_LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")


def is_local(base_url: str) -> bool:
    """Whether an endpoint is this machine, which is the difference that matters for privacy."""
    import urllib.parse

    host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").lower()
    return host in _LOCAL_HOSTS or host.endswith(".localhost")


def advice_for(base_url: str, model: str) -> Advice:
    """The advice for the model the app is pointed at, from facts and not from guesses.

    No price table ships with the app, so a cloud model comes back with no cost rather than a
    number; a local one is zero because it runs here. Retention is UNKNOWN for a cloud provider
    unless something records it, because the app does not know every provider's policy.
    """
    import urllib.parse

    host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").lower() or "unknown"
    local = is_local(base_url)
    task = Task(
        provider=host,
        model=str(model or "unknown"),
        input_tokens=0,
        output_tokens=0,
        retention=NONE if local else UNKNOWN,
        local=local,
    )
    return advise(task, Catalog())
