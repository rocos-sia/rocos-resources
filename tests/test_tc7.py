"""TC7-R3 offline model, backend and simulation checks."""

import json
from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET

try:
    import yaml
except ImportError:
    yaml = None

try:
    import mujoco as mj
    import numpy as np
except ImportError:
    mj = None


ROOT = Path(__file__).resolve().parents[1] / "config/robots/techsoft_tc7_r3"
URDF = ET.parse(ROOT / "robot.urdf")
PDO_FIELDS = {
    0x6041: "status_word", 0x6064: "position_actual_value",
    0x606C: "velocity_actual_value", 0x6077: "torque_actual_value",
    0x6040: "control_word", 0x6060: "mode_of_operation",
    0x607A: "target_position", 0x60FF: "target_velocity", 0x6071: "target_torque",
}


def config(name):
    return yaml.safe_load((ROOT / name).read_bytes())


class Tc7Tests(unittest.TestCase):
    def test_link_frames_and_visual_faces(self):
        source = ET.parse(ROOT / "source/robot.urdf")
        self.assertFalse(URDF.findall(".//hardware"))
        for joint, old in zip(URDF.findall("joint"), source.findall("joint"), strict=True):
            self.assertEqual(joint.attrib, old.attrib)
            for key in ("origin", "parent", "child", "axis"):
                self.assertEqual(joint.find(key).attrib, old.find(key).attrib)
        for link in URDF.findall("link"):
            old = source.find(f"link[@name='{link.get('name')}']")
            for key in ("inertial/origin", "inertial/mass", "inertial/inertia",
                        "visual/origin", "collision/origin"):
                self.assertEqual(link.find(key).attrib, old.find(key).attrib)
            name = Path(old.find("collision/geometry/mesh").get("filename")).name
            uri = f"package://{ROOT.name}/meshes/{name}"
            self.assertEqual(link.find("collision/geometry/mesh").get("filename"), uri)
            self.assertEqual(link.find("visual/geometry/mesh").get("filename"), uri[:-3] + "glb")
            stl = ROOT / "meshes" / name
            raw = stl.with_suffix(".glb").read_bytes()
            length, = struct.unpack_from("<I", raw, 12)
            doc = json.loads(raw[20:20 + length])
            self.assertEqual(doc["scenes"][doc["scene"]]["extras"]["rocosUpAxis"], "Z")
            self.assertEqual(set(doc["nodes"][0]), {"mesh", "name"})
            self.assertTrue(doc["images"])
            self.assertTrue(all("bufferView" in im for im in doc["images"]))
            data = memoryview(raw)[28 + length:]

            def read(index, fmt):
                acc = doc["accessors"][index]
                view = doc["bufferViews"][acc["bufferView"]]
                offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
                stride = view.get("byteStride", struct.calcsize(fmt))
                return [struct.unpack_from(fmt, data, offset + i * stride) for i in range(acc["count"])]

            faces = []
            for part in doc["meshes"][0]["primitives"]:
                attrs = part["attributes"]
                self.assertTrue({"NORMAL", "TEXCOORD_0"} <= attrs.keys())
                points = read(attrs["POSITION"], "<3f")
                idx = part["indices"]
                fmt = {5121: "<B", 5123: "<H", 5125: "<I"}[doc["accessors"][idx]["componentType"]]
                coords = (x for i, in read(idx, fmt) for x in points[i])
                faces.extend(zip(*[coords] * 9, strict=True))
            self.assertCountEqual(faces, struct.iter_unpack("<12x9f2x", stl.read_bytes()[84:]))

    @unittest.skipUnless(yaml, "PyYAML required")
    def test_backend_bindings_and_process_image(self):
        robot = config("robot.yaml")
        self.assertEqual(robot["schema_version"], 1)
        self.assertEqual(robot["name"], URDF.getroot().get("name"))
        self.assertEqual(robot["urdf"], "robot.urdf")
        joints = URDF.findall("joint")
        self.assertEqual(robot["base_link"], joints[0].find("parent").get("link"))
        self.assertEqual(robot["tip_link"], joints[-1].find("child").get("link"))
        self.assertEqual((robot["master_type"], robot["master_config"]), ("igh", "igh.yaml"))
        igh = config(robot["master_config"])
        ecm = config("ecm.yaml")["master"]
        self.assertEqual(set(ecm), set("id eni duration cycle verbose cpuidx perf sp log dcmmode "
                                       "ctloff link instance mode state license maxbusslaves mbxsrv".split()))
        self.assertEqual(ecm["license"], "")
        self.assertEqual(igh["version"], 2)
        self.assertEqual(set(igh), {"version", "master", "slaves"})
        self.assertEqual(set(igh["master"]), set("id duration cycle verbose cpuidx state dc "
                                                "preop_timeout_ms state_timeout_ms pdo_config_attempts".split()))
        self.assertEqual(igh["slaves"], config("source/tc7_pdo.yaml")["slaves"])
        self.assertEqual(igh["master"]["dc"], "on")
        self.assertEqual([s["id"] for s in igh["slaves"] if s["dc_ref"]], [0])
        for master in (ecm, igh["master"]):
            self.assertEqual((master["id"], master["cycle"], master["state"]),
                             (robot["ecat_id"], 1000, "preop"))
        eni = ET.parse(ROOT / ecm["eni"]).find("Config")
        self.assertEqual(eni.findtext("Cyclic/CycleTime"), "1000")
        drivers = config(robot["hardware_config"])["hardware"]
        backup = config("ecm/hardware.yaml")["hardware"]
        self.assertEqual(len(igh["slaves"]), len(joints))
        for group in (drivers, backup):
            self.assertEqual(len(group), 7)
            self.assertEqual({d["type"] for d in group}, {"driver"})
        drivers = {d["id"]: d for d in drivers}
        backup = {d["id"]: d for d in backup}
        old = ET.parse(ROOT / "source/robot.urdf")
        for i, (station, slave) in enumerate(zip(igh["slaves"], eni.findall("Slave"), strict=True)):
            self.assertEqual(station["id"], i)
            self.assertEqual(slave.findtext("DC/CycleTime0"), "1000000")
            self.assertEqual(int(slave.findtext("Info/PhysAddr")), 1001 + i)
            self.assertEqual(drivers[i]["transform"], backup[i]["transform"])
            self.assertEqual(drivers[i]["limit"], backup[i]["limit"])
            for drive in (drivers[i], backup[i]):
                self.assertEqual(drive["joint_name"], f"joint_{i+1}")
                limit = URDF.find(f"joint[@name='joint_{i+1}']/limit")
                for key in ("lower", "upper", "velocity", "effort"):
                    field = "vel" if key == "velocity" else key
                    self.assertEqual(drive["limit"][field], float(limit.get(key)))
                transform = old.find(f"joint[@name='joint_{i+1}']/hardware/transform")
                self.assertNotIn("cnt_per_unit", drive["transform"])
                for key in ("pos_per_unit", "vel_per_unit", "torque_per_unit", "ratio"):
                    src = "cnt_per_unit" if key == "pos_per_unit" else key
                    self.assertEqual(drive["transform"][key], float(transform.get(src)))
            for tag, pdo, sm in (("inputs", "TxPdo", "Sm3"), ("outputs", "RxPdo", "Sm2")):
                ig, = station[pdo[:2].lower() + "_pdos"]
                self.assertEqual({PDO_FIELDS[e["index"]]: e["name"] for e in ig["entries"]}, drivers[i][tag])
                pd = slave.find("ProcessData")
                index = int(pd.findtext(sm + "/Pdo"))
                self.assertEqual(ig["index"], index)
                active, = [p for p in pd.findall(pdo) if int(p.findtext("Index")[2:], 16) == index]
                entries = active.findall("Entry")
                self.assertEqual({PDO_FIELDS[int(e.findtext("Index")[2:], 16)]: e.findtext("Name")
                                  for e in entries}, backup[i][tag])
                # The same dictionary objects appear in a different Rx order on ECM.
                self.assertCountEqual([(e["index"], e["sub_index"], e["bit_length"]) for e in ig["entries"]],
                                      [(int(e.findtext("Index")[2:], 16), int(e.findtext("SubIndex")),
                                        int(e.findtext("BitLen"))) for e in entries])
                prefix = slave.findtext("Info/Name") + "." + active.findtext("Name") + "."
                variables = eni.findall(f"ProcessImage/{tag.title()}/Variable")
                mapped = [v for v in variables if v.findtext("Name").startswith(prefix)]
                channel = pd.find("Recv" if tag == "inputs" else "Send")
                start = offset = int(channel.findtext("BitStart"))
                for v, e in zip(mapped, entries, strict=True):
                    self.assertEqual(int(v.findtext("BitOffs")), offset)
                    self.assertEqual(v.findtext("Name"), prefix + e.findtext("Name"))
                    self.assertEqual(v.findtext("BitSize"), e.findtext("BitLen"))
                    self.assertEqual(v.findtext("DataType"), e.findtext("DataType"))
                    offset += int(e.findtext("BitLen"))
                self.assertEqual(offset - start, int(channel.findtext("BitLength")))

    @unittest.skipUnless(mj and yaml, "MuJoCo, NumPy and PyYAML required")
    def test_simulation(self):
        sim = config("mjcf/mujoco.yaml")
        master = config("master.yaml")["master"]
        self.assertEqual(sim["ecat_id"], master["id"])
        self.assertEqual(sim["cycle_time_us"], master["cycle"])
        self.assertTrue((ROOT / "mjcf" / sim["hardware_config"]).samefile(ROOT / "hardware.yaml"))
        model = mj.MjModel.from_xml_path(str(ROOT / "mjcf" / sim["model"]))
        self.assertEqual((model.nq, model.nv, model.nu), (7, 7, 7))
        self.assertAlmostEqual(model.opt.timestep * 1e6, sim["cycle_time_us"])
        for i, j in enumerate(URDF.findall("joint")):
            self.assertEqual(model.joint(i).name, j.get("name"))
            self.assertEqual(model.actuator_trnid[i, 0], i)
            limits = [float(j.find("limit").get(k)) for k in ("lower", "upper")]
            np.testing.assert_allclose(model.jnt_range[i], limits)
            np.testing.assert_allclose(model.actuator_ctrlrange[i], limits)
            np.testing.assert_allclose(model.jnt_axis[i], np.fromstring(j.find("axis").get("xyz"), sep=" "))
            force = float(j.find("limit").get("effort"))
            np.testing.assert_allclose(model.actuator_forcerange[i], [-force, force])
        data = mj.MjData(model)
        mj.mj_forward(model, data)
        np.testing.assert_allclose(data.site("flange").xpos, [0, 0, 1.0686], atol=1e-6)
        target = model.key("display").qpos
        for step in range(4000):
            t = min(step / 3000, 1)
            data.ctrl[:] = target * t**3 * (10 - 15*t + 6*t**2)
            mj.mj_step(model, data)
            self.assertEqual(data.ncon, 0)
        np.testing.assert_allclose(data.qpos, target, atol=.001)
