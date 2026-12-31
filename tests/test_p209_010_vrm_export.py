"""A VRM carries its humanoid mapping, and the checker says what a rig would miss.

The matrix row this closes is the humanoid map: a glTF with a mesh opens in a viewer and drives
nothing. These tests hold the mapping to the specification and hold the checker to naming what is
wrong instead of passing a broken file.
"""
from __future__ import annotations

import unittest

from core import avatar_export

CUBE = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
FACES = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (2, 3, 7), (2, 7, 6), (1, 2, 6), (1, 6, 5), (0, 3, 7), (0, 7, 4)]


def every_bone():
    return {name: index for index, name in enumerate(avatar_export.VRM_REQUIRED_BONES)}


class MappingTests(unittest.TestCase):
    def test_every_required_bone_is_in_the_map(self):
        mapping = avatar_export.humanoid_mapping(every_bone())
        self.assertEqual(set(mapping["mapping"]), set(avatar_export.VRM_REQUIRED_BONES))
        self.assertEqual(mapping["unknown"], [])

    def test_a_missing_bone_is_refused_and_named(self):
        bones = every_bone()
        bones.pop("head")
        with self.assertRaises(avatar_export.ExportError) as caught:
            avatar_export.humanoid_mapping(bones)
        self.assertIn("head", str(caught.exception))

    def test_a_bone_vrm_does_not_name_is_reported_not_dropped(self):
        bones = every_bone()
        bones["tail"] = 99
        mapping = avatar_export.humanoid_mapping(bones)
        self.assertEqual(mapping["unknown"], ["tail"])

    def test_an_empty_map_is_refused(self):
        with self.assertRaises(avatar_export.ExportError):
            avatar_export.humanoid_mapping({})


class FileTests(unittest.TestCase):
    def test_the_file_carries_the_extension_and_the_meta(self):
        data = avatar_export.export_vrm(CUBE, FACES, every_bone(), name="cube",
                                        title="Cube", author="Ahmed")
        document = avatar_export.read_glb(data)["document"]
        self.assertIn("VRM", document["extensionsUsed"])
        vrm = document["extensions"]["VRM"]
        self.assertEqual(vrm["meta"]["title"], "Cube")
        self.assertEqual(vrm["meta"]["author"], "Ahmed")
        self.assertIn("humanoid", vrm)

    def test_the_checker_passes_a_file_it_wrote(self):
        data = avatar_export.export_vrm(CUBE, FACES, every_bone(), name="cube")
        self.assertEqual(avatar_export.check_vrm(data), [])

    def test_the_checker_names_a_plain_glb_as_having_no_avatar(self):
        data = avatar_export.export_glb(CUBE, FACES, name="cube")
        problems = avatar_export.check_vrm(data)
        self.assertTrue(any("no VRM extension" in problem for problem in problems))

    def test_the_checker_names_a_bone_that_points_nowhere(self):
        data = avatar_export.export_vrm(CUBE, FACES, every_bone(), name="cube")
        broken = avatar_export.read_glb(data)
        document = broken["document"]
        document["extensions"]["VRM"]["humanoid"]["humanBones"]["head"] = {"node": 999}
        import json, struct
        json_bytes = avatar_export._pad(json.dumps(document, separators=(",", ":")).encode(), avatar_export.PAD)
        rebuilt = (struct.pack("<III", avatar_export.MAGIC, avatar_export.VERSION,
                               12 + 8 + len(json_bytes) + 8)
                   + struct.pack("<II", len(json_bytes), avatar_export.CHUNK_JSON) + json_bytes
                   + struct.pack("<II", 0, avatar_export.CHUNK_BIN))
        problems = avatar_export.check_vrm(rebuilt)
        self.assertTrue(any("head" in problem for problem in problems))

    def test_the_meta_says_what_is_missing_rather_than_implying_it_works(self):
        data = avatar_export.export_vrm(CUBE, FACES, every_bone(), name="cube")
        notes = avatar_export.read_glb(data)["document"]["extensions"]["VRM"]["meta"]["notes"]
        self.assertIn("no skin weights", notes)


if __name__ == "__main__":
    unittest.main()
