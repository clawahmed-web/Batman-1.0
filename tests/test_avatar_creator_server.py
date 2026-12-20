import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from core.avatar_creator_server import AvatarCreatorServer
from core.avatar_profiles import AvatarAppearance, AvatarProfileStore


class FakeInstaller:
    def __init__(self, entrypoint):
        self._entrypoint = entrypoint

    def editor_entrypoint(self):
        return self._entrypoint


class FakeModelStore:
    def __init__(self):
        self.models = {"jarvis": b"fake-vrm-payload"}

    def has_model(self, profile_id):
        return profile_id in self.models

    def load(self, profile_id):
        return self.models.get(profile_id)

    def metadata(self, profile_id):
        return {"profile_id": profile_id, "sha256": "a" * 64} if profile_id in self.models else None


class FakeAssetCatalog:
    def __init__(self, root, records):
        self.root = Path(root)
        self.records = records

    def list_assets(self, profile_id):
        return [record for record in self.records if record["profile_id"] == profile_id]


class AvatarCreatorServerTests(unittest.TestCase):
    def test_server_binds_loopback_and_serves_editor_preview_and_profile_model(self):
        with tempfile.TemporaryDirectory() as temporary:
            web = Path(temporary) / "web"
            (web / "editor").mkdir(parents=True)
            (web / "assets").mkdir()
            (web / "assets" / "index.json").write_text("{}", encoding="utf-8")
            (web / "editor" / "index.html").write_text("local avatar editor", encoding="utf-8")
            models = FakeModelStore()
            appearances = AvatarProfileStore(Path(temporary) / "config", allowed_profiles={"jarvis"})
            appearances.save(AvatarAppearance(profile_id="jarvis", skin_color="#aabbcc"))
            server = AvatarCreatorServer(
                FakeInstaller(web / "editor" / "index.html"), models, appearances
            )
            try:
                editor_url = server.start()
                self.assertTrue(editor_url.startswith("http://127.0.0.1:"))
                with urlopen(editor_url, timeout=3) as response:
                    self.assertEqual(response.read(), b"local avatar editor")
                preview_url = server.preview_url("jarvis")
                with urlopen(preview_url, timeout=3) as response:
                    self.assertIn(b"VRMLoaderPlugin", response.read())
                model_url = editor_url.rsplit("/editor/", 1)[0] + "/models/jarvis.vrm"
                with urlopen(model_url, timeout=3) as response:
                    self.assertEqual(response.read(), b"fake-vrm-payload")
                appearance_url = editor_url.rsplit("/editor/", 1)[0] + "/appearance/jarvis.json"
                with urlopen(appearance_url, timeout=3) as response:
                    self.assertIn("application/json", response.headers.get("Content-Type", ""))
                    appearance = json.loads(response.read().decode("utf-8"))
                self.assertEqual(appearance["profile_id"], "jarvis")
                self.assertEqual(appearance["skin_color"], "#aabbcc")
                with self.assertRaises(HTTPError) as missing_appearance:
                    urlopen(editor_url.rsplit("/editor/", 1)[0] + "/appearance/unknown.json", timeout=3)
                self.assertEqual(missing_appearance.exception.code, 404)
                with self.assertRaises(HTTPError) as caught:
                    urlopen(editor_url.rsplit("/editor/", 1)[0] + "/", timeout=3)
                self.assertEqual(caught.exception.code, 404)
                with self.assertRaises(RuntimeError):
                    server.preview_url("../outside")
            finally:
                server.stop()
            self.assertIsNone(server.url)


    def test_accessory_routes_only_expose_assets_bound_to_active_model_hash(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            web = root / "web"
            (web / "editor").mkdir(parents=True)
            (web / "assets").mkdir()
            (web / "assets" / "index.json").write_text("{}", encoding="utf-8")
            (web / "editor" / "index.html").write_text("editor", encoding="utf-8")
            asset_dir = root / "catalog" / "jarvis"
            asset_dir.mkdir(parents=True)
            payload = b"local-glb-fixture"
            (asset_dir / "hair_01.glb").write_bytes(payload)
            digest = hashlib.sha256(payload).hexdigest()
            records = [
                {"profile_id":"jarvis","asset_id":"hair_01","category":"hair","file_name":"hair_01.glb","sha256":digest,"compatible_model_sha256":"a"*64},
                {"profile_id":"jarvis","asset_id":"wrong_model","category":"outfit","file_name":"wrong_model.glb","sha256":digest,"compatible_model_sha256":"b"*64},
            ]
            catalog = FakeAssetCatalog(root / "catalog", records)
            server = AvatarCreatorServer(
                FakeInstaller(web / "editor" / "index.html"), FakeModelStore(),
                AvatarProfileStore(root / "config", allowed_profiles={"jarvis"}), catalog
            )
            try:
                editor = server.start()
                base = editor.rsplit("/editor/", 1)[0]
                with urlopen(base + "/accessories/jarvis.json", timeout=3) as response:
                    listed = json.loads(response.read().decode("utf-8"))
                self.assertEqual([item["asset_id"] for item in listed], ["hair_01"])
                with urlopen(base + "/accessories/jarvis/hair_01.glb", timeout=3) as response:
                    self.assertEqual(response.read(), payload)
                with self.assertRaises(HTTPError) as mismatch:
                    urlopen(base + "/accessories/jarvis/wrong_model.glb", timeout=3)
                self.assertEqual(mismatch.exception.code, 404)
                with self.assertRaises(HTTPError) as cross_profile:
                    urlopen(base + "/accessories/edith.json", timeout=3)
                self.assertEqual(cross_profile.exception.code, 404)
            finally:
                server.stop()

    def test_server_refuses_missing_creator_install(self):
        server = AvatarCreatorServer(FakeInstaller(None), FakeModelStore())
        with self.assertRaises(RuntimeError):
            server.start()
        self.assertIsNone(server.url)


if __name__ == "__main__":
    unittest.main()
