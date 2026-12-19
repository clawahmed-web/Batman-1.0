from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class PersonaEditorContractTests(unittest.TestCase):
    def test_customize_overlay_collects_persona_with_five_field_signal(self):
        source = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
        self.assertIn("saved = pyqtSignal(str, str, str, str, str)", source)
        self.assertIn("self._persona_input = QTextEdit(persona)", source)
        self.assertIn("persona = self._persona_input.toPlainText().strip()", source)
        self.assertIn("name, user, self._sel_color or DEFAULT_UI_COLOR, self._sel_voice, persona", source)

    def test_main_window_passes_and_persists_active_profile_persona(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("runtime_profile().persona,", source)
        self.assertIn('new_persona = " ".join(persona.split()) or current_profile.persona', source)
        self.assertIn("persona=new_persona,", source)
        self.assertIn("Assistant profile saved; restart BATMAN to apply", source)

    def test_profile_editor_remains_restart_scoped(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("process identity/persona is intentionally frozen until restart", source)
        self.assertIn("profile_changed", source)


if __name__ == "__main__":
    unittest.main()
