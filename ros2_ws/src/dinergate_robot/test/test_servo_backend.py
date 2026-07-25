"""Hardware-independent tests for gated servo backend behavior."""

from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot.servo_backend import (  # noqa: E402
    MockServoBackend,
    ServoBackendConfig,
    ServoConfigurationError,
    ServoSafetyError,
    ServoWriteError,
    Smbus2Pca9685ServoBackend,
    build_servo_backend,
    pulse_us_to_duty_cycle,
    pulse_us_to_tick_count,
)


class FakeTransport:
    def __init__(self, _bus_number=1, *, fail_labels=None):
        self.writes = []
        self.reads = []
        self.closed = False
        self.failures_before_success = dict(fail_labels or {})
        self.registers = {0xFE: 121}

    def write(self, address, payload):
        key = tuple(payload)
        remaining = self.failures_before_success.get(key, 0)
        if remaining > 0:
            self.failures_before_success[key] = remaining - 1
            raise OSError(121, "Remote I/O error")
        self.writes.append((address, list(payload)))
        if len(payload) == 2:
            self.registers[payload[0]] = payload[1]
        elif len(payload) == 5:
            base = payload[0]
            for index, value in enumerate(payload[1:]):
                self.registers[base + index] = value

    def read_register(self, address, register):
        self.reads.append((address, register))
        return self.registers.get(register, 0)

    def close(self):
        self.closed = True


def test_default_backend_is_mock_and_inert():
    backend = build_servo_backend(ServoBackendConfig())

    assert isinstance(backend, MockServoBackend)
    backend.write_angles([0.0, 0.0, 0.0, 0.0])
    assert backend.last_pulses_us == (1500, 1500, 1500, 1500)


def test_hardware_requires_explicit_output_gate_before_transport_runs():
    called = False

    def forbidden_transport_factory(_bus_number):
        nonlocal called
        called = True
        raise AssertionError("transport factory must not run when safety gate is closed")

    config = ServoBackendConfig(use_mock_hardware=False, enable_servo_output=False)

    with pytest.raises(ServoSafetyError):
        build_servo_backend(config, transport_factory=forbidden_transport_factory)
    assert called is False


def test_hardware_backend_constructs_only_after_both_gates_without_register_writes():
    fake_transport = FakeTransport()
    config = ServoBackendConfig(use_mock_hardware=False, enable_servo_output=True)

    backend = build_servo_backend(config, transport_factory=lambda _bus: fake_transport)

    assert isinstance(backend, Smbus2Pca9685ServoBackend)
    assert fake_transport.writes == []
    backend.deinit()
    assert fake_transport.writes == [
        (0x40, [0x06, 0, 0, 0, 0x10]),
        (0x40, [0x0A, 0, 0, 0, 0x10]),
        (0x40, [0x0E, 0, 0, 0, 0x10]),
        (0x40, [0x12, 0, 0, 0, 0x10]),
    ]
    assert fake_transport.closed is True


def test_channel_writes_require_explicit_write_angles_call():
    fake_transport = FakeTransport()
    backend = build_servo_backend(
        ServoBackendConfig(use_mock_hardware=False, enable_servo_output=True),
        transport_factory=lambda _bus: fake_transport,
    )

    backend.write_angles([0.0, 0.0, 0.0, 0.0])

    expected_count = pulse_us_to_tick_count(1500, 50)
    expected_payloads = [
        (0x40, [0x06, 0, 0, expected_count & 0xFF, expected_count >> 8]),
        (0x40, [0x0A, 0, 0, expected_count & 0xFF, expected_count >> 8]),
        (0x40, [0x0E, 0, 0, expected_count & 0xFF, expected_count >> 8]),
        (0x40, [0x12, 0, 0, expected_count & 0xFF, expected_count >> 8]),
    ]
    assert fake_transport.writes == expected_payloads


def test_pulse_count_matches_bench_observed_counts():
    frequency_hz = 25_000_000 / (4096 * (121 + 1))

    assert pulse_us_to_tick_count(1500, frequency_hz) == 307
    assert pulse_us_to_tick_count(1600, frequency_hz) == 328
    assert pulse_us_to_tick_count(1750, frequency_hz) == 359
    assert pulse_us_to_tick_count(1250, frequency_hz) == 256


def test_retries_transient_i2c_write_failure():
    expected_count = pulse_us_to_tick_count(1500, 50)
    payload = [0x06, 0, 0, expected_count & 0xFF, expected_count >> 8]
    fake_transport = FakeTransport(fail_labels={tuple(payload): 2})
    backend = Smbus2Pca9685ServoBackend(
        [ServoBackendConfig().calibrations()[0]],
        transport_factory=lambda _bus: fake_transport,
        write_retries=3,
        retry_delay_s=0,
    )

    backend.write_angles([0.0])

    assert fake_transport.writes == [(0x40, payload)]
    assert backend.write_log == [(3, payload)]


def test_raises_after_retry_exhaustion():
    expected_count = pulse_us_to_tick_count(1500, 50)
    payload = [0x06, 0, 0, expected_count & 0xFF, expected_count >> 8]
    fake_transport = FakeTransport(fail_labels={tuple(payload): 3})
    backend = Smbus2Pca9685ServoBackend(
        [ServoBackendConfig().calibrations()[0]],
        transport_factory=lambda _bus: fake_transport,
        write_retries=3,
        retry_delay_s=0,
    )

    with pytest.raises(ServoWriteError):
        backend.write_angles([0.0])

    assert fake_transport.writes == []


def test_rejects_mismatched_calibration_lengths():
    config = ServoBackendConfig(channels=(0, 1), neutral_pulse_us=(1500,))

    with pytest.raises(ServoConfigurationError):
        build_servo_backend(config)


def test_rejects_out_of_range_angle_before_pwm_write():
    fake_transport = FakeTransport()
    backend = build_servo_backend(
        ServoBackendConfig(use_mock_hardware=False, enable_servo_output=True),
        transport_factory=lambda _bus: fake_transport,
    )

    with pytest.raises(ServoConfigurationError):
        backend.write_angles([1.0, 0.0, 0.0, 0.0])

    assert fake_transport.writes == []


def test_legacy_duty_cycle_conversion_remains_available():
    assert pulse_us_to_duty_cycle(1500, 50) == 4915
