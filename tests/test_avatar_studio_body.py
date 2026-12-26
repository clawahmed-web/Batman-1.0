"""The Avatar Studio body: a real GLB with a rig and morph targets, served by the app itself."""
import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BODY = ROOT / "app" / "dashboard" / "static" / "avatar" / "avatar_real.glb"
PAGE = ROOT / "app" / "dashboard" / "static" / "avatar_studio.html"
SERVER = ROOT / "app" / "core" / "avatar_creator_server.py"
SKINS = ROOT / "app" / "dashboard" / "static" / "avatar" / "skins"


def read_gltf_json(path):
    data = path.read_bytes()
    magic, version, length = struct.unpack("<III", data[:12])
    assert magic == 0x46546C67, "not a GLB"
    assert version == 2
    offset = 12
    while offset < length:
        chunk_length, chunk_type = struct.unpack("<II", data[offset:offset + 8])
        payload = data[offset + 8:offset + 8 + chunk_length]
        if chunk_type == 0x4E4F534A:
            return json.loads(payload.decode("utf-8"))
        offset += 8 + chunk_length
    raise AssertionError("no JSON chunk")


class AvatarStudioBodyTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(BODY.is_file(), "the bundled body GLB is missing")
        self.gltf = read_gltf_json(BODY)

    def test_body_stays_within_the_browser_budget(self):
        size_mb = BODY.stat().st_size / 1e6
        self.assertLess(size_mb, 25.0, f"body GLB is {size_mb:.1f} MB")

    def test_body_is_rigged(self):
        skins = self.gltf.get("skins", [])
        self.assertTrue(skins, "the body has no skin")
        self.assertGreaterEqual(len(skins[0].get("joints", [])), 40)

    def test_body_exposes_per_part_morph_targets(self):
        body = next(m for m in self.gltf["meshes"] if m.get("name") == "Body")
        names = body.get("extras", {}).get("targetNames", [])
        expected = {
            "Muscle_Low", "Muscle_High", "Weight_Low", "Weight_High", "Height_Low", "Height_High",
            "Eye_Size", "Nose_Size", "Mouth_Size", "Lips_Volume", "Chin_Width", "Forehead_Height",
            "Cheeks", "Ears", "Head_Width", "Chest_Size", "Waist_Size", "Hip_Size", "Buttocks_Size",
            "Shoulder_Width", "Arm_Size", "Thigh_Size", "Calf_Size", "Neck_Size",
        }
        self.assertTrue(expected.issubset(set(names)), f"missing morphs: {sorted(expected - set(names))}")

    def test_body_ships_hair_outfits_and_skin_materials(self):
        names = {m.get("name") for m in self.gltf["meshes"]}
        for required in {"Body", "Eyes", "Teeth", "HairShort", "HairLong",
                         "OutfitCasual", "OutfitFormal", "OutfitWork", "OutfitLight", "Shoes"}:
            with self.subTest(part=required):
                self.assertIn(required, names)
        self.assertTrue(SKINS.is_dir())
        self.assertGreaterEqual(len(list(SKINS.glob("*.jpg"))), 3)

    def test_skin_material_is_pbr_with_a_normal_map(self):
        skin = next(m for m in self.gltf["materials"] if m.get("name") == "Skin")
        self.assertIn("baseColorTexture", skin["pbrMetallicRoughness"])
        self.assertIn("normalTexture", skin)

    def test_page_uses_the_bundled_body_and_morph_targets(self):
        source = PAGE.read_text(encoding="utf-8")
        self.assertIn("/studio/body/avatar_real.glb", source)
        self.assertIn("GLTFLoader", source)
        self.assertIn("morphTargetInfluences", source)
        for morph in ("Eye_Size", "Nose_Size", "Chest_Size", "Waist_Size", "Thigh_Size"):
            with self.subTest(morph=morph):
                self.assertIn(morph, source)
        self.assertNotIn("avatar-core.js", source, "the page must not depend on the optional pack")

    def test_server_serves_the_body_and_skins_from_the_app(self):
        source = SERVER.read_text(encoding="utf-8")
        self.assertIn('"/studio/body/avatar_real.glb"', source)
        self.assertIn('"/studio/body/skins/"', source)


if __name__ == "__main__":
    unittest.main()
