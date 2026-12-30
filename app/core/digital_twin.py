"""A written-down picture of how the app is supposed to be, compared with how it is.

The matrix asks for a digital twin. The useful part of a twin is not a drawing of the
system: it is the difference between what was meant and what is there, said plainly enough
to act on - a component that should be running and is not, a version that moved, a plugin
nobody expected.

The rules:

* the twin only describes: it is written down, compared, and reported. It changes nothing,
  because a tool that fixes what it finds before anyone has looked is a tool that hides
  faults;
* every component says what it is, which version is expected and what state it should be in;
* a comparison answers with the differences, each with the component, what was expected,
  what was found, and how much it matters;
* something that is there and was never declared is reported too - the unexpected is more
  interesting than the missing;
* comparing against a snapshot that does not name the same things is not a drift, it is an
  incomplete reading, and it is refused rather than reported as a fault.
"""
from __future__ import annotations

from dataclasses import dataclass, field

RUNNING = "running"
STOPPED = "stopped"
STATES = (RUNNING, STOPPED)

HIGH = "high"
MEDIUM = "medium"
LOW = "low"


class TwinError(RuntimeError):
    """The twin cannot be compared as asked."""


@dataclass(frozen=True)
class Component:
    """One thing that should exist, with the version and state it should have."""

    id: str
    kind: str
    version: str = ""
    state: str = RUNNING

    def __post_init__(self):
        for name in ("id", "kind"):
            if not str(getattr(self, name) or "").strip():
                raise TwinError(f"a component needs a {name}")
        if self.state not in STATES:
            raise TwinError(f"{self.state!r} is not a state a component can be in")


@dataclass
class Twin:
    """What the app is supposed to look like."""

    components: dict = field(default_factory=dict)

    def declare(self, component: Component) -> Component:
        if component.id in self.components:
            raise TwinError(f"{component.id!r} is already declared")
        self.components[component.id] = component
        return component

    def compare(self, snapshot: dict) -> dict:
        """Compare the declared picture with what was actually found."""
        if not isinstance(snapshot, dict):
            raise TwinError("a snapshot is a mapping of component id to what was found")
        unknown = sorted(set(snapshot) - set(self.components))
        drift = []
        for component in self.components.values():
            found = snapshot.get(component.id)
            if found is None:
                drift.append(_difference(component, "missing", "", HIGH,
                                         "declared, and not there at all"))
                continue
            if not isinstance(found, dict):
                raise TwinError(f"the snapshot entry for {component.id!r} is not a mapping")
            if component.version and str(found.get("version", "")) != component.version:
                drift.append(_difference(component, "version",
                                         str(found.get("version", "")), MEDIUM,
                                         "the version is not the one declared"))
            if str(found.get("state", "")) != component.state:
                severity = HIGH if component.state == RUNNING else LOW
                drift.append(_difference(component, "state", str(found.get("state", "")),
                                         severity, "the state is not the one declared"))
        for component_id in unknown:
            drift.append({"component": component_id, "kind": "unexpected", "expected": "",
                          "found": _short(snapshot[component_id]), "severity": MEDIUM,
                          "why": "found, and never declared"})
        drift.sort(key=lambda item: (_rank(item["severity"]), item["component"], item["kind"]))
        return {"drift": drift, "count": len(drift), "checked": len(self.components),
                "in_step": not drift}

    def summary(self) -> dict:
        return {"components": len(self.components),
                "kinds": sorted({component.kind for component in self.components.values()})}


def _difference(component: Component, kind: str, found: str, severity: str, why: str) -> dict:
    return {"component": component.id, "kind": kind,
            "expected": component.version if kind == "version" else component.state,
            "found": found, "severity": severity, "why": why}


def _short(value) -> str:
    if isinstance(value, dict):
        return str(value.get("version") or value.get("state") or "present")
    return str(value)


def _rank(severity: str) -> int:
    return {HIGH: 0, MEDIUM: 1, LOW: 2}.get(severity, 3)


def describe(report: dict) -> str:
    """One line for a person, instead of the whole report."""
    if report["in_step"]:
        return f"{report['checked']} component(s), everything where it should be"
    worst = report["drift"][0]
    return (f"{report['count']} difference(s) in {report['checked']} component(s); "
            f"the worst is {worst['component']} ({worst['kind']})")
