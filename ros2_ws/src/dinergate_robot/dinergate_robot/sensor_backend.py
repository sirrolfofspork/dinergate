"""Hardware-safe sensor abstraction for Dinergate.

This module deliberately keeps Sense HAT access behind a small interface so ROS 2
nodes can run against deterministic mock data on development hosts and switch to
real hardware only when `use_mock_hardware` is false on the Raspberry Pi.

Pressure is read through Linux IIO when available because Ubuntu's kernel driver
can bind the Sense HAT LPS25H pressure sensor, which makes
``SenseHat.get_pressure()`` fail with ``Pressure Init Failed``. Reading IIO sysfs
is non-actuating and avoids unbinding kernel drivers during normal operation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional, Protocol

G_TO_MPS2 = 9.80665


@dataclass(frozen=True)
class Vector3:
    """Three-axis sensor vector."""

    x: float
    y: float
    z: float

    @classmethod
    def from_mapping(cls, values: Mapping[str, float]) -> "Vector3":
        return cls(float(values["x"]), float(values["y"]), float(values["z"]))


@dataclass(frozen=True)
class OrientationEuler:
    """Sense HAT orientation in degrees."""

    roll: float
    pitch: float
    yaw: float

    @classmethod
    def from_mapping(cls, values: Mapping[str, float]) -> "OrientationEuler":
        return cls(
            roll=float(values["roll"]),
            pitch=float(values["pitch"]),
            yaw=float(values["yaw"]),
        )


@dataclass(frozen=True)
class SensorSnapshot:
    """One coherent read from the local sensor backend."""

    temperature_c: float
    humidity_pct: float
    pressure_hpa: Optional[float]
    orientation_deg: OrientationEuler
    accelerometer_g: Vector3
    gyroscope_rad_s: Vector3
    compass_raw: Vector3


class SensorBackend(Protocol):
    """Common interface for mock and hardware sensor backends."""

    def read(self) -> SensorSnapshot:
        """Return the latest sensor sample."""
        ...


class SenseHatLike(Protocol):
    """Subset of the Sense HAT API used by Dinergate."""

    def get_temperature(self) -> float: ...

    def get_humidity(self) -> float: ...

    def get_pressure(self) -> float: ...

    def get_orientation(self) -> Mapping[str, float]: ...

    def get_accelerometer_raw(self) -> Mapping[str, float]: ...

    def get_gyroscope_raw(self) -> Mapping[str, float]: ...

    def get_compass_raw(self) -> Mapping[str, float]: ...


class MockSensorBackend:
    """Deterministic non-hardware backend for tests and desktop development."""

    def read(self) -> SensorSnapshot:
        return SensorSnapshot(
            temperature_c=25.0,
            humidity_pct=40.0,
            pressure_hpa=1013.25,
            orientation_deg=OrientationEuler(roll=0.0, pitch=0.0, yaw=0.0),
            accelerometer_g=Vector3(x=0.0, y=0.0, z=1.0),
            gyroscope_rad_s=Vector3(x=0.0, y=0.0, z=0.0),
            compass_raw=Vector3(x=0.0, y=0.0, z=0.0),
        )


class PressureReader(Protocol):
    """Read pressure in hPa/mbar, or None when unavailable."""

    def read_hpa(self) -> Optional[float]: ...


class IioPressureReader:
    """Read pressure from Linux IIO sysfs.

    The IIO ABI exposes pressure as raw * scale in kilopascals for the LPS25H
    driver. Dinergate uses hPa/mbar in reports, so kPa is multiplied by 10.
    """

    def __init__(self, iio_root: Path | str = "/sys/bus/iio/devices", device_name: str = "lps25h"):
        self.iio_root = Path(iio_root)
        self.device_name = device_name

    def read_hpa(self) -> Optional[float]:
        device = self._find_device()
        if device is None:
            return None
        try:
            raw = float((device / "in_pressure_raw").read_text(encoding="utf-8").strip())
            scale = float((device / "in_pressure_scale").read_text(encoding="utf-8").strip())
        except (FileNotFoundError, OSError, ValueError):
            return None
        return raw * scale * 10.0

    def _find_device(self) -> Optional[Path]:
        try:
            devices = sorted(self.iio_root.glob("iio:device*"))
        except OSError:
            return None
        for device in devices:
            try:
                name = (device / "name").read_text(encoding="utf-8").strip()
            except (FileNotFoundError, OSError):
                continue
            if name == self.device_name:
                return device
        return None


class SenseHatSensorBackend:
    """Sense HAT backed implementation for Dinergate's Raspberry Pi.

    The class imports ``sense_hat`` lazily so development machines do not need the
    hardware package installed just to import Dinergate modules.
    """

    def __init__(
        self,
        sense_hat_factory: Optional[Callable[[], SenseHatLike]] = None,
        pressure_reader: Optional[PressureReader] = None,
    ):
        factory: Callable[[], SenseHatLike]
        if sense_hat_factory is None:
            from sense_hat import SenseHat  # type: ignore[import-not-found]

            factory = SenseHat
        else:
            factory = sense_hat_factory
        self._sense: SenseHatLike = factory()
        self._pressure_reader = pressure_reader or IioPressureReader()

    def read(self) -> SensorSnapshot:
        pressure_hpa = self._pressure_reader.read_hpa()
        if pressure_hpa is None:
            pressure_hpa = self._read_sense_hat_pressure_fallback()

        return SensorSnapshot(
            temperature_c=float(self._sense.get_temperature()),
            humidity_pct=float(self._sense.get_humidity()),
            pressure_hpa=pressure_hpa,
            orientation_deg=OrientationEuler.from_mapping(self._sense.get_orientation()),
            accelerometer_g=Vector3.from_mapping(self._sense.get_accelerometer_raw()),
            gyroscope_rad_s=Vector3.from_mapping(self._sense.get_gyroscope_raw()),
            compass_raw=Vector3.from_mapping(self._sense.get_compass_raw()),
        )

    def _read_sense_hat_pressure_fallback(self) -> Optional[float]:
        try:
            return float(self._sense.get_pressure())
        except OSError:
            return None


def make_sensor_backend(use_mock_hardware: bool) -> SensorBackend:
    """Factory used by ROS nodes to keep hardware selection explicit."""

    if use_mock_hardware:
        return MockSensorBackend()
    return SenseHatSensorBackend()
