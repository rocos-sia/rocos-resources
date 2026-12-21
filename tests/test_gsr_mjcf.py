"""Static GSR checks plus optional MuJoCo physics tests (no display or fieldbus)."""

import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

try:
    import mujoco as mj
    import numpy as np
except ImportError:
    mj = None

try:
    import yaml
except ImportError:
    yaml = None


ROOT = Path(__file__).resolve().parents[1] / "config/robots/gsr"
MJCF = ROOT / "mjcf"
LINKS = ["base_link"] + [f"link_{i}" for i in range(1, 8)]


class ModelTests(unittest.TestCase):
    def test_link_frames_inertias_and_limits(self):
        source = ET.parse(ROOT / "robot.urdf")
        model = ET.parse(MJCF / "gsr.xml")
        actuators = model.findall("actuator/position")
        self.assertEqual(len(actuators), 7)
        for name in LINKS:
            link = source.find(f"link[@name='{name}']/inertial")
            body = model.find(f".//body[@name='{name}']")
            inertia = body.find("inertial")
            self.assertEqual(inertia.get("mass"), link.find("mass").get("value"))
            self.assertEqual(inertia.get("pos"), link.find("origin").get("xyz"))
            fields = "ixx iyy izz ixy ixz iyz".split()
            self.assertEqual(inertia.get("fullinertia").split(),
                             [link.find("inertia").get(k) for k in fields])
            self.assertEqual(body.find("geom[@class='collision']").get("mesh"), name)
        for joint in source.findall("joint"):
            parent, child = [joint.find(tag).get("link") for tag in ("parent", "child")]
            body = model.find(f".//body[@name='{parent}']/body[@name='{child}']")
            origin = joint.find("origin")
            self.assertEqual(body.get("pos"), origin.get("xyz"))
            roll, pitch, yaw = map(float, origin.get("rpy").split())
            self.assertEqual((pitch, yaw), (0, 0))
            quat = (math.cos(roll / 2), math.sin(roll / 2), 0, 0)
            for a, b in zip(map(float, body.get("quat").split()), quat, strict=True):
                self.assertAlmostEqual(a, b)
            if joint.get("type") == "fixed":
                self.assertIsNone(body.find("joint"))
                self.assertIsNone(body.find("geom"))
                continue
            name = joint.get("name")
            hinge = body.find("joint")
            self.assertEqual(hinge.get("name"), name)
            expected = [float(joint.find("limit").get(k)) for k in ("lower", "upper")]
            self.assertEqual(list(map(float, hinge.get("range").split())), expected)
            actuator = next(a for a in actuators if a.get("joint") == name)
            self.assertEqual(list(map(float, actuator.get("ctrlrange").split())), expected)

    @unittest.skipUnless(yaml, "PyYAML required for simulation startup config")
    def test_simulator_entrypoint(self):
        config = yaml.safe_load((MJCF / "mujoco.yaml").read_text(encoding="utf-8"))
        robot = yaml.safe_load((ROOT / "robot.yaml").read_text(encoding="utf-8"))
        self.assertEqual(config["ecat_id"], robot["ecat_id"])
        self.assertTrue((MJCF / config["hardware_config"]).samefile(ROOT / robot["hardware_config"]))
        scene = ET.parse(MJCF / config["model"])
        self.assertEqual(scene.find("include").get("file"), "gsr.xml")
        timestep = ET.parse(MJCF / "gsr.xml").find("option").get("timestep")
        self.assertEqual(float(timestep) * 1e6, config["cycle_time_us"])


@unittest.skipUnless(mj, "MuJoCo Python package required for dynamic tests")
class SimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = mj.MjModel.from_xml_path(str(MJCF / "scene.xml"))

    def setUp(self):
        self.d = mj.MjData(self.m)

    def test_all_limit_stops_and_control_clamps(self):
        m, d = self.m, self.d
        self.assertEqual((m.nq, m.nv, m.nu), (7, 7, 7))
        np.testing.assert_array_equal(m.actuator_ctrlrange, m.jnt_range)
        self.assertTrue(m.jnt_limited.all() and m.actuator_ctrllimited.all())
        for i in range(m.njnt):
            self.assertEqual(m.joint(i).name, f"joint_{i + 1}")
            self.assertEqual(m.actuator_trnid[i, 0], i)
            np.testing.assert_allclose(m.jnt_axis[i], [0, 0, 1])
            for direction, end in zip((-1, 1), m.jnt_range[i]):
                mj.mj_resetData(m, d)
                d.qpos[i] = end + direction * 0.01
                d.ctrl[i] = d.qpos[i]
                mj.mj_forward(m, d)
                stops = d.efc_id[d.efc_type == mj.mjtConstraint.mjCNSTR_LIMIT_JOINT]
                self.assertIn(i, stops)
                self.assertLess(direction * d.qfrc_actuator[i], 0)

    def test_visual_alignment_and_materials(self):
        m, d = self.m, self.d
        led = m.material("GSR_Status_LED").id
        self.assertEqual(m.mat_emission[led], 0)
        self.assertEqual(m.geom_matid[m.geom("link_6_led").id], led)
        self.assertEqual(np.count_nonzero(m.geom_matid == led), 1)
        self.assertEqual(m.nsensor, 2)
        for key in ("home", "display"):
            mj.mj_resetDataKeyframe(m, d, m.key(key).id)
            mj.mj_forward(m, d)
            self.assertEqual(d.ncon, 0)
            np.testing.assert_allclose(d.site("tcp").xpos, d.body("link_7").xpos)
            for name in LINKS:
                groups = {2: [], 3: []}
                for i in np.flatnonzero(m.geom_bodyid == m.body(name).id):
                    group = m.geom_group[i]
                    mask = (m.geom_contype[i], m.geom_conaffinity[i])
                    self.assertEqual(mask, (0, 0) if group == 2 else (2, 1))
                    mesh = m.geom_dataid[i]
                    start, count = m.mesh_vertadr[mesh], m.mesh_vertnum[mesh]
                    vertices = m.mesh_vert[start:start + count]
                    groups[group].append(vertices @ d.geom_xmat[i].reshape(3, 3).T + d.geom_xpos[i])
                hull, = groups[3]
                visual = np.vstack(groups[2])
                for bound in (np.min, np.max):
                    np.testing.assert_allclose(bound(visual, axis=0), bound(hull, axis=0),
                                               atol=1e-6, rtol=0, err_msg=name)

    def test_floor_contact_inside_joint_limits(self):
        m, d = self.m, self.d
        for angle, expected in [(-1.75, set()), (-1.76, {"link_7_collision"}),
                                (1.86, set()), (1.87, {"link_5_collision", "link_6_collision"})]:
            d.qpos[1] = angle
            d.ctrl[:] = d.qpos
            mj.mj_forward(m, d)
            contacts = set()
            for c in d.contact:
                pair = {m.geom(c.geom1).name, m.geom(c.geom2).name}
                self.assertIn("floor", pair)
                contacts.update(pair - {"floor"})
            self.assertEqual(contacts, expected)

    def test_smooth_motion(self):
        m, d = self.m, self.d
        goal = m.key("display").qpos
        for step in range(4000):
            t = min(step / 3000, 1)
            d.ctrl[:] = goal * (10*t**3 - 15*t**4 + 6*t**5)
            mj.mj_step(m, d)
            self.assertEqual(d.ncon, 0)
            self.assertTrue(np.all(d.qpos >= m.jnt_range[:, 0]))
            self.assertTrue(np.all(d.qpos <= m.jnt_range[:, 1]))
            self.assertLess(np.max(np.abs(d.qvel)), 3.0)
        self.assertFalse(d.warning.number.any())
        self.assertTrue(np.isfinite(d.sensordata).all())
        np.testing.assert_allclose(d.qpos, goal, atol=0.002)
