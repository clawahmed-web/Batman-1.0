from pathlib import Path
import unittest


class AvatarCreatorDialogContractTests(unittest.TestCase):
    def test_appearance_panel_opens_avatar_studio(self):
        root = Path(__file__).resolve().parents[1]
        look = (root / "app" / "gui" / "look.py").read_text(encoding="utf-8")
        window = (root / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("avatar_creator_requested", look)
        self.assertIn("AVATAR STUDIO", look)
        self.assertIn("AvatarCreatorDialog", window)
        self.assertIn("_open_avatar_creator", window)

    def test_dialog_supports_install_open_import_and_preview(self):
        path = Path(__file__).resolve().parents[1] / "app" / "gui" / "avatar_creator.py"
        source = path.read_text(encoding="utf-8")
        for label in ("INSTALL CREATOR", "OPEN CREATOR", "IMPORT VRM", "PREVIEW VRM", "REMOVE VRM"):
            self.assertIn(label, source)
        self.assertIn("AvatarModelStore", source)
        self.assertIn("AvatarCreatorInstaller", source)
        self.assertIn("QDesktopServices.openUrl", source)
        self.assertIn("preview_url", source)


if __name__ == "__main__":
    unittest.main()
