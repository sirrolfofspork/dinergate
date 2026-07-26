import csv, sys
from pathlib import Path
TOOLS=Path(__file__).resolve().parents[1]/"tools"; sys.path.insert(0,str(TOOLS))
from validate_config import validate
from generate_urdf import build
from gait_lab import generate
from common import load_json

def test_config(): validate()
def test_urdf():
    root=build().getroot(); joints={j.attrib["name"] for j in root.findall("joint")}; links={l.attrib["name"] for l in root.findall("link")}
    assert len({j for j in joints if j.endswith("_hip_joint")})==4
    assert {"base_link","camera_link","imu_link"} <= links

def test_gaits_bounded():
    gaits=load_json("gaits.json")["patterns"]; d=load_json("joint_limits.json")["defaults"]
    for gait in gaits:
        rows=list(csv.DictReader(generate(gait,.2,.02).open(encoding="utf-8")))
        assert rows
        assert all(float(d["lower"]) <= float(r["target_position_rad"]) <= float(d["upper"]) for r in rows)
