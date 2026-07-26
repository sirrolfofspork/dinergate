"""Validate Dinergate simulation configuration."""
from __future__ import annotations
import math
from common import load_json
JOINT_NAMES = {"front_left_hip_joint", "front_right_hip_joint", "rear_left_hip_joint", "rear_right_hip_joint"}

def validate() -> None:
    dims = load_json("dimensions.json")
    limits = load_json("joint_limits.json")
    masses = load_json("mass_properties.json")
    gaits = load_json("gaits.json")
    for section, keys in {"body": ("length", "width", "height"), "legs": ("length", "width", "thickness")}.items():
        for key in keys:
            if float(dims[section][key]) <= 0:
                raise ValueError(f"{section}.{key} must be positive")
    d = limits["defaults"]
    lower, upper, neutral = float(d["lower"]), float(d["upper"]), float(d["neutral"])
    if not lower < upper:
        raise ValueError("Joint lower limit must be less than upper limit")
    if not lower <= neutral <= upper:
        raise ValueError("Joint neutral must lie within limits")
    if set(limits["joints"]) != JOINT_NAMES:
        raise ValueError("Joint set must match four Dinergate hips")
    if float(masses["body"]["mass"]) <= 0 or float(masses["leg"]["mass"]) <= 0:
        raise ValueError("Masses must be positive")
    amplitude = float(gaits["defaults"]["amplitude"])
    if amplitude <= 0 or amplitude > min(upper-neutral, neutral-lower):
        raise ValueError("Default amplitude exceeds joint travel")
    if float(gaits["defaults"]["frequency"]) <= 0:
        raise ValueError("Frequency must be positive")
    for name, phases in gaits["patterns"].items():
        if set(phases) != JOINT_NAMES:
            raise ValueError(f"{name} does not define all joints")
        if not all(math.isfinite(float(v)) for v in phases.values()):
            raise ValueError(f"{name} contains non-finite phase")

if __name__ == "__main__":
    validate()
    print("Dinergate simulation configuration is valid.")
