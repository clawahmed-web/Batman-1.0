"""P185: custom-painted HUD widgets expose their values to assistive technology."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "widgets.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def widget(name):
    return next(
        node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name == name
    )


def method(cls, name):
    return next(
        node for node in widget(cls).body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PaintedWidgetAccessibilityTests(unittest.TestCase):
    def test_metric_bar_and_ring_gauge_publish_live_values(self):
        for cls, method_name in (("MetricBar", "set_value"), ("RingGauge", "set_value")):
            with self.subTest(widget=cls):
                init = ast.unparse(method(cls, "__init__"))
                update = ast.unparse(method(cls, method_name))
                self.assertIn("setAccessibleName", init)
                self.assertIn("setAccessibleDescription", init)
                self.assertIn("setAccessibleDescription", update)
                self.assertIn("self._value" if cls == "MetricBar" else "self._v", update)

    def test_state_chip_and_data_rows_expose_dynamic_text(self):
        for cls, method_name in (("StateChip", "set_state"), ("DataRow", "set_value")):
            with self.subTest(widget=cls):
                self.assertIn("setAccessibleName", ast.unparse(method(cls, "__init__")))
                self.assertIn("setAccessibleDescription", ast.unparse(method(cls, method_name)))

    def test_status_strip_refreshes_spoken_summary_only_on_data_updates(self):
        source = ast.unparse(widget("StatusStrip"))
        self.assertIn("_refresh_accessible_status", source)
        self.assertIn("accessibleDescription()", source)
        self.assertIn("setAccessibleDescription", source)
        self.assertIn("self._items", source)
        self.assertIn("self._right", source)

    def test_log_and_sparkline_have_non_visual_descriptions(self):
        self.assertIn("Conversation and activity transcript", ast.unparse(widget("LogWidget")))
        self.assertIn("Read-only chronological transcript", ast.unparse(widget("LogWidget")))
        spark = ast.unparse(widget("Sparkline"))
        self.assertIn("Performance trend chart", spark)
        self.assertIn("rolling graph of recent performance samples", spark)


if __name__ == "__main__":
    unittest.main()
