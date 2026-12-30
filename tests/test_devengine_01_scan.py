"""Self-development engine: what it finds, and the branch it refuses to work on.

The matrix asks for an engine that analyses the code and prepares small patches that
never land on main. This piece reads a tree and reports facts with paths, and refuses to
plan anything for main - the two things that are safe to build first.

- a module with no test file that names it is reported;
- a module the build does not package is reported;
- a file over the limit and a leftover marker are reported;
- the same tree gives the same report twice, sorted;
- a patch must name a branch, and main or master is refused;
- a patch that touches no file is not a patch.
"""
import tempfile
import unittest
from pathlib import Path

from core import dev_engine as engine


def make_tree(root: Path, modules, tests, packaged=None):
    core = root / "app" / "core"
    core.mkdir(parents=True)
    (core / "__init__.py").write_text("", encoding="utf-8")
    for name, body in modules.items():
        (core / name).write_text(body, encoding="utf-8")
    test_dir = root / "tests"
    test_dir.mkdir()
    for name, body in tests.items():
        (test_dir / name).write_text(body, encoding="utf-8")
    build = root / "alpha"
    build.mkdir()
    listed = ", ".join(f"'{path}'" for path in (packaged or []))
    (build / "build_alpha.py").write_text("EXTRA = (\n" + listed + "\n)\n", encoding="utf-8")


class ScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_a_module_with_no_test_that_names_it_is_reported(self):
        make_tree(self.root, {"lonely.py": "X = 1\n"}, {"test_other.py": "from core import other\n"})
        report = engine.scan(self.root)
        kinds = [defect["kind"] for defect in report["defects"]]
        self.assertIn("module_without_tests", kinds)

    def test_a_module_the_build_does_not_package_is_reported(self):
        make_tree(self.root, {"lonely.py": "X = 1\n"},
                  {"test_lonely.py": "from core import lonely\n"},
                  packaged=["app/core/other.py"])
        report = engine.scan(self.root)
        self.assertIn("module_not_packaged", [d["kind"] for d in report["defects"]])

    def test_a_leftover_marker_is_reported(self):
        make_tree(self.root, {"rough.py": "X = 1  # TODO tidy this\n"},
                  {"test_rough.py": "from core import rough\n"})
        report = engine.scan(self.root)
        self.assertIn("todo_marker", [d["kind"] for d in report["defects"]])

    def test_an_oversized_file_is_reported(self):
        make_tree(self.root, {"huge.py": "X = 1\n" * (engine.MAX_LINES + 5)},
                  {"test_huge.py": "from core import huge\n"})
        report = engine.scan(self.root)
        self.assertIn("oversized_file", [d["kind"] for d in report["defects"]])

    def test_a_clean_module_is_not_reported(self):
        make_tree(self.root, {"neat.py": "X = 1\n"},
                  {"test_neat.py": "from core import neat\n"},
                  packaged=["app/core/neat.py"])
        report = engine.scan(self.root)
        self.assertEqual(report["defects"], [])
        self.assertEqual(engine.summary(report), "1 modules, nothing found")

    def test_the_same_tree_gives_the_same_report_twice(self):
        make_tree(self.root, {"a.py": "X = 1\n", "b.py": "Y = 2  # FIXME\n"},
                  {"test_a.py": "from core import a\n"})
        self.assertEqual(engine.scan(self.root), engine.scan(self.root))

    def test_the_summary_counts_the_kinds(self):
        make_tree(self.root, {"a.py": "X = 1\n", "b.py": "Y = 2\n"},
                  {"test_a.py": "from core import a\n"})
        text = engine.summary(engine.scan(self.root))
        self.assertIn("to look at", text)

    def test_a_tree_with_no_core_folder_is_refused(self):
        with self.assertRaises(engine.EngineError):
            engine.scan(self.root)


class PatchTests(unittest.TestCase):
    def test_a_patch_has_to_name_a_branch(self):
        with self.assertRaises(engine.EngineError) as caught:
            engine.plan_patch("tidy a module", "", ["app/core/a.py"])
        self.assertIn("which branch", str(caught.exception))

    def test_the_engine_never_plans_work_on_main(self):
        for branch in ("main", "master", "MAIN"):
            with self.assertRaises(engine.EngineError) as caught:
                engine.plan_patch("tidy a module", branch, ["app/core/a.py"])
            self.assertIn("never plans", str(caught.exception))

    def test_a_patch_names_the_tests_that_have_to_pass(self):
        patch = engine.plan_patch("tidy the queue", "fix/queue", ["app/core/offline_queue.py"])
        self.assertEqual(patch.tests, ["offline_queue"])
        self.assertEqual(patch.branch, "fix/queue")

    def test_a_patch_that_touches_no_file_is_not_a_patch(self):
        with self.assertRaises(engine.EngineError):
            engine.plan_patch("nothing", "fix/empty", [])

    def test_a_patch_needs_a_title(self):
        with self.assertRaises(engine.EngineError):
            engine.plan_patch("  ", "fix/x", ["app/core/a.py"])

    def test_a_branch_name_that_is_not_a_branch_is_refused(self):
        with self.assertRaises(engine.EngineError):
            engine.plan_patch("tidy", "a branch with spaces", ["app/core/a.py"])


if __name__ == "__main__":
    unittest.main()
