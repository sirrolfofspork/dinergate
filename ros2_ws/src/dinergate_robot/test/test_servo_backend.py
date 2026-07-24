"""Hardware-independent tests for gated servo backend behavior."""

from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot.servo_backend import (  # noqa: E402
    MockServoBackend,
    Pca9685ServoBackend,
    ServoBackendConfig,
    ServoConfigurationError,
    ServoSafetyError,
    build_servo_backend,
    pulse_us_to_duty_cycle,
)


class FakeChannel:
    def __init__(self):
        self.writes = []

    @property
    def duty_cycle(self):
        return self.writes[-1] if self.writes else 0

    @duty_cycle.setter
    def duty_cycle(self, value):
        self.writes.append(value)


class FakePca:
    def __init__(self):
        self.channels = [FakeChannel() for _ in range(16)]
        self.frequency_writes = []
        self.deinit_called = False

    @property
    def frequency(self):
        return self.frequency_writes[-1] if self.frequency_writes else 0

    @frequency.setter
    def frequency(self, value):
        self.frequency_writes.append(value)

    def deinit(self):
        self.deinit_called = True


def test_default_backend_is_mock_and_inert():
    backend = build_servo_backend(ServoBackendConfig())

    assert isinstance(backend, MockServoBackend)
    backend.write_angles([0.0, 0.0, 0.0, 0.0])
    assert backend.last_pulses_us == (1500, 1500, 1500, 1500)


def test_hardware_requires_explicit_output_gate_before_factories_run():
    called = False

    def forbidden_i2c_factory():
        nonlocal called
        called = True
        raise AssertionError("I2C factory must not run when safety gate is closed")

    config = ServoBackendConfig(use_mock_hardware=False, enable_servo_output=False)

    with pytest.raises(ServoSafetyError):
        build_servo_backend(config, i2c_factory=forbidden_i2c_factory)
    assert called is False


def test_hardware_backend_constructs_only_after_both_gates():
    fake_pca = FakePca()
    config = ServoBackendConfig(use_mock_hardware=False, enable_servo_output=True)

    backend = build_servo_backend(
        config,
        i2c_factory=lambda: object(),
        pca_factory=lambda _i2c, address: fake_pca,
    )

    assert isinstance(backend, Pca9685ServoBackend)
    assert fake_pca.frequency_writes == [50]
    assert all(channel.writes == [] for channel in fake_pca.channels)
    backend.deinit()
    assert fake_pca.deinit_called is True


def test_channel_writes_require_explicit_write_angles_call():
    fake_pca = FakePca()
    backend = build_servo_backend(
        ServoBackendConfig(use_mock_hardware=False, enable_servo_output=True),
        i2c_factory=lambda: object(),
        pca_factory=lambda _i2c, _address: fake_pca,
    )

    backend.write_angles([0.0, 0.0, 0.0, 0.0])

    expected = pulse_us_to_duty_cycle(1500, 50)
    assert [fake_pca.channels[index].writes for index in range(4)] == [[expected]] * 4
    assert all(channel.writes == [] for channel in fake_pca.channels[4:])


def test_rejects_mismatched_calibration_lengths():
    config = ServoBackendConfig(channels=(0, 1), neutral_pulse_us=(1500,))

    with pytest.raises(ServoConfigurationError):
        build_servo_backend(config)


def test_rejects_out_of_range_angle_before_pwm_write():
    fake_pca = FakePca()
    backend = build_servo_backend(
        ServoBackendConfig(use_mock_hardware=False, enable_servo_output=True),
        i2c_factory=lambda: object(),
        pca_factory=lambda _i2c, _address: fake_pca,
    )

    with pytest.raises(ServoConfigurationError):
        backend.write_angles([1.0, 0.0, 0.0, 0.0])

    assert all(channel.writes == [] for channel in fake_pca.channels)
