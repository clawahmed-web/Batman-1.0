"""Delivering a notice: now, or held until quiet hours end - and never dropped.

``core.notification_policy`` decides whether a notice may be shown now, and nothing delivered it,
so quiet hours were a rule with no effect. This is the delivery: it asks the policy, hands the text
to the sink for each channel the policy named, and keeps what may not be shown yet with the time it
becomes due.

Three things it will not do:

* it will not drop a held notice - ``release`` hands over everything that is due, and the window
  calls it on its own clock;
* it will not invent a channel: a decision that names a channel with no sink delivers on the
  channels that do have one, and says which were missing;
* it will not read the wall clock by itself - the caller passes ``now``, so a hold can be tested
  instead of waited for.
"""
from __future__ import annotations

from datetime import datetime

from core import notification_policy as policy


class Notifier:
    """One delivery point for the app's notices, with the policy applied first."""

    def __init__(self, sinks: dict, *, quiet: str = policy.DEFAULT_QUIET,
                 allow_high_in_quiet: bool = False, now=None):
        self._sinks = dict(sinks or {})
        self.quiet = quiet
        self.allow_high_in_quiet = allow_high_in_quiet
        self._now = now or datetime.now
        self._held: list[dict] = []

    # -- state --------------------------------------------------------------

    def held(self) -> list[dict]:
        """What is waiting, and when it is due. A copy: the caller cannot edit the queue."""
        return [dict(item) for item in self._held]

    # -- delivery -----------------------------------------------------------

    def notify(self, text: str, *, priority: str = policy.NORMAL) -> dict:
        """Deliver now or hold, and say which happened and why."""
        now = self._now()
        decision = policy.decide(priority, now=now, quiet=self.quiet,
                                 allow_high_in_quiet=self.allow_high_in_quiet)
        if decision["deliver"]:
            delivered, missing, failed = self._deliver(text, decision["channels"])
            decision.update({"text": text, "delivered_on": delivered, "missing": missing,
                             "failed": failed})
            return decision
        self._held.append({"text": text, "priority": priority,
                           "due": decision["hold_until"], "reason": decision["reason"]})
        decision.update({"text": text, "delivered_on": [], "missing": [], "failed": []})
        return decision

    def release(self) -> list[dict]:
        """Hand over every held notice whose time has come, and say what went out."""
        now = self._now()
        due = [item for item in self._held if item["due"] <= now]
        if not due:
            return []
        self._held = [item for item in self._held if item["due"] > now]
        sent = []
        for item in due:
            decision = policy.decide(item["priority"], now=now, quiet=self.quiet,
                                     allow_high_in_quiet=self.allow_high_in_quiet)
            delivered, missing, failed = self._deliver(item["text"], decision["channels"])
            sent.append({"text": item["text"], "delivered_on": delivered, "missing": missing,
                         "failed": failed})
        return sent

    def _deliver(self, text: str, channels) -> tuple:
        """(delivered, missing, failed): no sink at all is missing; a sink that raised is failed."""
        delivered, missing, failed = [], [], []
        for channel in channels:
            sink = self._sinks.get(channel)
            if sink is None:
                missing.append(channel)
                continue
            try:
                sink(text)
            except Exception as exc:                    # noqa: BLE001 — one sink cannot stop the rest
                failed.append({"channel": channel, "reason": str(exc)[:200]})
                continue
            delivered.append(channel)
        return delivered, missing, failed
