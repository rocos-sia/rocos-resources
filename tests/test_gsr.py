"""Offline checks for GSR source migration, GLB assets and EtherCAT mappings."""

import json
from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET

try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[1] / "config/robots/gsr"
LINKS = ["base_link"] + [f"link_{i}" for i in range(1, 8)]


def read_yaml(name):
    return yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))


def stl_faces(path):
    # The CAD export includes duplicate triangles in links 3 and 5.
    data = path.read_bytes()
    faces = set()
    for triangle in struct.iter_unpack("<12x9f2x", data[84:]):
        faces.add(tuple(sorted((triangle[:3], triangle[3:6], triangle[6:]))))
    return faces


def glb_faces(doc, binary, parts):
    """Read the uncompressed, tightly packed accessors exported for GSR."""
    def read(index, fmt):
        acc = doc["accessors"][index]
        view = doc["bufferViews"][acc["bufferView"]]
        offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", struct.calcsize(fmt))
        for i in range(acc["count"]):
            yield struct.unpack_from(fmt, binary, offset + i * stride)

    faces = set()
    for part in parts:
        points = [(x, -z, y) for x, y, z in read(part["attributes"]["POSITION"], "<3f")]
        idx = part["indices"]
        fmt = {5121: "<B", 5123: "<H", 5125: "<I"}[doc["accessors"][idx]["componentType"]]
        vertices = (points[i] for i, in read(idx, fmt))
        for triangle in zip(vertices, vertices, vertices, strict=True):
            faces.add(tuple(sorted(triangle)))
    return faces


class GsrTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.robot = ET.parse(ROOT / "robot.urdf")
        cls.source = ET.parse(ROOT / "source/robot.urdf")

    def test_geometry_and_sensor_frame(self):
        self.assertEqual(len(self.robot.findall("joint")), 8)
        self.assertEqual(len(self.robot.findall("link")), 9)
        self.assertIsNone(self.robot.find(".//hardware"))
        for i, name in enumerate(LINKS, 1):
            link = self.robot.find(f"link[@name='{name}']")
            original = self.source.find(f"link[@name='{name}']")
            for tag in ("inertial/origin", "inertial/mass", "inertial/inertia",
                        "visual/origin", "collision/origin"):
                self.assertEqual(link.find(tag).attrib, original.find(tag).attrib)
            for tag, suffix in (("visual", "glb"), ("collision", "STL")):
                mesh = link.find(f"{tag}/geometry/mesh")
                self.assertEqual(mesh.get("filename"), f"package://gsr/meshes/{name}.{suffix}")
            path = f"joint[@name='joint_{i}']"
            joint = self.robot.find(path)
            self.assertEqual(joint.get("type"), "fixed" if i == 8 else "revolute")
            for tag in ("parent", "child", "origin", "axis"):
                self.assertEqual(joint.find(tag).attrib, self.source.find(path + "/" + tag).attrib)
        self.assertIsNone(self.robot.find("link[@name='link_8']/visual"))

    def test_embedded_glb(self):
        for name in LINKS + ["gsr"]:
            data = (ROOT / ("gsr.glb" if name == "gsr" else f"meshes/{name}.glb")).read_bytes()
            magic, version, size, length, kind = struct.unpack_from("<4sIII4s", data)
            self.assertEqual((magic, version, size, kind), (b"glTF", 2, len(data), b"JSON"))
            doc = json.loads(data[20:20 + length])
            expected = LINKS if name == "gsr" else [name]
            self.assertCountEqual([n["name"] for n in doc["nodes"]], expected)
            self.assertTrue(doc["images"])
            for image in doc["images"]:
                self.assertIn("bufferView", image)
            self.assertTrue(all("uri" not in b for b in doc["buffers"]))
            for node in doc["nodes"]:
                link = node["name"]
                if name != "gsr":
                    self.assertFalse({"matrix", "translation", "rotation", "scale"} & node.keys())
                parts = doc["meshes"][node["mesh"]]["primitives"]
                actual = glb_faces(doc, memoryview(data)[28 + length:], parts)
                original = stl_faces(ROOT / f"meshes/{link}.STL")
                self.assertEqual(len(original - actual), 0, f"{link} missing faces")
                self.assertEqual(len(actual - original), 0, f"{link} unexpected faces")
                materials = {}
                for part in parts:
                    self.assertTrue({"NORMAL", "POSITION", "TEXCOORD_0"} <= part["attributes"].keys())
                    m = doc["materials"][part["material"]]
                    materials[m["name"]] = m
                self.assertIn("normalTexture", materials["GSR_RAL9003_Matte"])
                self.assertEqual("GSR_Status_LED" in materials, link == "link_6")
                if link == "link_6":
                    led = materials["GSR_Status_LED"]
                    self.assertEqual(led.get("emissiveFactor", [0, 0, 0]), [0, 0, 0])
                    self.assertIn("baseColorTexture", led["pbrMetallicRoughness"])

    @unittest.skipUnless(yaml, "Install PyYAML to check GSR configuration")
    def test_driver_bindings_and_limits(self):
        robot = read_yaml("robot.yaml")
        self.assertEqual((robot["base_link"], robot["tip_link"]), ("base_link", "link_8"))
        self.assertEqual(robot["urdf"], "robot.urdf")
        self.assertEqual(robot["master_config"], robot["master_type"] + ".yaml")
        devices = read_yaml(robot["hardware_config"])["hardware"]
        drivers = {d["joint_name"]: d for d in devices if d["type"] == "driver"}
        self.assertEqual((len(drivers), len(devices)), (7, 8))
        for joint in self.robot.findall("joint[@type='revolute']"):
            name = joint.get("name")
            source = self.source.find(f"joint[@name='{name}']/hardware")
            driver = drivers[name]
            self.assertEqual(driver["id"], int(source.get("id")))
            limits = {k: float(v) for k, v in source.find("limit").items()}
            self.assertEqual(driver["limit"], limits)
            for key in ("lower", "upper", "velocity", "effort"):
                self.assertEqual(float(joint.find("limit").get(key)),
                                 limits["vel" if key == "velocity" else key])
            transform = driver["transform"]
            self.assertNotIn("cnt_per_unit", transform)
            self.assertEqual(transform["pos_per_unit"], float(source.find("transform").get("cnt_per_unit")))
        ft = next(d for d in devices if d["type"] == "ft_sensor")
        self.assertEqual(ft["id"], 7)
        self.assertNotIn("joint_name", ft)
        self.assertEqual(ft["inputs"], dict(zip("fx fy fz tx ty tz".split(), "Fx Fy Fz Mx My Mz".split())))

    @unittest.skipUnless(yaml, "Install PyYAML to check GSR configuration")
    def test_master_and_process_image(self):
        ecm = read_yaml("ecm.yaml")["master"]
        igh = read_yaml("igh.yaml")
        config = ET.parse(ROOT / ecm["eni"]).find("Config")
        self.assertEqual(igh["version"], 2)
        self.assertEqual(ecm["license"], "")
        for master in (ecm, igh["master"]):
            self.assertEqual(master["id"], read_yaml("robot.yaml")["ecat_id"])
            self.assertEqual(master["cycle"], int(config.findtext("Cyclic/CycleTime")))
            self.assertEqual(master["state"], "preop")
        hardware = {d["id"]: d for d in read_yaml("hardware.yaml")["hardware"]}
        self.assertEqual(len(igh["slaves"]), len(config.findall("Slave")))
        self.assertEqual(sum(s["dc_ref"] for s in igh["slaves"]), 1)
        for i, slave in enumerate(igh["slaves"]):
            eni = config.findall("Slave")[i]
            self.assertEqual(slave["id"], i)
            self.assertEqual(slave["name"], eni.findtext("Info/Name"))
            self.assertEqual(slave["dc_ref"], eni.findtext("DC/ReferenceClock") == "1")
            commands = [e for e in eni.findall(".//CoE/InitCmds/InitCmd")
                        if int(e.findtext("Index")) >= 0x2000]
            self.assertEqual(len(commands), len(slave["init_commands"]))
            for source, command in zip(commands, slave["init_commands"]):
                self.assertEqual(int(source.findtext("Index")), command["index"])
                self.assertEqual(int(source.findtext("SubIndex")), command["sub_index"])
                raw = bytes.fromhex(source.findtext("Data"))
                self.assertEqual(int.from_bytes(raw, "little"), command["value"])
            for sm, direction, group in ((2, "Rx", "outputs"), (3, "Tx", "inputs")):
                data = eni.find("ProcessData")
                pdos = slave[direction.lower() + "_pdos"]
                self.assertEqual([p["index"] for p in pdos],
                                 [int(e.text) for e in data.findall(f"Sm{sm}/Pdo")])
                names = []
                for pdo in pdos:
                    active = data.find(f"{direction}Pdo[@Sm='{sm}'][Index='#x{pdo['index']:04x}']")
                    self.assertIsNotNone(active)
                    self.assertEqual(pdo["entries"], [
                        dict(name=e.findtext("Name"), index=int(e.findtext("Index")[2:], 16),
                             sub_index=int(e.findtext("SubIndex")), bit_length=int(e.findtext("BitLen")))
                        for e in active.findall("Entry")
                    ])
                    names.extend((e["name"], e["bit_length"]) for e in pdo["entries"])
                prefix = slave["name"] + "."
                process = config.findall(f"ProcessImage/{group.title()}/Variable")
                self.assertEqual(names, [
                    (v.findtext("Name").split(".")[-1], int(v.findtext("BitSize")))
                    for v in process if v.findtext("Name").startswith(prefix)
                ])
                self.assertTrue(set(hardware[i].get(group, {}).values()) <= dict(names).keys())
