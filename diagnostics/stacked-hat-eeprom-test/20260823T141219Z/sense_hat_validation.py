#!/usr/bin/env python3
"""Capture Sense HAT userspace values without LED or actuator access."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import platform
import time


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def call(label, units, function):
    started = timestamp()
    try:
        value = function()
        return {"label": label, "timestamp_utc": started, "success": True, "units": units, "value": value, "error": None}
    except Exception as exc:
        return {
            "label": label,
            "timestamp_utc": started,
            "success": False,
            "units": units,
            "value": None,
            "error": {"type": type(exc).__name__, "text": str(exc), "errno": getattr(exc, "errno", None)},
        }


def main() -> None:
    report = {
        "timestamp_utc": timestamp(),
        "kernel": platform.release(),
        "safety": {
            "sense_hat_led_writes": False,
            "pca9685_access": False,
            "servo_writes": False,
            "servo_v_plus_required": False,
        },
        "construction": None,
        "samples": [],
    }
    try:
        from sense_hat import SenseHat  # type: ignore[import-not-found]

        sense = SenseHat()
        report["construction"] = {"success": True, "error": None}
    except Exception as exc:
        report["construction"] = {
            "success": False,
            "error": {"type": type(exc).__name__, "text": str(exc), "errno": getattr(exc, "errno", None)},
        }
        print(json.dumps(report, indent=2, sort_keys=True))
        return

    for sample_index in range(5):
        sample = {
            "sample_index": sample_index,
            "timestamp_utc": timestamp(),
            "readings": [
                call("accelerometer_raw", "g", sense.get_accelerometer_raw),
                call("gyroscope_raw", "rad/s", sense.get_gyroscope_raw),
                call("magnetometer_raw", "microtesla", sense.get_compass_raw),
                call("orientation", "degrees", sense.get_orientation),
                call("temperature_from_humidity", "degC", sense.get_temperature_from_humidity),
                call("temperature_from_pressure", "degC", sense.get_temperature_from_pressure),
                call("humidity", "percent_RH", sense.get_humidity),
                call("pressure", "mbar", sense.get_pressure),
            ],
        }
        accel = next(item for item in sample["readings"] if item["label"] == "accelerometer_raw")
        if accel["success"] and isinstance(accel["value"], dict):
            vector = accel["value"]
            accel["vector_norm_g"] = math.sqrt(sum(float(vector[axis]) ** 2 for axis in ("x", "y", "z")))
        report["samples"].append(sample)
        if sample_index < 4:
            time.sleep(0.2)

    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
