from pathlib import Path
import unittest


class AvatarCreatorPackTests(unittest.TestCase):
    def test_upstream_is_pinned_and_license_scope_is_explicit(self):
        lock = Path(__file__).resolve().parents[1] / "avatar_creator" / "UPSTREAM.lock"
        text = lock.read_text(encoding="utf-8")
        self.assertIn("repository: ffunch/vrm-avatar-maker", text)
        self.assertIn("commit: 1435345c66da752e0e7a3b6cbae2c09bb1766c98", text)
        self.assertIn("code_license: MIT", text)
        self.assertIn("avatar_asset_license: CC0", text)

    def test_license_document_preserves_vendor_notices_and_local_privacy(self):
        doc = Path(__file__).resolve().parents[1] / "AVATAR_CREATOR_LICENSES.md"
        text = doc.read_text(encoding="utf-8")
        self.assertIn("MIT License", text)
        self.assertIn("CC0", text)
        self.assertIn("web/vendor/", text)
        self.assertIn("not part of the base BATMAN installer", text)

    def test_pack_workflow_uses_the_pinned_commit_and_preserves_licenses(self):
        workflow = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "batman-avatar-creator-pack.yml"
        text = workflow.read_text(encoding="utf-8")
        self.assertIn("avatar_creator/UPSTREAM.lock", text)
        self.assertIn("web/editor/index.html", text)
        self.assertIn("web/assets/index.json", text)
        self.assertIn("ASSETS.md", text)
        self.assertIn("softprops/action-gh-release", text)


if __name__ == "__main__":
    unittest.main()
