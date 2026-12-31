"""Getting an avatar out of the studio as a file that opens, and checking one before you trust it.

Two halves of the same job. ``export_glb`` writes a real binary glTF - the header, the JSON chunk
and the buffer chunk, with the byte lengths and the four-byte padding the format requires - so the
file can be opened by anything that reads glTF, not just by this app. ``check_avatar`` reads one
back and says what is wrong with it before it is relied on: a bad magic, a truncated file, a mesh
with no positions, a material that is referenced and missing, a skin whose joints are not nodes.

What is *not* claimed: a VRM is a glTF with the VRM humanoid mapping and its meta, and that
mapping is not written here. The file this produces is a glTF/GLB that carries the mesh and a
material, and the checker says so rather than calling it a VRM.
"""
from __future__ import annotations

import json
import struct

MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
VERSION = 2
PAD = b" "


class ExportError(RuntimeError):
    """The avatar cannot be written or read as asked."""


def _pad(chunk: bytes, filler: bytes = b"\0") -> bytes:
    remainder = len(chunk) % 4
    return chunk if remainder == 0 else chunk + filler * (4 - remainder)


def export_glb(vertices, faces, *, name: str, material: str = "skin",
               license_note: str = "") -> bytes:
    """Write one mesh as a binary glTF that opens in any glTF reader."""
    points = [tuple(float(value) for value in vertex) for vertex in vertices or ()]
    if not points:
        raise ExportError("there is no mesh to export")
    if any(len(point) != 3 for point in points):
        raise ExportError("a vertex has three numbers")
    triangles = [tuple(int(index) for index in face) for face in faces or ()]
    if not triangles:
        raise ExportError("a mesh with no faces is not an avatar")
    for face in triangles:
        if len(face) != 3:
            raise ExportError("faces are triangles")
        if any(index < 0 or index >= len(points) for index in face):
            raise ExportError("a face points at a vertex that is not there")
    if not isinstance(name, str) or not name.strip():
        raise ExportError("an export says what it is")

    position_bytes = b"".join(struct.pack("<3f", *point) for point in points)
    index_bytes = b"".join(struct.pack("<3I", *face) for face in triangles)
    position_view = _pad(position_bytes)
    index_offset = len(position_view)
    binary = position_view + _pad(index_bytes)

    lows = [min(point[axis] for point in points) for axis in range(3)]
    highs = [max(point[axis] for point in points) for axis in range(3)]

    document = {
        "asset": {"version": "2.0", "generator": "BATMAN avatar export"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{
            "name": name,
            "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0,
                            "mode": 4}],
        }],
        "materials": [{"name": material, "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorFactor": [0.85, 0.72, 0.62, 1.0],
                                                "metallicFactor": 0.0, "roughnessFactor": 0.7}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(points), "type": "VEC3",
             "min": lows, "max": highs},
            {"bufferView": 1, "componentType": 5125, "count": len(triangles) * 3,
             "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(position_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": index_offset, "byteLength": len(index_bytes),
             "target": 34963},
        ],
        "buffers": [{"byteLength": len(binary)}],
    }
    if license_note:
        document["asset"]["extras"] = {"license": str(license_note)}

    json_bytes = _pad(json.dumps(document, separators=(",", ":")).encode("utf-8"), PAD)
    total = 12 + 8 + len(json_bytes) + 8 + len(binary)
    header = struct.pack("<III", MAGIC, VERSION, total)
    json_header = struct.pack("<II", len(json_bytes), CHUNK_JSON)
    bin_header = struct.pack("<II", len(binary), CHUNK_BIN)
    return header + json_header + json_bytes + bin_header + binary


def read_glb(data: bytes) -> dict:
    """Read a GLB back: the document, the buffer, and what did not hold."""
    problems = []
    if not isinstance(data, (bytes, bytearray)) or len(data) < 20:
        raise ExportError("that file is too short to be a GLB")
    raw = bytes(data)
    magic, version, total = struct.unpack("<III", raw[:12])
    if magic != MAGIC:
        raise ExportError("that file does not start like a GLB")
    if version != VERSION:
        raise ExportError("that is not glTF version 2")
    if total != len(raw):
        problems.append("the header says a different length than the file has")

    chunks = []
    offset = 12
    while offset + 8 <= len(raw):
        length, kind = struct.unpack("<II", raw[offset:offset + 8])
        body = raw[offset + 8:offset + 8 + length]
        if len(body) != length:
            problems.append("a chunk is shorter than it says")
            break
        chunks.append((kind, body))
        offset += 8 + length
    if offset != len(raw):
        problems.append("there are bytes after the last chunk")

    document, binary = None, b""
    for kind, body in chunks:
        if kind == CHUNK_JSON:
            try:
                document = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ExportError("the JSON chunk does not read back")
        elif kind == CHUNK_BIN:
            binary = body
    if document is None:
        raise ExportError("there is no JSON chunk")
    return {"document": document, "binary": binary, "problems": problems}


def check_avatar(data: bytes) -> list:
    """Everything wrong with this avatar file, named - so it is not relied on blind."""
    try:
        read = read_glb(data)
    except ExportError as error:
        return [str(error)]
    document, binary = read["document"], read["binary"]
    problems = list(read["problems"])

    if not document.get("scenes"):
        problems.append("there is no scene")
    meshes = document.get("meshes") or []
    if not meshes:
        problems.append("there is no mesh")
    for mesh in meshes:
        primitives = mesh.get("primitives") or []
        if not primitives:
            problems.append(f"the mesh {mesh.get('name', '?')} has no primitives")
        for primitive in primitives:
            attributes = primitive.get("attributes") or {}
            if "POSITION" not in attributes:
                problems.append(f"the mesh {mesh.get('name', '?')} has no positions")
            material = primitive.get("material")
            if material is not None:
                if not isinstance(material, int) or material >= len(document.get("materials") or []):
                    problems.append("a primitive points at a material that is not there")

    accessors = document.get("accessors") or []
    views = document.get("bufferViews") or []
    for index, accessor in enumerate(accessors):
        view = accessor.get("bufferView")
        if view is None:
            continue
        if not isinstance(view, int) or view >= len(views):
            problems.append(f"accessor {index} points at a buffer view that is not there")
            continue
        start = views[view].get("byteOffset", 0)
        length = views[view].get("byteLength", 0)
        if start + length > len(binary):
            problems.append(f"accessor {index} reads past the end of the buffer")
        if accessor.get("type") == "VEC3" and "min" not in accessor:
            problems.append(f"accessor {index} has no bounds")

    nodes = document.get("nodes") or []
    for skin in document.get("skins") or []:
        for joint in skin.get("joints") or []:
            if not isinstance(joint, int) or joint >= len(nodes):
                problems.append("a skin joint is not a node")
    return problems
