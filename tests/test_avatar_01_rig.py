"""Avatar: the rig is checked before the model is trusted.

The matrix asks for a Rig, Bones and Skeleton check before a model is accepted. A broken
skeleton is only visible when something moves, so it has to be caught on the file:

- a bone needs a unique name, and a parent that exists;
- there is exactly one root, and the hierarchy has no loop;
- a vertex's weights add up to one and point at bones that are there;
- every problem is listed with its bone, not just the first;
- an empty skeleton is refused, not passed.
"""
import unittest

from core import rig_check as rig


def skeleton(**overrides):
    body = {
        "bones": [
            {"name": "hips", "parent": None},
            {"name": "spine", "parent": "hips"},
            {"name": "head", "parent": "spine"},
        ],
        "vertices": [
            {"index": 0, "weights": {"hips": 1.0}},
            {"index": 1, "weights": {"spine": 0.6, "head": 0.4}},
        ],
    }
    body.update(overrides)
    return body


class GoodRigTests(unittest.TestCase):
    def test_a_sound_skeleton_passes(self):
        report = rig.check(skeleton())
        self.assertTrue(report["ok"])
        self.assertEqual(rig.summary(report), "the skeleton is usable")

    def test_require_ok_returns_the_report_when_it_passes(self):
        self.assertTrue(rig.require_ok(skeleton())["ok"])


class BoneTests(unittest.TestCase):
    def test_an_empty_skeleton_is_refused(self):
        with self.assertRaises(rig.RigError):
            rig.check({"bones": []})

    def test_a_skeleton_that_is_not_a_mapping_is_refused(self):
        with self.assertRaises(rig.RigError):
            rig.check(["hips"])

    def test_two_bones_with_the_same_name_are_reported(self):
        report = rig.check(skeleton(bones=[
            {"name": "hips", "parent": None},
            {"name": "hips", "parent": None},
        ]))
        self.assertIn("duplicate_bone", [item["kind"] for item in report["problems"]])

    def test_a_parent_that_is_not_there_is_reported(self):
        report = rig.check(skeleton(bones=[
            {"name": "hips", "parent": None},
            {"name": "spine", "parent": "chest"},
        ]))
        kinds = [item["kind"] for item in report["problems"]]
        self.assertIn("missing_parent", kinds)

    def test_a_loop_in_the_hierarchy_is_found(self):
        report = rig.check(skeleton(bones=[
            {"name": "hips", "parent": "spine"},
            {"name": "spine", "parent": "hips"},
        ]))
        self.assertIn("loop", [item["kind"] for item in report["problems"]])

    def test_two_roots_are_reported(self):
        report = rig.check(skeleton(bones=[
            {"name": "hips", "parent": None},
            {"name": "head", "parent": None},
        ]))
        self.assertIn("several_roots", [item["kind"] for item in report["problems"]])

    def test_a_bone_with_no_name_is_reported(self):
        report = rig.check(skeleton(bones=[{"name": "  ", "parent": None}]))
        self.assertIn("unnamed_bone", [item["kind"] for item in report["problems"]])

    def test_too_many_bones_are_reported(self):
        bones = [{"name": "root", "parent": None}]
        bones += [{"name": f"b{i}", "parent": "root"} for i in range(rig.MAX_BONES)]
        report = rig.check(skeleton(bones=bones, vertices=[]))
        self.assertIn("too_many_bones", [item["kind"] for item in report["problems"]])


class WeightTests(unittest.TestCase):
    def test_weights_that_do_not_add_up_are_reported(self):
        report = rig.check(skeleton(vertices=[{"index": 0, "weights": {"hips": 0.5}}]))
        self.assertIn("weights_do_not_add_up", [item["kind"] for item in report["problems"]])

    def test_a_weight_on_a_bone_that_is_not_there_is_reported(self):
        report = rig.check(skeleton(vertices=[{"index": 0, "weights": {"tail": 1.0}}]))
        self.assertIn("weight_on_missing_bone", [item["kind"] for item in report["problems"]])

    def test_a_vertex_with_no_weights_is_reported(self):
        report = rig.check(skeleton(vertices=[{"index": 0, "weights": {}}]))
        self.assertIn("unweighted_vertex", [item["kind"] for item in report["problems"]])

    def test_a_small_rounding_difference_is_allowed(self):
        report = rig.check(skeleton(vertices=[{"index": 0, "weights": {"hips": 0.999}}]))
        self.assertTrue(report["ok"])


class ReportingTests(unittest.TestCase):
    def test_every_problem_is_listed_not_just_the_first(self):
        report = rig.check(skeleton(
            bones=[{"name": "hips", "parent": None},
                   {"name": "hips", "parent": None},
                   {"name": "spine", "parent": "chest"}],
            vertices=[{"index": 0, "weights": {"hips": 0.5}}]))
        kinds = {item["kind"] for item in report["problems"]}
        self.assertGreaterEqual(len(kinds), 3)

    def test_a_refusal_says_how_many_and_which_kinds(self):
        with self.assertRaises(rig.RigError) as caught:
            rig.require_ok(skeleton(vertices=[{"index": 0, "weights": {"hips": 0.2}}]))
        self.assertIn("cannot be used", str(caught.exception))
        self.assertIn("weights_do_not_add_up", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
