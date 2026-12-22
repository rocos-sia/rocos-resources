"""Split the local GSR GLB primitives into MuJoCo binary meshes, preserving normals."""

import argparse
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1] / "config/robots/gsr"
FINISHES = {
    "GSR_RAL9003_Matte": "paint",
    "GSR_Graphite_Seal": "seal",
    "GSR_Satin_Steel": "steel",
    "GSR_Port_Titanium": "port",
    "GSR_Status_LED": "led",
}


def split_glb(path, finishes=FINISHES):
    raw = path.read_bytes()
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, size, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError(f"{path}: expected GLB 2.0")
    doc = json.loads(raw[20:20 + length])
    scene = doc["scenes"][doc.get("scene", 0)]
    if scene.get("extras", {}).get("rocosUpAxis") != "Z":
        raise ValueError(f"{path}: expected Z-up GLB in the URDF link frame")
    binary = memoryview(raw)[28 + length:]
    node, = doc["nodes"]
    if {"matrix", "rotation", "translation", "scale"} & node.keys():
        raise ValueError(f"{path}: expected link-local coordinates with no node transform")

    def read(index, kind):
        acc = doc["accessors"][index]
        view = doc["bufferViews"][acc["bufferView"]]
        if acc["type"] != kind or "sparse" in acc or view["buffer"] != 0:
            raise ValueError(f"{path}: unsupported accessor {index}")
        fmt = {"VEC3": "<3f", "VEC2": "<2f"}.get(kind)
        if kind == "SCALAR":
            fmt = {5121: "<B", 5123: "<H", 5125: "<I"}[acc["componentType"]]
        elif acc["componentType"] != 5126:
            raise ValueError(f"{path}: expected floating point attributes")
        offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", struct.calcsize(fmt))
        return [struct.unpack_from(fmt, binary, offset + i * stride) for i in range(acc["count"])]

    for part in doc["meshes"][node["mesh"]]["primitives"]:
        material = doc["materials"][part["material"]]
        finish = finishes[material["name"]]
        attrs = part["attributes"]
        points = read(attrs["POSITION"], "VEC3")
        normals = read(attrs["NORMAL"], "VEC3")
        indices = read(part["indices"], "SCALAR")
        if part.get("mode", 4) != 4 or len(indices) % 3 or len(points) != len(normals):
            raise ValueError(f"{path}: expected indexed triangles with vertex normals")
        uv = []
        if finish == "led":
            uv = read(attrs["TEXCOORD_0"], "VEC2")
            tex = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
            image = doc["images"][doc["textures"][tex]["source"]]
            if image["mimeType"] != "image/png":
                raise ValueError(f"{path}: expected embedded diffuser PNG")
            view = doc["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            yield "diffuser.png", binary[start:start + view["byteLength"]]

        data = bytearray(struct.pack("<4i", len(points), len(normals), len(uv), len(indices) // 3))
        for vectors in (points, normals):
            for vector in vectors:
                data.extend(struct.pack("<3f", *vector))
        for u, v in uv:
            data.extend(struct.pack("<2f", u, 1 - v))
        for index, in indices:
            data.extend(struct.pack("<i", index))
        yield f"{path.stem}_{finish}.msh", data


def generate(root, names, finishes, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--check", action="store_true", help="compare output without writing")
    args = parser.parse_args()
    output = root / "mjcf/visual"
    if not args.check:
        output.mkdir(parents=True, exist_ok=True)
    files = set()
    for name in names:
        for filename, data in split_glb(root / f"meshes/{name}.glb", finishes):
            target = output / filename
            if target in files:
                parser.error(f"multiple primitives for {target}")
            files.add(target)
            if args.check:
                if not target.is_file() or target.read_bytes() != data:
                    parser.error(f"missing or stale visual: {target}")
            else:
                target.write_bytes(data)
    extra = set(output.glob("*.msh")) - files
    if extra:
        parser.error(f"obsolete meshes, review manually: {sorted(extra)}")
    print(f"{len(files)} {root.name} visual assets {'verified' if args.check else 'written'}")


def main():
    generate(ROOT, ["base_link"] + [f"link_{i}" for i in range(1, 8)], FINISHES, __doc__)


if __name__ == "__main__":
    main()
