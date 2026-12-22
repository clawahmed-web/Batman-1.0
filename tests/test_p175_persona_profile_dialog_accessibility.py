"""P175: Persona Library and Create Profile dialogs expose accessible controls."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def dialog(name):
    return next(
        node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name == name
    )


def class_source(name):
    return ast.unparse(dialog(name))


class PersonaProfileDialogAccessibilityTests(unittest.TestCase):
    def test_persona_library_identity_and_search_controls_are_named(self):
        source = class_source("PersonaLibraryDialog")
        for label in (
            "Persona library", "Search saved Personas", "Choose built-in Persona preset",
            "Copy built-in Persona to library", "Saved Personas",
            "Persona name", "Persona description", "Persona behavior instructions",
            "Persona library status",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("Filter the saved Persona list by name", source)

    def test_persona_library_actions_describe_effect_and_scope(self):
        source = class_source("PersonaLibraryDialog")
        for label in (
            "Create new Persona", "Save Persona", "Delete saved Persona",
            "Detach linked assistants", "Use selected Persona", "Close Persona library",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("linked assistant instruction copies are preserved", source)
        self.assertIn("selected saved Persona to the assistant profile editor", source)

    def test_create_profile_fields_and_actions_are_named(self):
        source = class_source("CreateProfileDialog")
        for label in (
            "Create assistant profile", "Stable assistant profile ID",
            "Assistant display name", "Assistant Persona preset",
            "Assistant Persona instructions", "Assistant Persona source status",
            "Open saved Persona library", "Cancel assistant profile creation",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("The text remains editable", source)
        self.assertIn("Create the assistant profile using the entered stable ID", source)

    def test_persona_and_avatar_identity_are_explicitly_separate(self):
        source = class_source("PersonaLibraryDialog")
        self.assertIn("They do not change an assistant's avatar, voice, identity or memory", source)
        profile_source = class_source("CreateProfileDialog")
        self.assertIn("separate identity, persona and memory", profile_source)


if __name__ == "__main__":
    unittest.main()
