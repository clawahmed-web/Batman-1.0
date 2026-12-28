import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WINDOW = ROOT / "app/gui/window.py"

class ResponsiveBatmanHeaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WINDOW.read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_resize_event_recalculates_header_density(self):
        self.assertIn("self._apply_header_density()", self.source)
        resize = self.source.split("def resizeEvent(self, event):", 1)[1].split("def _update_metrics", 1)[0]
        self.assertIn("self._apply_header_density()", resize)

    def test_compact_mode_preserves_all_primary_actions(self):
        self.assertIn('self._tasks_button = agents_btn', self.source)
        self.assertIn('self._permission_button = permission_btn', self.source)
        self.assertIn('self._tasks_button.setText("TASKS" if compact else "ASSISTANT TASKS")', self.source)
        self.assertIn('self._permission_button.setText("ACCESS" if compact else "PERMISSIONS")', self.source)

    def test_compact_header_reduces_width_without_removing_profile_controls(self):
        self.assertIn("compact = width < 1040", self.source)
        self.assertIn("tight = width < 900", self.source)
        self.assertIn("self._profile_selector.setMaximumWidth(118 if tight else (140 if compact else 160))", self.source)
        self.assertIn("self._state_chip.setFixedSize(156 if tight else (184 if compact else 220)", self.source)
        self.assertIn("self._date_lbl.setVisible(not tight)", self.source)
        self.assertIn('self._profile_selector.setObjectName("batmanProfileSelector")', self.source)

    def test_pending_profile_notice_is_refreshed_after_selection(self):
        self.assertIn("self._profile_pending.setText(\"RESTART TO APPLY\" if pending else \"\")", self.source)
        self.assertIn("self._profile_apply_btn.setEnabled(True)", self.source)
        self.assertIn("self._apply_header_density()", self.source)

if __name__ == "__main__":
    unittest.main()
