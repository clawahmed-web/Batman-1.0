"""The avatar file that leaves the studio: written properly, and checked before it is trusted.

The export is held to the format, not to the app: the magic, the version, the length in the
header, the two chunks, and the four-byte padding each chunk needs. The checker is held to naming
what is wrong - a truncated file, a mesh with no positions, a material that is not there, a skin
joint that is not a node - instead of answering yes or no.
"""
import json
import struct
import unittest

from core import avatar_export as export

TRIANGLE = ([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)], [(0, 1, 2)])


def exported():
    vertices, faces = TRIANGLE
    return export.export_glb(vertices, faces, name="mira", material="skin",
                             license_note="the person's own work")


class ExportTests(unittest.TestCase):
    def test_the_file_starts_with_the_glb_magic(self):
        data = exported()
        magic, version, total = struct.unpack("<III", data[:12])
        self.assertEqual(magic, export.MAGIC)
        self.assertEqual(version, 2)
        self.assertEqual(total, len(data))

    def test_every_chunk_is_four_byte_aligned(self):
        data = exported()
        offset = 12
        while offset < len(data):
            length, kind = struct.unpack("<II", data[offset:offset + 8])
            self.assertEqual(length % 4, 0, kind)
            offset += 8 + length
        self.assertEqual(offset, len(data))

    def test_the_document_reads_back(self):
        read = export.read_glb(exported())
        self.assertEqual(read["document"]["asset"]["version"], "2.0")
        self.assertEqual(read["document"]["meshes"][0]["name"], "mira")

    def test_the_positions_are_in_the_buffer(self):
        read = export.read_glb(exported())
        self.assertEqual(len(read["binary"]), read["document"]["buffers"][0]["byteLength"])

    def test_the_license_is_carried_when_it_is_given(self):
        read = export.read_glb(exported())
        self.assertEqual(read["document"]["asset"]["extras"]["license"],
                         "the person's own work")

    def test_a_mesh_with_no_vertices_is_refused(self):
        with self.assertRaises(export.ExportError):
            export.export_glb([], [(0, 1, 2)], name="x")

    def test_a_mesh_with_no_faces_is_refused(self):
        with self.assertRaises(export.ExportError):
            export.export_glb(TRIANGLE[0], [], name="x")

    def test_a_face_pointing_nowhere_is_refused(self):
        with self.assertRaises(export.ExportError):
            export.export_glb(TRIANGLE[0], [(0, 1, 9)], name="x")

    def test_an_export_needs_a_name(self):
        with self.assertRaises(export.ExportError):
            export.export_glb(TRIANGLE[0], TRIANGLE[1], name="  ")

    def test_a_vertex_that_is_not_three_numbers_is_refused(self):
        with self.assertRaises(export.ExportError):
            export.export_glb([(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)], [(0, 1, 2)], name="x")


class CheckTests(unittest.TestCase):
    def test_a_file_the_app_wrote_passes(self):
        self.assertEqual(export.check_avatar(exported()), [])

    def test_something_that_is_not_a_glb_is_named(self):
        problems = export.check_avatar(b"not a glb at all, really not")
        self.assertTrue(problems)
        self.assertIn("GLB", problems[0])

    def test_a_wrong_version_is_named(self):
        data = bytearray(exported())
        struct.pack_into("<I", data, 4, 1)
        self.assertTrue(any("version" in problem for problem in export.check_avatar(bytes(data))))

    def test_a_truncated_file_is_named(self):
        data = exported()[:-8]
        problems = export.check_avatar(data)
        self.assertTrue(problems)

    def test_a_mesh_without_positions_is_named(self):
        data = exported()
        read = export.read_glb(data)
        document = read["document"]
        del document["meshes"][0]["primitives"][0]["attributes"]["POSITION"]
        broken = _rebuild(document, read["binary"])
        self.assertTrue(any("positions" in problem for problem in export.check_avatar(broken)))

    def test_a_material_that_is_not_there_is_named(self):
        data = exported()
        read = export.read_glb(data)
        document = read["document"]
        document["materials"] = []
        broken = _rebuild(document, read["binary"])
        self.assertTrue(any("material" in problem for problem in export.check_avatar(broken)))

    def test_a_skin_joint_that_is_not_a_node_is_named(self):
        data = exported()
        read = export.read_glb(data)
        document = read["document"]
        document["skins"] = [{"joints": [0, 7]}]
        broken = _rebuild(document, read["binary"])
        self.assertTrue(any("joint" in problem for problem in export.check_avatar(broken)))

    def test_a_buffer_view_reading_past_the_end_is_named(self):
        data = exported()
        read = export.read_glb(data)
        document = read["document"]
        document["bufferViews"][0]["byteLength"] = len(read["binary"]) + 100
        broken = _rebuild(document, read["binary"])
        self.assertTrue(any("past the end" in problem for problem in export.check_avatar(broken)))


def _rebuild(document: dict, binary: bytes) -> bytes:
    """Put a doctored document back into a GLB, to check that the checker sees it."""
    json_bytes = json.dumps(document, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - len(json_bytes) % 4) % 4)
    binary = binary + b"\0" * ((4 - len(binary) % 4) % 4)
    total = 12 + 8 + len(json_bytes) + 8 + len(binary)
    return (struct.pack("<III", export.MAGIC, 2, total)
            + struct.pack("<II", len(json_bytes), export.CHUNK_JSON) + json_bytes
            + struct.pack("<II", len(binary), export.CHUNK_BIN) + binary)


if __name__ == "__main__":
    unittest.main()
