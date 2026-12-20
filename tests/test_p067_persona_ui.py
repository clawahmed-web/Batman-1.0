from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PersonaEditorContractTests(unittest.TestCase):
    def test_customize_overlay_collects_persona_with_six_field_signal(self):
        source = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        self.assertIn("saved = pyqtSignal(str, str, str, str, str, str)", source)
        self.assertIn("self._persona_input = QTextEdit(persona)", source)
        self.assertIn("persona = self._persona_input.toPlainText().strip()", source)
        self.assertIn("persona, self.selected_persona_id", source)
        self.assertIn("def persona_reference(self)", source)

    def test_main_window_passes_and_persists_active_profile_persona(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("resolve_profile_persona(runtime_profile()),", source)
        self.assertIn("persona_ref=runtime_profile().persona_ref,", source)
        self.assertIn('new_persona = " ".join(persona.split()) or current_profile.persona', source)
        self.assertIn("persona=new_persona,", source)
        self.assertIn("persona_ref=persona_ref,", source)
        self.assertIn("or persona_ref != current_profile.persona_ref", source)
        self.assertIn("Assistant profile saved; restart BATMAN to apply", source)

    def test_profile_editor_remains_restart_scoped(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("process identity/persona is intentionally frozen until restart", source)
        self.assertIn("profile_changed", source)


if __name__ == "__main__":
    unittest.main()
