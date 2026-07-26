"""Generate deterministic joint-target telemetry."""
from __future__ import annotations
import argparse, csv, math
from common import OUTPUT_DIR, load_json
from validate_config import validate

def generate(gait: str, duration: float, dt: float, amplitude=None, frequency=None):
    validate()
    gaits, limits = load_json("gaits.json"), load_json("joint_limits.json")
    if gait not in gaits["patterns"]:
        raise ValueError(f"Unknown gait {gait!r}")
    amp = float(amplitude if amplitude is not None else gaits["defaults"]["amplitude"])
    freq = float(frequency if frequency is not None else gaits["defaults"]["frequency"])
    if min(duration, dt, amp, freq) <= 0:
        raise ValueError("duration, dt, amplitude, and frequency must be positive")
    d = limits["defaults"]
    neutral, lower, upper = float(d["neutral"]), float(d["lower"]), float(d["upper"])
    if neutral-amp < lower or neutral+amp > upper:
        raise ValueError("Amplitude exceeds joint limits")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / f"gait_{gait}.csv"
    omega = 2*math.pi*freq
    with out.open("w", newline="", encoding="utf-8") as fh:
        fields = ["time_s","gait","joint","phase_rad","target_position_rad","target_velocity_rad_s"]
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader()
        for i in range(int(duration/dt)+1):
            t = i*dt
            for joint, phase in gaits["patterns"][gait].items():
                direction = float(limits["joints"][joint]["direction"])
                angle = neutral + direction*amp*math.sin(omega*t+float(phase))
                velocity = direction*amp*omega*math.cos(omega*t+float(phase))
                w.writerow({"time_s": f"{t:.6f}", "gait": gait, "joint": joint, "phase_rad": f"{float(phase):.9f}", "target_position_rad": f"{angle:.9f}", "target_velocity_rad_s": f"{velocity:.9f}"})
    return out

def main():
    p=argparse.ArgumentParser(); p.add_argument("--gait",default="diagonal_pairs"); p.add_argument("--duration",type=float,default=4); p.add_argument("--dt",type=float,default=.02); p.add_argument("--amplitude",type=float); p.add_argument("--frequency",type=float)
    a=p.parse_args(); print(generate(a.gait,a.duration,a.dt,a.amplitude,a.frequency))
if __name__ == "__main__": main()
