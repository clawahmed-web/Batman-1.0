"""The knowledge graph: every fact has an origin, and a guess never becomes a fact.

The matrix asks for a personal knowledge graph. What makes it safe to keep facts about
someone's life is that each one can be traced:

- a node or a link with no source is refused, because it cannot be checked;
- a fact the person stated, one that was seen, and one that was worked out are kept apart;
- a link has to point at two things that exist;
- a link is answered with its direction;
- nothing is deleted: a fact that stopped being true is marked and still readable;
- a caller can ask only for the facts above a bar, so a weak inference cannot look certain.
"""
import unittest

from core import knowledge_graph as kg


def node(node_id, label="", kind="person", source="whatsapp 2026-12-30", origin=kg.STATED,
         confidence=1.0):
    return kg.Node(id=node_id, kind=kind, label=label or node_id, source=source,
                   origin=origin, confidence=confidence)


def edge(source_id, target_id, relation="works_with", source="whatsapp 2026-12-30", **kw):
    return kg.Edge(source_id=source_id, target_id=target_id, relation=relation,
                   source=source, **kw)


class RecordingTests(unittest.TestCase):
    def test_a_fact_with_no_source_is_refused(self):
        with self.assertRaises(kg.GraphError) as caught:
            node("ahmed", source="  ")
        self.assertIn("source", str(caught.exception))

    def test_a_fact_has_to_say_where_it_came_from(self):
        with self.assertRaises(kg.GraphError):
            node("ahmed", origin="rumour")

    def test_a_confidence_outside_zero_to_one_is_refused(self):
        with self.assertRaises(kg.GraphError):
            node("ahmed", confidence=1.5)

    def test_two_things_with_the_same_id_are_refused(self):
        graph = kg.Graph()
        graph.add_node(node("ahmed"))
        with self.assertRaises(kg.GraphError):
            graph.add_node(node("ahmed"))

    def test_a_link_to_something_that_is_not_there_is_refused(self):
        graph = kg.Graph()
        graph.add_node(node("ahmed"))
        with self.assertRaises(kg.GraphError) as caught:
            graph.add_edge(edge("ahmed", "sara"))
        self.assertIn("cannot be linked", str(caught.exception))

    def test_a_link_with_no_relation_is_refused(self):
        with self.assertRaises(kg.GraphError):
            edge("ahmed", "sara", relation="  ")

    def test_the_origin_of_a_fact_is_kept_with_it(self):
        graph = kg.Graph()
        graph.add_node(node("ahmed", origin=kg.STATED))
        graph.add_node(node("voice-idea", kind="idea", origin=kg.INFERRED, confidence=0.4))
        summary = graph.summary()
        self.assertEqual(summary["by_origin"][kg.STATED], 1)
        self.assertEqual(summary["by_origin"][kg.INFERRED], 1)


class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.graph = kg.Graph()
        for name in ("ahmed", "sara", "batman"):
            self.graph.add_node(node(name))
        self.graph.add_edge(edge("ahmed", "batman", relation="owns"))
        self.graph.add_edge(edge("sara", "batman", relation="works_on"))

    def test_a_link_is_answered_with_its_direction(self):
        out = self.graph.links("ahmed", direction=kg.OUT)
        self.assertEqual([(item[0].relation, item[1].id) for item in out], [("owns", "batman")])
        incoming = self.graph.links("batman", direction=kg.IN)
        self.assertEqual(sorted(item[1].id for item in incoming), ["ahmed", "sara"])

    def test_a_direction_that_is_not_a_direction_is_refused(self):
        with self.assertRaises(kg.GraphError):
            self.graph.links("ahmed", direction="sideways")

    def test_a_question_about_something_that_is_not_there_is_refused(self):
        with self.assertRaises(kg.GraphError):
            self.graph.node("nobody")

    def test_the_shortest_chain_between_two_things_is_found(self):
        chain = self.graph.path("ahmed", "batman")
        self.assertEqual(chain[0]["relation"], "owns")
        self.assertEqual(chain[-1]["to"], "batman")

    def test_two_things_with_no_chain_between_them_have_no_path(self):
        self.assertEqual(self.graph.path("sara", "ahmed"), [])

    def test_finding_by_name_puts_the_surest_first(self):
        self.graph.add_node(node("ahmed-2", label="Ahmed Raafat", origin=kg.INFERRED,
                                 confidence=0.3))
        hits = self.graph.find("ahmed")
        self.assertEqual(hits[0].id, "ahmed")
        self.assertEqual(hits[-1].confidence, 0.3)

    def test_only_the_facts_above_the_bar_can_be_asked_for(self):
        self.graph.add_node(node("weak", origin=kg.INFERRED, confidence=0.2))
        self.assertEqual(self.graph.find("weak", min_confidence=0.5), [])
        self.assertEqual(len(self.graph.find("weak", min_confidence=0.1)), 1)

    def test_a_search_with_no_words_is_refused(self):
        with self.assertRaises(kg.GraphError):
            self.graph.find("  ")

    def test_everything_about_one_thing_comes_back_with_its_sources(self):
        found = self.graph.about("batman")
        self.assertEqual(found["node"].id, "batman")
        self.assertEqual(len(found["in"]), 2)
        self.assertTrue(all(edge_item.source for edge_item, _ in found["in"]))


class ForgettingTests(unittest.TestCase):
    def test_a_fact_that_stopped_being_true_is_marked_not_deleted(self):
        graph = kg.Graph()
        graph.add_node(node("old-job", kind="job"))
        graph.forget_node("old-job")
        self.assertFalse(graph.node("old-job").current)
        self.assertEqual(graph.summary()["nodes"], 0)

    def test_a_link_that_stopped_being_true_is_marked_not_deleted(self):
        graph = kg.Graph()
        graph.add_node(node("ahmed"))
        graph.add_node(node("batman"))
        link = graph.add_edge(edge("ahmed", "batman", relation="owns"))
        graph.forget_edge(link)
        self.assertEqual(graph.links("ahmed"), [])
        self.assertEqual(len(graph.edges), 1)


if __name__ == "__main__":
    unittest.main()
