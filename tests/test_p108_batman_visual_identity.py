import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class BatmanVisualIdentityTests(unittest.TestCase):
    def test_header_mark_is_a_batman_shield_not_an_arc_reactor(self):
        source = (ROOT / "app/gui/widgets.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn("class BatmanEmblem(QWidget):", source)
        self.assertIn('self.setObjectName("batmanEmblem")', source)
        self.assertIn("Symmetric bat silhouette", source)
        self.assertIn("shield = QPainterPath()", source)
        self.assertNotIn("for i in range(10)", source)

    def test_desktop_icon_is_generated_as_batman_shield(self):
        source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn("def _build_batman_icon(out_path: Path)", source)
        self.assertIn('"config" / "batman.ico"', source)
        self.assertIn("self._build_batman_icon(ico_path)", source)
        self.assertIn("self.setWindowIcon(QIcon(str(_brand_icon)))", source)
        self.assertIn("QFontDatabase, QIcon, QKeySequence", source)
        self.assertNotIn("_build_jarvis_icon", source)

    def test_desktop_shortcuts_use_product_brand_not_assistant_persona(self):
        source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn('desktop / "BATMAN 1.0.lnk"', source)
        self.assertIn('desktop / "BATMAN 1.0.app"', source)
        self.assertIn('desktop / "BATMAN 1.0.desktop"', source)
        self.assertIn('mac_dir / "BATMAN"', source)
        self.assertIn('<string>com.batman.personal-ai</string>', source)
        self.assertNotIn('J.A.R.V.I.S.lnk', source)
        self.assertNotIn('J.A.R.V.I.S.app', source)
        self.assertIn('self._sub_lbl = QLabel(f"{display}  ·  PERSONAL AI SYSTEM")', source)
        self.assertIn("runtime_profile().display_name", source)

    def test_jarvis_profile_remains_available(self):
        source = (ROOT / "app/core/assistant_profiles.py").read_text(encoding="utf-8")
        self.assertIn("Profile('jarvis', 'JARVIS'", source)

if __name__ == "__main__":
    unittest.main()
