"""More than one person on the machine, and nothing of one showing up in the other.

The wall is what is tested, not the switch: a path that belongs to someone else is refused even
when it is named correctly, working as one person leaves the other's folder byte for byte the
same, and removing a person keeps their folder in old/.
"""
import tempfile
import unittest
from pathlib import Path

from core import multi_user as people


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "users"
        self.store = people.Users(self.root)
        self.store.add(people.User("ahmed", "Ahmed"))
        self.store.add(people.User("mona", "Mona"))


class AddingTests(Base):
    def test_two_people_are_here_with_their_names(self):
        self.assertEqual([user.name for user in self.store.list()], ["Ahmed", "Mona"])

    def test_the_same_person_is_not_added_twice(self):
        with self.assertRaises(people.UserError):
            self.store.add(people.User("ahmed", "Someone else"))

    def test_a_user_id_that_is_not_an_id_is_refused(self):
        with self.assertRaises(people.UserError):
            people.User("../escape", "Bad")

    def test_a_user_without_a_name_is_refused(self):
        with self.assertRaises(people.UserError):
            people.User("someone", "  ")

    def test_the_people_come_back_after_a_restart(self):
        again = people.Users(self.root)
        self.assertEqual([user.name for user in again.list()], ["Ahmed", "Mona"])


class WallTests(Base):
    def test_a_file_goes_under_its_own_person(self):
        path = self.store.path_for("ahmed", "sessions", "one.json")
        self.assertIn("ahmed", str(path))

    def test_a_file_name_that_is_a_path_is_refused(self):
        with self.assertRaises(people.UserError):
            self.store.path_for("ahmed", "sessions", "../mona/one.json")

    def test_a_file_that_belongs_to_someone_else_is_refused(self):
        mine = self.store.path_for("ahmed", "sessions", "one.json")
        with self.assertRaises(people.UserError):
            self.store.assert_owner("mona", mine)

    def test_my_own_file_is_allowed(self):
        mine = self.store.path_for("ahmed", "sessions", "one.json")
        self.assertEqual(self.store.assert_owner("ahmed", mine), mine)

    def test_working_as_one_person_leaves_the_other_untouched(self):
        other = self.store.path_for("mona", "notes", "one.txt")
        other.write_text("her notes", encoding="utf-8")
        before = self.store.digest("mona")
        mine = self.store.path_for("ahmed", "notes", "one.txt")
        mine.write_text("his notes", encoding="utf-8")
        self.assertEqual(self.store.digest("mona"), before)

    def test_a_person_who_is_not_here_cannot_be_reached(self):
        with self.assertRaises(people.UserError):
            self.store.path_for("nobody", "notes")


class SwitchingTests(Base):
    def test_the_person_switches(self):
        self.assertIsNone(self.store.current())
        self.assertEqual(self.store.switch("mona", by_person=True).name, "Mona")
        self.assertEqual(self.store.current().id, "mona")

    def test_the_app_cannot_switch_for_the_person(self):
        with self.assertRaises(people.UserError):
            self.store.switch("mona", by_person=False)

    def test_switching_to_someone_who_is_not_here_is_refused(self):
        with self.assertRaises(people.UserError):
            self.store.switch("nobody", by_person=True)


class RemovingTests(Base):
    def test_removing_a_person_keeps_their_folder_in_old(self):
        path = self.store.path_for("mona", "notes", "one.txt")
        path.write_text("her notes", encoding="utf-8")
        kept = self.store.remove("mona")
        self.assertTrue((kept / "notes" / "one.txt").is_file())
        self.assertEqual([user.id for user in self.store.list()], ["ahmed"])
        self.assertIn("old", str(kept))

    def test_removing_the_current_person_clears_the_marker(self):
        self.store.switch("mona", by_person=True)
        self.store.remove("mona")
        self.assertIsNone(self.store.current())

    def test_removing_a_person_who_is_not_here_is_refused(self):
        with self.assertRaises(people.UserError):
            self.store.remove("nobody")


if __name__ == "__main__":
    unittest.main()
