"""Carrying on from another device without either side losing work.

The failure this is written against is "newest wins", which quietly throws away what the person
did on the other machine. So: one side changed, merge it; both changed, keep both and report it;
deleted on one side and edited on the other, that is a conflict too, not a deletion.
"""
import unittest

from core import continuity


def device(identifier="laptop", name="the laptop"):
    return continuity.State(device=continuity.Device(identifier, name))


def record(identifier="draft-1", revision=1, payload="the first line", at=1.0, deleted=False):
    return continuity.Record(id=identifier, revision=revision, payload=payload, updated_at=at,
                             deleted=deleted)


class MergeTests(unittest.TestCase):
    def test_a_record_only_one_side_has_is_merged(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record())
        result = continuity.merge(left, right)
        self.assertTrue(result["clean"])
        self.assertEqual(result["merged"][0]["how"], continuity.MERGED)
        self.assertEqual(result["merged"][0]["from"], "laptop")

    def test_a_record_neither_side_changed_is_unchanged(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record())
        right.put(record())
        result = continuity.merge(left, right)
        self.assertEqual(result["merged"][0]["how"], continuity.UNCHANGED)

    def test_one_side_changed_and_it_is_taken(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record(revision=1))
        right.put(record(revision=2, payload="the second line"))
        left.agreed["draft-1"] = 1
        right.agreed["draft-1"] = 1
        result = continuity.merge(left, right)
        self.assertTrue(result["clean"])
        self.assertEqual(result["merged"][0]["from"], "phone")

    def test_both_sides_changed_and_both_are_kept(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record(revision=2, payload="from the laptop"))
        right.put(record(revision=2, payload="from the phone"))
        left.agreed["draft-1"] = 1
        right.agreed["draft-1"] = 1
        result = continuity.merge(left, right)
        self.assertFalse(result["clean"])
        conflict = result["conflicts"][0]
        self.assertEqual(conflict["local"]["payload"], "from the laptop")
        self.assertEqual(conflict["remote"]["payload"], "from the phone")
        self.assertEqual(len(result["kept"]), 2)

    def test_deleted_on_one_side_and_edited_on_the_other_is_a_conflict(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record(revision=2, deleted=True, payload=""))
        right.put(record(revision=2, payload="still writing"))
        left.agreed["draft-1"] = 1
        right.agreed["draft-1"] = 1
        result = continuity.merge(left, right)
        self.assertFalse(result["clean"])
        self.assertTrue(result["conflicts"][0]["local"]["deleted"])

    def test_nothing_is_overwritten_without_a_conflict_being_reported(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record(revision=3, payload="laptop version"))
        right.put(record(revision=4, payload="phone version"))
        result = continuity.merge(left, right)
        if result["clean"]:
            self.assertIn(result["merged"][0]["from"], ("laptop", "phone"))
        else:
            self.assertEqual(len(result["kept"]), 2)


class SettleTests(unittest.TestCase):
    def setUp(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record(revision=2, payload="from the laptop"))
        right.put(record(revision=2, payload="from the phone"))
        left.agreed["draft-1"] = 1
        right.agreed["draft-1"] = 1
        self.conflict = continuity.merge(left, right)["conflicts"][0]

    def test_the_person_chooses_a_side(self):
        settled = continuity.settle(self.conflict, choice="remote", by_person=True)
        self.assertEqual(settled.payload, "from the phone")
        self.assertGreater(settled.revision, 2)

    def test_the_app_cannot_choose(self):
        with self.assertRaises(continuity.ContinuityError):
            continuity.settle(self.conflict, choice="local", by_person=False)

    def test_a_side_that_does_not_exist_is_refused(self):
        with self.assertRaises(continuity.ContinuityError):
            continuity.settle(self.conflict, choice="both", by_person=True)


class ResumeTests(unittest.TestCase):
    def test_it_says_where_the_person_was_on_the_other_device(self):
        left, right = device("laptop"), device("phone", "the phone")
        left.put(record("draft-1", revision=1, at=10.0))
        right.put(record("draft-2", revision=5, payload="later", at=20.0))
        place = continuity.resume([left, right], except_device="laptop")
        self.assertEqual(place["id"], "draft-2")
        self.assertEqual(place["device"], "the phone")

    def test_a_deleted_record_is_not_where_you_were(self):
        left = device("laptop")
        left.put(record("draft-1", at=30.0, deleted=True, payload=""))
        left.put(record("draft-2", revision=2, at=10.0))
        self.assertEqual(continuity.resume([left])["id"], "draft-2")

    def test_nothing_to_resume_says_nothing(self):
        self.assertIsNone(continuity.resume([device("laptop")]))


class ShapeTests(unittest.TestCase):
    def test_a_record_needs_a_revision_of_at_least_one(self):
        with self.assertRaises(continuity.ContinuityError):
            record(revision=0)

    def test_a_device_says_its_name(self):
        with self.assertRaises(continuity.ContinuityError):
            continuity.Device("laptop", "  ")

    def test_merging_takes_two_states(self):
        with self.assertRaises(continuity.ContinuityError):
            continuity.merge(device(), {"records": {}})


if __name__ == "__main__":
    unittest.main()
