"""Project workspaces: one folder and one set of records per project, and no bleeding.

The matrix asks for an independent workspace per project. What matters is the separation
and the keeping:

- a project gets its own folder, and a folder that would overlap another is refused;
- a file is only ever added inside its own project's folder, and a crafted path is refused;
- closing a project moves its folder into old/ and keeps the record, so nothing is lost;
- a closed project cannot be added to until it is opened again, and still lists its files;
- two projects never see each other's files or conversations.
"""
import tempfile
import unittest
from pathlib import Path

from core import project_workspace as ws


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.books = ws.Workspaces(Path(self.temp.name))

    def test_a_project_gets_a_folder_of_its_own(self):
        project = self.books.create("batman", "Batman")
        self.assertTrue(Path(project.root).is_dir())
        self.assertEqual([item.id for item in self.books.projects()], ["batman"])

    def test_two_projects_with_the_same_id_are_refused(self):
        self.books.create("batman", "Batman")
        with self.assertRaises(ws.ProjectError):
            self.books.create("batman", "Another one")

    def test_a_project_id_that_is_not_a_slug_is_refused(self):
        with self.assertRaises(ws.ProjectError):
            self.books.create("../escape", "Bad")

    def test_a_project_with_no_name_is_refused(self):
        with self.assertRaises(ws.ProjectError):
            self.books.create("batman", "   ")

    def test_a_folder_that_would_overlap_another_project_is_refused(self):
        self.books.create("batman", "Batman")
        # A registry whose root is inside another project's folder is refused on create.
        body = self.books._read()
        body["projects"]["batman"]["root"] = str(self.books.base / "projects")
        self.books._write(body)
        with self.assertRaises(ws.ProjectError) as caught:
            self.books.create("robin", "Robin")
        self.assertIn("share a folder", str(caught.exception))


class FileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.books = ws.Workspaces(Path(self.temp.name))
        self.books.create("batman", "Batman")
        self.books.create("robin", "Robin")

    def test_a_file_is_written_inside_its_own_project(self):
        path = self.books.add_file("batman", "notes/today.md", "hello")
        self.assertTrue(path.is_file())
        self.assertEqual(self.books.files("batman"), ["notes/today.md"])
        self.assertEqual(self.books.files("robin"), [])

    def test_a_path_that_climbs_out_of_the_project_is_refused(self):
        with self.assertRaises(ws.ProjectError):
            self.books.add_file("batman", "../robin/secret.md", "no")
        self.assertEqual(self.books.files("robin"), [])

    def test_an_absolute_path_is_not_a_way_in(self):
        with self.assertRaises(ws.ProjectError):
            self.books.add_file("batman", "/etc/passwd", "no")

    def test_conversations_and_tasks_belong_to_the_project_that_has_them(self):
        self.books.add_conversation("batman", "conv-1")
        self.books.add_task("batman", "task-1")
        self.assertEqual(self.books.get("batman").conversations, ["conv-1"])
        self.assertEqual(self.books.get("batman").tasks, ["task-1"])
        self.assertEqual(self.books.get("robin").conversations, [])

    def test_adding_the_same_conversation_twice_keeps_one_entry(self):
        self.books.add_conversation("batman", "conv-1")
        self.books.add_conversation("batman", "conv-1")
        self.assertEqual(self.books.get("batman").conversations, ["conv-1"])


class ClosingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.books = ws.Workspaces(Path(self.temp.name))
        self.books.create("batman", "Batman")
        self.books.add_file("batman", "notes.md", "keep me")

    def test_closing_moves_the_folder_into_old_and_keeps_the_files(self):
        closed = self.books.archive("batman")
        self.assertTrue(closed.archived)
        self.assertEqual(Path(closed.root).parent.name, ws.OLD_DIR_NAME)
        self.assertTrue((Path(closed.root) / "notes.md").is_file())
        self.assertEqual(self.books.files("batman"), ["notes.md"])

    def test_a_closed_project_is_not_in_the_open_list_but_is_still_there(self):
        self.books.archive("batman")
        self.assertEqual(self.books.projects(), [])
        self.assertEqual([item.id for item in self.books.projects(include_archived=True)],
                         ["batman"])

    def test_a_closed_project_cannot_be_added_to_until_it_is_opened(self):
        self.books.archive("batman")
        with self.assertRaises(ws.ProjectError) as caught:
            self.books.add_file("batman", "more.md", "no")
        self.assertIn("closed", str(caught.exception))
        self.books.reopen("batman")
        self.books.add_file("batman", "more.md", "yes")
        self.assertEqual(self.books.files("batman"), ["more.md", "notes.md"])

    def test_closing_twice_does_not_move_anything_again(self):
        first = self.books.archive("batman")
        second = self.books.archive("batman")
        self.assertEqual(first.root, second.root)


if __name__ == "__main__":
    unittest.main()
