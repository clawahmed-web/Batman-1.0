"""Security Center: every tool declares what it may touch, and undeclared is refused.

The matrix asks for least privilege per assistant, tool and device. Until now every
tool in app/actions ran with the app's whole authority and nothing said which one
needed what, so a tool that reads a file could also delete one.

- every tool in app/actions is declared, and every declaration names a tool that
  really exists - a stale entry is as bad as a missing one;
- the modules in app/actions with no TOOL are helpers, and the list of them is exact;
- a capability outside the vocabulary is refused;
- an undeclared tool is refused, never allowed by default;
- deleting, running commands and sending messages always need approval;
- allows() says exactly what is missing from what the caller holds.
"""
import ast
import unittest
from pathlib import Path

from core import capabilities as caps

ACTIONS = Path(__file__).resolve().parent.parent / "app" / "actions"


def tools_in_the_tree() -> tuple[dict, set]:
    """Tool name -> module, and the modules that declare no TOOL, read without importing."""
    found, helpers = {}, set()
    for path in sorted(ACTIONS.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        name = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "TOOL" for t in node.targets):
                if isinstance(node.value, ast.Dict):
                    for key, value in zip(node.value.keys, node.value.values):
                        if (isinstance(key, ast.Constant) and key.value == "name"
                                and isinstance(value, ast.Constant)):
                            name = value.value
        if name:
            found[name] = path.name
        else:
            helpers.add(path.name)
    return found, helpers


class CoverageTests(unittest.TestCase):
    def test_every_tool_in_the_tree_is_declared(self):
        found, _ = tools_in_the_tree()
        self.assertTrue(found, "the scan found no tools at all")
        undeclared = sorted(set(found) - set(caps.TOOLS))
        self.assertEqual(undeclared, [], "these tools run with no declared capabilities: "
                                         + ", ".join(undeclared))

    def test_every_declaration_names_a_tool_that_exists(self):
        found, _ = tools_in_the_tree()
        stale = sorted(set(caps.TOOLS) - set(found))
        self.assertEqual(stale, [], "these declarations point at tools that no longer exist: "
                                    + ", ".join(stale))

    def test_the_helper_list_is_exactly_the_modules_without_a_tool(self):
        _, helpers = tools_in_the_tree()
        self.assertEqual(helpers, set(caps.HELPERS))

    def test_every_declared_capability_is_in_the_vocabulary(self):
        for tool, needs in caps.TOOLS.items():
            with self.subTest(tool=tool):
                self.assertTrue(set(needs) <= caps.CAPABILITIES)


class PolicyTests(unittest.TestCase):
    def test_an_undeclared_tool_is_refused(self):
        with self.assertRaises(caps.CapabilityError) as raised:
            caps.declared("teleport")
        self.assertIn("teleport", str(raised.exception))

    def test_a_typo_in_a_capability_is_refused(self):
        caps.TOOLS["broken_tool"] = frozenset({"reed_files"})
        self.addCleanup(caps.TOOLS.pop, "broken_tool")
        with self.assertRaises(caps.CapabilityError) as raised:
            caps.declared("broken_tool")
        self.assertIn("reed_files", str(raised.exception))

    def test_deleting_running_and_messaging_always_need_approval(self):
        for tool in ("file_controller", "code_helper", "send_message", "routines"):
            with self.subTest(tool=tool):
                self.assertTrue(caps.needs_approval(tool))
        for tool in ("web_search", "open_app", "weather_report"):
            with self.subTest(tool=tool):
                self.assertFalse(caps.needs_approval(tool))

    def test_allows_says_what_is_missing(self):
        verdict = caps.allows("file_controller", granted={caps.READ_FILES})
        self.assertFalse(verdict["allowed"])
        self.assertEqual(verdict["missing"], [caps.DELETE_FILES, caps.WRITE_FILES])
        self.assertTrue(verdict["needs_approval"])
        full = caps.allows("file_controller",
                           granted={caps.READ_FILES, caps.WRITE_FILES, caps.DELETE_FILES})
        self.assertTrue(full["allowed"])
        self.assertEqual(full["missing"], [])

    def test_a_tool_that_needs_nothing_extra_is_allowed_with_nothing(self):
        caps.TOOLS["harmless_tool"] = frozenset()
        self.addCleanup(caps.TOOLS.pop, "harmless_tool")
        self.assertTrue(caps.allows("harmless_tool", granted=set())["allowed"])

    def test_the_report_counts_the_policy(self):
        body = caps.report()
        self.assertEqual(body["tools"], len(caps.TOOLS))
        self.assertIn("file_controller", body["dangerous_tools"])
        self.assertIn("send_message", body["dangerous_tools"])
        self.assertNotIn("web_search", body["dangerous_tools"])


if __name__ == "__main__":
    unittest.main()
