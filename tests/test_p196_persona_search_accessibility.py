"""P196: saved Persona search results announce accurate visible counts."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DIALOG = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "PersonaLibraryDialog"
)


def method(name):
    return next(
        node for node in DIALOG.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PersonaSearchAccessibilityTests(unittest.TestCase):
    def _run_helper(self, names, hidden, query):
        helper = method("_refresh_persona_filter_accessibility")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class Item:
            def __init__(self, name, is_hidden):
                self.name, self.hidden = name, is_hidden

            def isHidden(self):
                return self.hidden

        class List:
            def __init__(self):
                self.items = [Item(name, hidden[i]) for i, name in enumerate(names)]
                self.description = ""

            def count(self):
                return len(self.items)

            def item(self, index):
                return self.items[index]

            def setAccessibleDescription(self, value):
                self.description = value

        class Search:
            def text(self):
                return query

        namespace = {}
        exec(compile(module, "overlays.py", "exec"), namespace)
        dialog = type("Dialog", (), {})()
        dialog.persona_list = List()
        dialog.search_input = Search()
        namespace["_refresh_persona_filter_accessibility"](dialog)
        return dialog.persona_list.description

    def test_filtered_search_reports_visible_and_total_counts(self):
        description = self._run_helper(
            ["ALFRED", "EDITH", "JARVIS"], [True, False, True], "edith"
        )
        self.assertIn("1 of 3 saved Personas", description)
        self.assertIn("edith", description)

    def test_unfiltered_list_reports_total_count(self):
        description = self._run_helper(
            ["ALFRED", "EDITH"], [False, False], ""
        )
        self.assertIn("2 saved Personas are available", description)

    def test_empty_library_has_actionable_accessible_description(self):
        description = self._run_helper([], [], "")
        self.assertIn("No saved Personas are available", description)
        self.assertIn("Create a new Persona", description)
        self.assertIn("import a built-in preset", description)

    def test_filter_updates_accessible_count_after_hiding_nonmatches(self):
        source = ast.unparse(method("_filter_personas"))
        self.assertIn("item.setHidden", source)
        self.assertIn("_refresh_persona_filter_accessibility()", source)
        self.assertLess(source.index("item.setHidden"),
                        source.index("_refresh_persona_filter_accessibility"))

    def test_initial_list_refresh_publishes_search_result_summary(self):
        source = ast.unparse(method("_refresh_list"))
        self.assertIn("_refresh_persona_filter_accessibility()", source)
        self.assertGreater(source.index("_refresh_persona_filter_accessibility"),
                           source.index("self.persona_list.setCurrentRow(0)"))

    def test_search_summary_does_not_read_or_expose_persona_instructions(self):
        helper = ast.unparse(method("_refresh_persona_filter_accessibility"))
        self.assertNotIn("instructions", helper)
        self.assertNotIn("persona.", helper)


if __name__ == "__main__":
    unittest.main()
