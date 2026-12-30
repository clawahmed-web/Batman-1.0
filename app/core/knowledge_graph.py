"""What the assistant knows about the person's world, and where each thing came from.

The matrix asks for a personal knowledge graph. A graph of facts about someone's life is
only worth having if every fact can be traced back to where it came from, and if a guess
never gets promoted into a fact by sitting in the same table for long enough.

The rules:

* every node and every edge carries its source and the date it was learned, or it is not
  added at all - a fact with no origin cannot be checked and cannot be corrected;
* a fact the person stated and a fact the assistant inferred are different kinds, and the
  difference is on the record, not in a comment;
* a link between two things has to point at two things that exist;
* a link is answered with its direction, because "works with" and "is worked for by" are
  not the same sentence;
* nothing is deleted: a fact that stops being true is marked as no longer current, and it
  can still be read;
* a fact carries how sure it is, and a caller can ask only for the ones above a bar.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

STATED = "stated"        # the person said it
OBSERVED = "observed"    # it was seen in a message, a file, a calendar
INFERRED = "inferred"    # the assistant worked it out

ORIGINS = (STATED, OBSERVED, INFERRED)

OUT = "out"
IN = "in"


class GraphError(RuntimeError):
    """The graph cannot record that as asked."""


def _check_origin(origin: str) -> str:
    if origin not in ORIGINS:
        raise GraphError(f"{origin!r} is not a kind of origin")
    return origin


def _check_source(source: str) -> str:
    if not str(source or "").strip():
        raise GraphError("a fact without a source cannot be checked, so it is not recorded")
    return str(source).strip()


def _check_confidence(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GraphError("a confidence is a number from 0 to 1")
    value = float(value)
    if not 0.0 <= value <= 1.0:
        raise GraphError("a confidence runs from 0 to 1")
    return value


@dataclass
class Node:
    """One thing in the person's world: a person, a project, a place, a fact."""

    id: str
    kind: str
    label: str
    source: str
    origin: str = STATED
    confidence: float = 1.0
    at: str = ""
    current: bool = True

    def __post_init__(self):
        for name in ("id", "kind", "label"):
            if not str(getattr(self, name) or "").strip():
                raise GraphError(f"a node needs a {name}")
        self.source = _check_source(self.source)
        self.origin = _check_origin(self.origin)
        self.confidence = _check_confidence(self.confidence)
        if not self.at:
            self.at = _now()


@dataclass
class Edge:
    """A link between two things, said in one direction."""

    source_id: str
    target_id: str
    relation: str
    source: str
    origin: str = STATED
    confidence: float = 1.0
    at: str = ""
    current: bool = True

    def __post_init__(self):
        for name in ("source_id", "target_id", "relation"):
            if not str(getattr(self, name) or "").strip():
                raise GraphError(f"a link needs a {name.replace('_id', '')}")
        self.source = _check_source(self.source)
        self.origin = _check_origin(self.origin)
        self.confidence = _check_confidence(self.confidence)
        if not self.at:
            self.at = _now()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Graph:
    """The nodes, the links, and the questions you can ask of them."""

    def __init__(self):
        self.nodes: dict = {}
        self.edges: list = []

    # --- recording --------------------------------------------------------

    def add_node(self, node: Node) -> Node:
        if node.id in self.nodes:
            raise GraphError(f"there is already a node called {node.id!r}")
        self.nodes[node.id] = node
        return node

    def add_edge(self, edge: Edge) -> Edge:
        for end in (edge.source_id, edge.target_id):
            if end not in self.nodes:
                raise GraphError(f"{end!r} is not in the graph, so it cannot be linked")
        self.edges.append(edge)
        return edge

    def forget_node(self, node_id: str) -> Node:
        """A fact that stopped being true: marked, not removed."""
        node = self.node(node_id)
        node.current = False
        return node

    def forget_edge(self, edge: Edge) -> Edge:
        edge.current = False
        return edge

    # --- reading ----------------------------------------------------------

    def node(self, node_id: str) -> Node:
        found = self.nodes.get(node_id)
        if found is None:
            raise GraphError(f"there is no node called {node_id!r}")
        return found

    def find(self, text: str, *, kind: str = "", min_confidence: float = 0.0) -> list:
        """Nodes whose label contains the words, best first."""
        wanted = str(text or "").strip().lower()
        if not wanted:
            raise GraphError("a search needs at least one word")
        hits = [node for node in self.nodes.values()
                if node.current and wanted in node.label.lower()
                and (not kind or node.kind == kind)
                and node.confidence >= min_confidence]
        return sorted(hits, key=lambda node: (-node.confidence, node.id))

    def links(self, node_id: str, *, direction: str = OUT, relation: str = "",
              min_confidence: float = 0.0) -> list:
        """What this node points at, or what points at it."""
        if direction not in (OUT, IN):
            raise GraphError(f"{direction!r} is not a direction")
        self.node(node_id)
        found = []
        for edge in self.edges:
            if not edge.current or edge.confidence < min_confidence:
                continue
            if relation and edge.relation != relation:
                continue
            if direction == OUT and edge.source_id == node_id:
                found.append((edge, self.nodes[edge.target_id]))
            elif direction == IN and edge.target_id == node_id:
                found.append((edge, self.nodes[edge.source_id]))
        return sorted(found, key=lambda pair: (pair[0].relation, pair[1].id))

    def path(self, start: str, end: str, *, max_steps: int = 6) -> list:
        """The shortest chain of links between two things, or nothing."""
        self.node(start)
        self.node(end)
        if start == end:
            return []
        queue = [(start, [])]
        seen = {start}
        while queue:
            current, trail = queue.pop(0)
            if len(trail) >= max_steps:
                continue
            for edge, other in self.links(current, direction=OUT):
                if other.id in seen:
                    continue
                step = {"from": current, "relation": edge.relation, "to": other.id}
                if other.id == end:
                    return trail + [step]
                seen.add(other.id)
                queue.append((other.id, trail + [step]))
        return []

    def about(self, label: str) -> dict:
        """Everything recorded about one thing, with where each part came from."""
        hits = self.find(label)
        if not hits:
            return {"node": None, "out": [], "in": []}
        node = hits[0]
        return {
            "node": node,
            "out": [(edge, other) for edge, other in self.links(node.id, direction=OUT)],
            "in": [(edge, other) for edge, other in self.links(node.id, direction=IN)],
        }

    def summary(self) -> dict:
        current = [node for node in self.nodes.values() if node.current]
        return {
            "nodes": len(current),
            "edges": len([edge for edge in self.edges if edge.current]),
            "by_origin": {origin: len([node for node in current if node.origin == origin])
                          for origin in ORIGINS},
        }
