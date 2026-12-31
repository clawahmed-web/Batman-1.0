"""When two settings or two instructions disagree, the app says so instead of picking quietly.

What is held here:

- only the recorded order settles a disagreement without asking (person, then device, then agent,
  then default), and a newer word from the same source beats an older one;
- everything else comes back as a conflict with both sides named, and no value - a caller cannot
  accidentally use a value that was never chosen;
- the person settles it, and their pick is recorded as theirs;
- two instructions that say the opposite thing are named as a pair, not resolved.
"""
import unittest

from core import conflict_manager as conflicts


def setting(key="model", value="local", source=conflicts.PERSON, at=10.0):
    return conflicts.Setting(key=key, value=value, source=source, at=at)


class ResolveTests(unittest.TestCase):
    def test_a_key_nobody_set_has_no_value(self):
        answer = conflicts.Manager().resolve("model")
        self.assertIsNone(answer["value"])
        self.assertFalse(answer["needs_person"])

    def test_everyone_agrees(self):
        manager = conflicts.Manager()
        manager.set(setting(value="local", source=conflicts.PERSON))
        manager.set(setting(value="local", source=conflicts.DEVICE))
        answer = manager.resolve("model")
        self.assertEqual(answer["value"], "local")
        self.assertFalse(answer["needs_person"])

    def test_the_person_beats_the_device_when_the_person_spoke_last(self):
        manager = conflicts.Manager()
        manager.set(setting(value="cloud", source=conflicts.DEVICE, at=10.0))
        manager.set(setting(value="local", source=conflicts.PERSON, at=20.0))
        answer = manager.resolve("model")
        self.assertEqual(answer["value"], "local")
        self.assertFalse(answer["needs_person"])

    def test_a_device_that_changes_it_after_the_person_is_a_conflict(self):
        manager = conflicts.Manager()
        manager.set(setting(value="local", source=conflicts.PERSON, at=10.0))
        manager.set(setting(value="cloud", source=conflicts.DEVICE, at=20.0))
        answer = manager.resolve("model")
        self.assertTrue(answer["needs_person"])
        self.assertIsNone(answer["value"])
        self.assertIn("device", answer["conflict"].describe())

    def test_the_device_beats_an_agent_when_it_spoke_last(self):
        manager = conflicts.Manager()
        manager.set(setting(value="cloud", source=conflicts.AGENT, at=10.0))
        manager.set(setting(value="local", source=conflicts.DEVICE, at=20.0))
        self.assertEqual(manager.resolve("model")["value"], "local")

    def test_an_agent_beats_a_default_when_it_spoke_last(self):
        manager = conflicts.Manager()
        manager.set(setting(value="local", source=conflicts.DEFAULT, at=10.0))
        manager.set(setting(value="cloud", source=conflicts.AGENT, at=20.0))
        self.assertEqual(manager.resolve("model")["value"], "cloud")

    def test_the_newest_word_from_the_same_source_is_taken(self):
        manager = conflicts.Manager()
        manager.set(setting(value="local", at=10.0))
        manager.set(setting(value="cloud", at=20.0))
        answer = manager.resolve("model")
        self.assertEqual(answer["value"], "cloud")
        self.assertIn("newest", answer["why"])

    def test_the_person_speaking_last_settles_a_three_way_disagreement(self):
        manager = conflicts.Manager()
        manager.set(setting(value="cloud", at=10.0))
        manager.set(setting(value="hybrid", source=conflicts.DEVICE, at=20.0))
        manager.set(setting(value="local", at=30.0))
        answer = manager.resolve("model")
        self.assertFalse(answer["needs_person"])
        self.assertEqual(answer["value"], "local")

    def test_a_conflict_carries_both_sides_and_no_value(self):
        manager = conflicts.Manager()
        manager.set(setting(value="local", source=conflicts.PERSON, at=10.0))
        manager.set(setting(value="cloud", source=conflicts.DEVICE, at=20.0))
        answer = manager.resolve("model")
        self.assertIsNone(answer["value"])
        self.assertEqual(len(answer["conflict"].values), 2)

    def test_two_people_statements_are_settled_by_the_newest(self):
        manager = conflicts.Manager()
        manager.settings.append(conflicts.Setting("model", "local", "person", 10.0))
        manager.settings.append(conflicts.Setting("model", "cloud", "person", 5.0))
        self.assertEqual(manager.resolve("model")["value"], "local")

    def test_conflicts_lists_the_keys_that_need_a_person(self):
        manager = conflicts.Manager()
        manager.settings.append(conflicts.Setting("theme", "dark", "person", 1.0))
        manager.settings.append(conflicts.Setting("theme", "light", "device", 2.0))
        manager.settings.append(conflicts.Setting("model", "local", "person", 5.0))
        found = manager.conflicts()
        self.assertEqual([conflict.key for conflict in found], ["theme"])

    def test_a_setting_from_nowhere_is_refused(self):
        with self.assertRaises(conflicts.ConflictError):
            setting(source="the wind")

    def test_a_setting_needs_a_key(self):
        with self.assertRaises(conflicts.ConflictError):
            setting(key="  ")


class SettleTests(unittest.TestCase):
    def setUp(self):
        self.manager = conflicts.Manager()
        self.manager.settings.append(conflicts.Setting("model", "local", "person", 1.0))
        self.manager.settings.append(conflicts.Setting("model", "cloud", "person", 2.0))
        # two people statements where the newer one wins: build a real conflict by hand
        self.conflict = conflicts.Conflict(
            key="model",
            values=(conflicts.Setting("model", "local", "person", 1.0),
                    conflicts.Setting("model", "cloud", "device", 2.0)),
            why="the person and the device disagree and nobody has settled it")

    def test_the_person_settles_it_and_the_pick_is_recorded_as_theirs(self):
        settled = self.manager.settle(self.conflict, choose="device", by_person=True)
        self.assertEqual(settled.value, "cloud")
        self.assertEqual(settled.source, conflicts.PERSON)
        self.assertEqual(self.manager.resolve("model")["value"], "cloud")

    def test_the_app_cannot_settle_it(self):
        with self.assertRaises(conflicts.ConflictError):
            self.manager.settle(self.conflict, choose="device", by_person=False)

    def test_a_side_that_is_not_there_is_refused(self):
        with self.assertRaises(conflicts.ConflictError):
            self.manager.settle(self.conflict, choose="agent", by_person=True)

    def test_a_conflict_reads_as_a_sentence(self):
        said = self.conflict.describe()
        self.assertIn("local", said)
        self.assertIn("cloud", said)
        self.assertIn("model", said)


class InstructionTests(unittest.TestCase):
    def test_two_opposite_instructions_are_named_as_a_pair(self):
        pairs = conflicts.instructions_conflict(["always use the local model",
                                                 "never use the local model"])
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0][0], "always use the local model")

    def test_the_same_instruction_twice_is_not_a_conflict(self):
        self.assertEqual(conflicts.instructions_conflict(["send it at seven", "send it at seven"]),
                         [])

    def test_two_unrelated_instructions_are_not_a_conflict(self):
        self.assertEqual(conflicts.instructions_conflict(["send it at seven", "call the office"]),
                         [])

    def test_an_arabic_pair_is_caught_too(self):
        pairs = conflicts.instructions_conflict(["ابعت التقرير بكرة", "متبعتش التقرير بكرة"])
        self.assertEqual(len(pairs), 1)


if __name__ == "__main__":
    unittest.main()
