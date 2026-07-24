"""Hardware-independent tests for Dinergate sensor abstraction."""

from pathlib import Path
import sys

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot.sensor_backend import (
    IioPressureReader,
    MockSensorBackend,
    SenseHatSensorBackend,
)


class FakeSenseHat:
    def get_temperature(self):
        return 35.0

    def get_humidity(self):
        return 37.0

    def get_pressure(self):
        raise OSError("Pressure Init Failed")

    def get_orientation(self):
        return {"roll": 1.0, "pitch": 2.0, "yaw": 3.0}

    def get_accelerometer_raw(self):
        return {"x": 0.0, "y": 0.0, "z": 1.0}

    def get_gyroscope_raw(self):
        return {"x": 0.1, "y": 0.2, "z": 0.3}

    def get_compass_raw(self):
        return {"x": -1.0, "y": -2.0, "z": -3.0}


class MissingPressureReader:
    def read_hpa(self):
        return None


class FixedPressureReader:
    def read_hpa(self):
        return 1009.42


def test_mock_sensor_backend_is_deterministic():
    sample = MockSensorBackend().read()

    assert sample.temperature_c == 25.0
    assert sample.humidity_pct == 40.0
    assert sample.pressure_hpa == 1013.25
    assert sample.accelerometer_g.z == 1.0


def test_iio_pressure_reader_converts_kpa_to_hpa(tmp_path: Path):
    device = tmp_path / "iio:device0"
    device.mkdir()
    (device / "name").write_text("lps25h", encoding="utf-8")
    (device / "in_pressure_raw").write_text("4133523", encoding="utf-8")
    (device / "in_pressure_scale").write_text("0.000024414", encoding="utf-8")

    pressure = IioPressureReader(tmp_path).read_hpa()

    assert pressure is not None
    assert round(pressure, 2) == 1009.16


def test_iio_pressure_reader_returns_none_when_missing(tmp_path: Path):
    assert IioPressureReader(tmp_path).read_hpa() is None


def test_sense_hat_backend_prefers_iio_pressure():
    backend = SenseHatSensorBackend(
        sense_hat_factory=FakeSenseHat,
        pressure_reader=FixedPressureReader(),
    )

    sample = backend.read()

    assert sample.temperature_c == 35.0
    assert sample.humidity_pct == 37.0
    assert sample.pressure_hpa == 1009.42
    assert sample.orientation_deg.yaw == 3.0
    assert sample.gyroscope_rad_s.z == 0.3


def test_sense_hat_backend_tolerates_pressure_init_failure():
    backend = SenseHatSensorBackend(
        sense_hat_factory=FakeSenseHat,
        pressure_reader=MissingPressureReader(),
    )

    sample = backend.read()

    assert sample.pressure_hpa is None
    assert sample.compass_raw.x == -1.0
