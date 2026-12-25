"""Bundled Avatar Studio: the pinned pack ships inside the build, no install step."""
import ast
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "app" / "core" / "avatar_creator_installer.py"
BUILD = ROOT / "windows_alpha" / "build.py"
WORKFLOW = ROOT / ".github" / "workflows" / "standalone-windows.yml"


def constants():
    tree = ast.parse(INSTALLER.read_text(encoding="utf-8"))
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and isinstance(node.value, ast.Constant):
                found[target.id] = node.value.value
    return found


def fake_pack(root: Path, *, version=None, upstream=None, digest=None):
    """Write the smallest tree the installer accepts as a pinned pack."""
    c = constants()
    (root / "web" / "editor").mkdir(parents=True)
    (root / "web" / "assets").mkdir(parents=True)
    (root / "web" / "editor" / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (root / "web" / "assets" / "index.json").write_text("{}", encoding="utf-8")
    (root / "LICENSE").write_text("MIT License", encoding="utf-8")
    (root / "install.json").write_text(json.dumps({
        "pack_version": version if version is not None else c["PACK_VERSION"],
        "upstream_sha": upstream if upstream is not None else c["UPSTREAM_SHA"],
        "archive_sha256": digest if digest is not None else c["PACK_SHA256"],
    }), encoding="utf-8")


class BundledAvatarStudioTests(unittest.TestCase):
    def installer(self, tmp: Path, **kwargs):
        import sys
        sys.path.insert(0, str(ROOT / "app"))
        from core.avatar_creator_installer import AvatarCreatorInstaller
        return AvatarCreatorInstaller(root=tmp / "installed", **kwargs)

    def test_bundled_pack_counts_as_installed_without_any_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle = tmp / "vendor" / "avatar_creator"
            fake_pack(bundle)
            inst = self.installer(tmp, bundled_dir=bundle)
            self.assertFalse(inst.installed_copy())
            self.assertTrue(inst.bundled_available())
            self.assertTrue(inst.is_installed())
            self.assertEqual(inst.active_root(), bundle)
            self.assertEqual(inst.editor_entrypoint(), bundle / "web" / "editor" / "index.html")

    def test_a_wrong_marker_is_not_accepted(self):
        for field in ("version", "upstream", "digest"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                bundle = tmp / "b"
                fake_pack(bundle, **{field: "0" * 64 if field == "digest" else "not-the-pinned-value"})
                inst = self.installer(tmp, bundled_dir=bundle)
                self.assertFalse(inst.bundled_available())
                self.assertFalse(inst.is_installed())
                self.assertIsNone(inst.editor_entrypoint())

    def test_missing_editor_entrypoint_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle = tmp / "b"
            fake_pack(bundle)
            (bundle / "web" / "editor" / "index.html").unlink()
            inst = self.installer(tmp, bundled_dir=bundle)
            self.assertFalse(inst.bundled_available())

    def test_an_explicit_install_wins_over_the_bundled_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle = tmp / "bundle"
            fake_pack(bundle)
            inst = self.installer(tmp, bundled_dir=bundle)
            fake_pack(tmp / "installed")
            self.assertTrue(inst.installed_copy())
            self.assertTrue(inst.bundled_available())
            self.assertEqual(inst.active_root(), tmp / "installed")

    def test_source_tree_without_a_bundle_keeps_the_download_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            inst = self.installer(tmp, bundled_dir=tmp / "nothing-here")
            self.assertFalse(inst.bundled_available())
            self.assertFalse(inst.is_installed())
            self.assertIsNone(inst.editor_entrypoint())

    def test_package_requires_the_bundled_pack(self):
        tree = ast.parse(BUILD.read_text(encoding="utf-8"))
        required = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "REQUIRED":
                required = ast.literal_eval(node.value)
        self.assertIsNotNone(required)
        for name in (
            "vendor/avatar_creator/install.json",
            "vendor/avatar_creator/LICENSE",
            "vendor/avatar_creator/web/editor/index.html",
            "vendor/avatar_creator/web/assets/index.json",
        ):
            self.assertIn(name, required)

    def test_packaging_copies_the_pack_and_the_workflow_verifies_its_checksum(self):
        build = BUILD.read_text(encoding="utf-8")
        self.assertIn("def bundle_avatar_pack(", build)
        self.assertIn("bundle_avatar_pack(root)", build)
        self.assertIn("dist/avatar_creator", build)
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("avatar-creator-pack.zip", workflow)
        self.assertIn("Avatar pack SHA-256 mismatch", workflow)
        self.assertIn("dist/avatar_creator/install.json", workflow)

    def test_the_dialog_reports_the_bundled_copy_without_an_install_button(self):
        source = (ROOT / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
        self.assertIn("bundled_available()", source)
        self.assertIn("included in this build", source.lower())
        self.assertIn("self.install_button.setVisible(not installed)", source)


if __name__ == "__main__":
    unittest.main()
