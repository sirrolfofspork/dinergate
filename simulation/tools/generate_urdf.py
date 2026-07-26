"""Generate a simple Dinergate V0 URDF blockout."""
from __future__ import annotations
import xml.etree.ElementTree as ET
from common import ROOT, load_json
from validate_config import validate

def inertia_box(m: float, x: float, y: float, z: float) -> dict[str, float]:
    return {"ixx": m*(y*y+z*z)/12, "iyy": m*(x*x+z*z)/12, "izz": m*(x*x+y*y)/12, "ixy": 0, "ixz": 0, "iyz": 0}

def add_box_link(robot, name, size, mass, origin_z=0.0):
    link = ET.SubElement(robot, "link", {"name": name})
    for tag in ("visual", "collision"):
        node = ET.SubElement(link, tag)
        ET.SubElement(node, "origin", {"xyz": f"0 0 {origin_z}", "rpy": "0 0 0"})
        geom = ET.SubElement(node, "geometry")
        ET.SubElement(geom, "box", {"size": " ".join(str(v) for v in size)})
    inertial = ET.SubElement(link, "inertial")
    ET.SubElement(inertial, "origin", {"xyz": f"0 0 {origin_z}", "rpy": "0 0 0"})
    ET.SubElement(inertial, "mass", {"value": str(mass)})
    ET.SubElement(inertial, "inertia", {k: str(v) for k,v in inertia_box(mass,*size).items()})

def add_fixed(robot, name, xyz):
    ET.SubElement(robot, "link", {"name": name})
    joint = ET.SubElement(robot, "joint", {"name": f"base_link_to_{name}", "type": "fixed"})
    ET.SubElement(joint, "parent", {"link": "base_link"})
    ET.SubElement(joint, "child", {"link": name})
    ET.SubElement(joint, "origin", {"xyz": " ".join(str(v) for v in xyz), "rpy": "0 0 0"})

def build() -> ET.ElementTree:
    validate()
    dims, limits, masses = load_json("dimensions.json"), load_json("joint_limits.json"), load_json("mass_properties.json")
    robot = ET.Element("robot", {"name": "dinergate_v0"})
    b, l = dims["body"], dims["legs"]
    add_box_link(robot, "base_link", (b["length"],b["width"],b["height"]), masses["body"]["mass"])
    hips = {
      "front_left": (dims["hips"]["front_x"],dims["hips"]["left_y"],dims["hips"]["z"]),
      "front_right": (dims["hips"]["front_x"],dims["hips"]["right_y"],dims["hips"]["z"]),
      "rear_left": (dims["hips"]["rear_x"],dims["hips"]["left_y"],dims["hips"]["z"]),
      "rear_right": (dims["hips"]["rear_x"],dims["hips"]["right_y"],dims["hips"]["z"])}
    d = limits["defaults"]
    for prefix, xyz in hips.items():
        link_name, joint_name = f"{prefix}_leg_link", f"{prefix}_hip_joint"
        add_box_link(robot, link_name, (l["thickness"],l["width"],l["length"]), masses["leg"]["mass"], -l["length"]/2)
        joint = ET.SubElement(robot, "joint", {"name": joint_name, "type": "revolute"})
        ET.SubElement(joint, "parent", {"link": "base_link"})
        ET.SubElement(joint, "child", {"link": link_name})
        ET.SubElement(joint, "origin", {"xyz": " ".join(str(v) for v in xyz), "rpy": "0 0 0"})
        ET.SubElement(joint, "axis", {"xyz": "0 1 0"})
        ET.SubElement(joint, "limit", {k: str(d[k]) for k in ("lower","upper","effort","velocity")})
        ET.SubElement(joint, "dynamics", {"damping": "0.02", "friction": "0.01"})
    add_fixed(robot, "camera_link", tuple(dims["camera"][k] for k in ("x","y","z")))
    add_fixed(robot, "imu_link", tuple(dims["imu"][k] for k in ("x","y","z")))
    ET.indent(robot, space="  ")
    return ET.ElementTree(robot)

if __name__ == "__main__":
    out = ROOT / "simulation/models/dinergate_v0/dinergate_v0.urdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    build().write(out, encoding="utf-8", xml_declaration=True)
    print(f"Wrote {out}")
