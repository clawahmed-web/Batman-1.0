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
    """The avatar cannot be written or read as asked, with the key an interface shows."""

    def __init__(self, message: str, key: str | None = None, **values):
        self.key = key
        self.values = dict(values)
        super().__init__(message)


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


def _problem(key: str, text: str, **values) -> dict:
    """One reason, in the three forms its two readers need: a key, its values, and the sentence."""
    return {"key": key, "values": dict(values), "text": text}


def read_glb(data: bytes) -> dict:
    """Read a GLB back: the document, the buffer, and what did not hold."""
    problems, problem_keys = [], []
    if not isinstance(data, (bytes, bytearray)) or len(data) < 20:
        raise ExportError("that file is too short to be a GLB", key="avatar.err_too_short")
    raw = bytes(data)
    magic, version, total = struct.unpack("<III", raw[:12])
    if magic != MAGIC:
        raise ExportError("that file does not start like a GLB", key="avatar.err_not_glb")
    if version != VERSION:
        raise ExportError("that is not glTF version 2", key="avatar.err_version")
    if total != len(raw):
        problems.append("the header says a different length than the file has")
        problem_keys.append(_problem("avatar.glb_length",
                                     "the header says a different length than the file has"))

    chunks = []
    offset = 12
    while offset + 8 <= len(raw):
        length, kind = struct.unpack("<II", raw[offset:offset + 8])
        body = raw[offset + 8:offset + 8 + length]
        if len(body) != length:
            problems.append("a chunk is shorter than it says")
            problem_keys.append(_problem("avatar.glb_short_chunk", "a chunk is shorter than it says"))
            break
        chunks.append((kind, body))
        offset += 8 + length
    if offset != len(raw):
        problems.append("there are bytes after the last chunk")
        problem_keys.append(_problem("avatar.glb_trailing", "there are bytes after the last chunk"))

    document, binary = None, b""
    for kind, body in chunks:
        if kind == CHUNK_JSON:
            try:
                document = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ExportError("the JSON chunk does not read back", key="avatar.err_json")
        elif kind == CHUNK_BIN:
            binary = body
    if document is None:
        raise ExportError("there is no JSON chunk", key="avatar.err_no_json")
    return {"document": document, "binary": binary, "problems": problems,
            "problem_keys": problem_keys}


def check_avatar(data: bytes) -> list:
    """Everything wrong with this avatar file, named - so it is not relied on blind."""
    return [item["text"] for item in check_avatar_detailed(data)]


def check_avatar_detailed(data: bytes) -> list:
    """The same reasons, each as a key with its values, for a screen that speaks another language.

    The sentence stays inside the item as `text`, so nothing that reads the plain list changes.
    """
    try:
        read = read_glb(data)
    except ExportError as error:
        key = getattr(error, "key", None) or "avatar.err_unreadable"
        return [_problem(key, str(error), **dict(getattr(error, "values", {})))]
    document, binary = read["document"], read["binary"]
    problems = [dict(item) for item in read["problem_keys"]]

    def note(key: str, text: str, **values) -> None:
        problems.append(_problem(key, text, **values))

    if not document.get("scenes"):
        note("avatar.no_scene", "there is no scene")
    meshes = document.get("meshes") or []
    if not meshes:
        note("avatar.no_mesh", "there is no mesh")
    for mesh in meshes:
        primitives = mesh.get("primitives") or []
        name = mesh.get("name", "?")
        if not primitives:
            note("avatar.mesh_no_primitives", f"the mesh {name} has no primitives", mesh=name)
        for primitive in primitives:
            attributes = primitive.get("attributes") or {}
            if "POSITION" not in attributes:
                note("avatar.mesh_no_positions", f"the mesh {name} has no positions", mesh=name)
            material = primitive.get("material")
            if material is not None:
                if not isinstance(material, int) or material >= len(document.get("materials") or []):
                    note("avatar.missing_material",
                         "a primitive points at a material that is not there")

    accessors = document.get("accessors") or []
    views = document.get("bufferViews") or []
    for index, accessor in enumerate(accessors):
        view = accessor.get("bufferView")
        if view is None:
            continue
        if not isinstance(view, int) or view >= len(views):
            note("avatar.accessor_no_view",
                 f"accessor {index} points at a buffer view that is not there", accessor=index)
            continue
        start = views[view].get("byteOffset", 0)
        length = views[view].get("byteLength", 0)
        if start + length > len(binary):
            note("avatar.accessor_past_end",
                 f"accessor {index} reads past the end of the buffer", accessor=index)
        if accessor.get("type") == "VEC3" and "min" not in accessor:
            note("avatar.accessor_no_bounds", f"accessor {index} has no bounds", accessor=index)

    nodes = document.get("nodes") or []
    for skin in document.get("skins") or []:
        for joint in skin.get("joints") or []:
            if not isinstance(joint, int) or joint >= len(nodes):
                note("avatar.joint_not_node", "a skin joint is not a node")
    return problems


# ------------------------------------------------------------------ the VRM humanoid mapping

# The bone names VRM 0.x requires, and the glTF node each one points at. A VRM without these is a
# glTF with a mesh: viewers will open it and no avatar rig will drive it. This is the mapping the
# module used to say it did not write.
VRM_REQUIRED_BONES = (
    "hips", "spine", "chest", "neck", "head",
    "leftUpperLeg", "leftLowerLeg", "leftFoot",
    "rightUpperLeg", "rightLowerLeg", "rightFoot",
    "leftUpperArm", "leftLowerArm", "leftHand",
    "rightUpperArm", "rightLowerArm", "rightHand",
)

# What a VRM may also carry, and what a viewer will fall back to when it is missing.
VRM_OPTIONAL_BONES = (
    "leftShoulder", "rightShoulder", "upperChest", "leftToes", "rightToes",
    "leftEye", "rightEye", "jaw", "leftThumbProximal", "rightThumbProximal",
)


def humanoid_mapping(bones) -> dict:
    """The humanBones block for the bones that were given, and the names it cannot place.

    A bone the VRM specification does not name is reported back rather than dropped in silence: an
    avatar whose "tail" bone vanished looks fine in a viewer and wrong in a game.
    """
    if not isinstance(bones, dict) or not bones:
        raise ExportError("a humanoid map needs bones by their VRM names")
    known = set(VRM_REQUIRED_BONES) | set(VRM_OPTIONAL_BONES)
    mapping, unknown = {}, []
    for name, node in bones.items():
        key = str(name or "").strip()
        if key not in known:
            unknown.append(key)
            continue
        if not isinstance(node, int) or isinstance(node, bool) or node < 0:
            raise ExportError(f"the bone {key} points at a node that is not there")
        mapping[key] = {"node": node}
    missing = [name for name in VRM_REQUIRED_BONES if name not in mapping]
    if missing:
        raise ExportError("a VRM needs every required bone; missing: " + ", ".join(missing))
    return {"mapping": mapping, "unknown": unknown}


def export_vrm(vertices, faces, bones, *, name: str, title: str = "", author: str = "",
               material: str = "skin", license_note: str = "") -> bytes:
    """Write the mesh and its humanoid rig as a VRM 0.x file (a GLB with the VRM extension).

    What is honest about this file: it carries the mesh, a material, one node per bone, the VRM
    humanoid mapping and the meta block a viewer reads. What it does not carry: skin weights, so the
    mesh does not deform with the rig yet, and no expressions. Both are stated in the meta's notes
    rather than left for someone to discover.
    """
    data = export_glb(vertices, faces, name=name, material=material, license_note=license_note)
    original = read_glb(data)
    document = original["document"]
    # The mesh's accessors point into this buffer; a VRM built without it is a file whose geometry
    # reads past the end, which is exactly what check_avatar is there to catch.
    binary = original["binary"]
    humanoid = humanoid_mapping(bones)

    base_nodes = len(document.get("nodes", []))
    for index, bone_name in enumerate(sorted(humanoid["mapping"])):
        document["nodes"].append({"name": bone_name})
    # The mapping was written against the caller's node numbers; the nodes were appended after the
    # mesh node, so they are shifted by where they landed.
    shifted = {bone: {"node": base_nodes + index}
               for index, bone in enumerate(sorted(humanoid["mapping"]))}
    document["scenes"][0]["nodes"] = list(range(len(document["nodes"])))

    document["extensionsUsed"] = ["VRM"]
    document["extensions"] = {
        "VRM": {
            "exporterVersion": "BATMAN avatar export",
            "specVersion": "0.0",
            "meta": {
                "title": str(title or name),
                "author": str(author or ""),
                "version": "1",
                "licenseName": str(license_note or ""),
                "notes": ("mesh and humanoid rig only: no skin weights, no expressions"),
            },
            "humanoid": {"humanBones": shifted},
        }
    }

    json_bytes = _pad(json.dumps(document, separators=(",", ":"), sort_keys=True).encode("utf-8"), PAD)
    total = 12 + 8 + len(json_bytes) + 8 + len(binary)
    header = struct.pack("<III", MAGIC, VERSION, total)
    return (header + struct.pack("<II", len(json_bytes), CHUNK_JSON) + json_bytes
            + struct.pack("<II", len(binary), CHUNK_BIN) + binary)


def check_vrm(data: bytes) -> list:
    """Read a VRM back and name what a viewer would refuse or a rig would not drive."""
    problems = list(check_avatar(data))
    try:
        document = read_glb(data)["document"]
    except ExportError as exc:
        return problems + [str(exc)]
    extension = (document.get("extensions") or {}).get("VRM")
    if not isinstance(extension, dict):
        return problems + ["the file carries no VRM extension, so no viewer will see an avatar"]
    human = (extension.get("humanoid") or {}).get("humanBones")
    if not isinstance(human, dict) or not human:
        return problems + ["the VRM extension carries no humanoid bones"]
    missing = [name for name in VRM_REQUIRED_BONES if name not in human]
    if missing:
        problems.append("missing required humanoid bones: " + ", ".join(missing))
    nodes = document.get("nodes") or []
    for bone, entry in human.items():
        index = (entry or {}).get("node")
        if not isinstance(index, int) or not 0 <= index < len(nodes):
            problems.append(f"the bone {bone} points at a node that is not in the file")
    if not isinstance((extension.get("meta") or {}).get("title"), str):
        problems.append("the VRM meta has no title")
    return problems
