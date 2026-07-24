"""Gated servo backend abstractions for Dinergate.

The default path is deliberately inert. Real PCA9685 output requires both:

* ``use_mock_hardware`` set to ``False`` by the caller, and
* ``enable_servo_output`` set to ``True``.

Importing this module, constructing the mock backend, or rejecting unsafe hardware
configuration does not touch I2C and cannot command PWM. The hardware backend only
imports Blinka/PCA9685 dependencies after the explicit safety gate has passed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional, Protocol, Sequence

PCA9685_FULL_SCALE = 0xFFFF
PCA9685_TICKS = 4096


class ServoSafetyError(RuntimeError):
    """Raised when real servo output is requested without required gates."""


class ServoConfigurationError(ValueError):
    """Raised when channel/calibration arrays are invalid."""


@dataclass(frozen=True)
class ServoCalibration:
    """Per-servo mapping from joint angle to pulse width."""

    channel: int
    neutral_pulse_us: int = 1500
    min_angle_rad: float = -0.25
    max_angle_rad: float = 0.25
    direction: int = 1
    pulse_span_us: int = 500

    def pulse_for_angle(self, angle_rad: float) -> int:
        if angle_rad < self.min_angle_rad or angle_rad > self.max_angle_rad:
            raise ServoConfigurationError(
                f"angle {angle_rad!r} outside calibrated range "
                f"[{self.min_angle_rad!r}, {self.max_angle_rad!r}] for channel {self.channel}"
            )
        if self.direction not in (-1, 1):
            raise ServoConfigurationError(f"direction must be -1 or 1 for channel {self.channel}")
        denom = max(abs(self.min_angle_rad), abs(self.max_angle_rad), 1e-9)
        offset = int(round((angle_rad / denom) * self.pulse_span_us * self.direction))
        return self.neutral_pulse_us + offset


@dataclass(frozen=True)
class ServoBackendConfig:
    """Configuration needed to build either mock or hardware servo output."""

    use_mock_hardware: bool = True
    enable_servo_output: bool = False
    channels: Sequence[int] = (0, 1, 2, 3)
    neutral_pulse_us: Sequence[int] = (1500, 1500, 1500, 1500)
    min_angle_rad: Sequence[float] = (-0.25, -0.25, -0.25, -0.25)
    max_angle_rad: Sequence[float] = (0.25, 0.25, 0.25, 0.25)
    direction: Sequence[int] = (1, -1, 1, -1)
    pca9685_address: int = 0x40
    pwm_frequency_hz: int = 50

    def calibrations(self) -> tuple[ServoCalibration, ...]:
        arrays: tuple[Sequence[object], ...] = (
            self.channels,
            self.neutral_pulse_us,
            self.min_angle_rad,
            self.max_angle_rad,
            self.direction,
        )
        lengths = {len(values) for values in arrays}
        if len(lengths) != 1:
            raise ServoConfigurationError("servo channel/calibration arrays must have equal length")
        calibrations = []
        for channel, neutral, minimum, maximum, direction in zip(
            self.channels,
            self.neutral_pulse_us,
            self.min_angle_rad,
            self.max_angle_rad,
            self.direction,
        ):
            channel_int = int(channel)
            if channel_int < 0 or channel_int > 15:
                raise ServoConfigurationError(f"PCA9685 channel out of range: {channel_int}")
            calibrations.append(
                ServoCalibration(
                    channel=channel_int,
                    neutral_pulse_us=int(neutral),
                    min_angle_rad=float(minimum),
                    max_angle_rad=float(maximum),
                    direction=int(direction),
                )
            )
        return tuple(calibrations)


class ServoBackend(Protocol):
    """Common interface for mock and hardware servo backends."""

    def write_angles(self, angles_rad: Sequence[float]) -> None:
        """Write a full joint target set."""
        ...

    def deinit(self) -> None:
        """Release hardware resources if any."""
        ...


class MockServoBackend:
    """Inert backend for desktop and default robot configuration."""

    def __init__(self, calibrations: Sequence[ServoCalibration]):
        self.calibrations = tuple(calibrations)
        self.last_angles_rad: Optional[tuple[float, ...]] = None
        self.last_pulses_us: Optional[tuple[int, ...]] = None

    def write_angles(self, angles_rad: Sequence[float]) -> None:
        if len(angles_rad) != len(self.calibrations):
            raise ServoConfigurationError("target count does not match calibration count")
        pulses = tuple(cal.pulse_for_angle(float(angle)) for cal, angle in zip(self.calibrations, angles_rad))
        self.last_angles_rad = tuple(float(angle) for angle in angles_rad)
        self.last_pulses_us = pulses

    def deinit(self) -> None:
        return None


def pulse_us_to_duty_cycle(pulse_us: int, frequency_hz: int) -> int:
    """Convert a hobby-servo pulse width to PCA9685 16-bit duty cycle."""

    if frequency_hz <= 0:
        raise ServoConfigurationError("PWM frequency must be positive")
    period_us = 1_000_000 / frequency_hz
    duty = round((pulse_us / period_us) * PCA9685_FULL_SCALE)
    return max(0, min(PCA9685_FULL_SCALE, int(duty)))


class Pca9685ServoBackend:
    """Hardware backend for PCA9685 output after explicit safety gates."""

    def __init__(
        self,
        calibrations: Sequence[ServoCalibration],
        *,
        address: int = 0x40,
        frequency_hz: int = 50,
        i2c_factory: Optional[Callable[[], Any]] = None,
        pca_factory: Optional[Callable[[Any, int], Any]] = None,
    ):
        self.calibrations = tuple(calibrations)
        self.frequency_hz = int(frequency_hz)
        if self.frequency_hz <= 0:
            raise ServoConfigurationError("PWM frequency must be positive")
        if i2c_factory is None or pca_factory is None:
            import board  # type: ignore[import-not-found]
            import busio  # type: ignore[import-not-found]
            from adafruit_pca9685 import PCA9685  # type: ignore[import-not-found]

            i2c_factory = lambda: busio.I2C(board.SCL, board.SDA)
            pca_factory = lambda i2c, pca_address: PCA9685(i2c, address=pca_address)
        self.i2c = i2c_factory()
        self.pca = pca_factory(self.i2c, int(address))
        self.pca.frequency = self.frequency_hz

    def write_angles(self, angles_rad: Sequence[float]) -> None:
        if len(angles_rad) != len(self.calibrations):
            raise ServoConfigurationError("target count does not match calibration count")
        for calibration, angle in zip(self.calibrations, angles_rad):
            pulse_us = calibration.pulse_for_angle(float(angle))
            duty_cycle = pulse_us_to_duty_cycle(pulse_us, self.frequency_hz)
            self.pca.channels[calibration.channel].duty_cycle = duty_cycle

    def deinit(self) -> None:
        deinit = getattr(self.pca, "deinit", None)
        if callable(deinit):
            deinit()


def build_servo_backend(
    config: ServoBackendConfig,
    *,
    i2c_factory: Optional[Callable[[], Any]] = None,
    pca_factory: Optional[Callable[[Any, int], Any]] = None,
) -> ServoBackend:
    """Build a servo backend, refusing hardware unless both safety gates pass."""

    calibrations = config.calibrations()
    if config.use_mock_hardware:
        return MockServoBackend(calibrations)
    if not config.enable_servo_output:
        raise ServoSafetyError(
            "Real PCA9685 output requires enable_servo_output=true in addition to "
            "use_mock_hardware=false"
        )
    return Pca9685ServoBackend(
        calibrations,
        address=config.pca9685_address,
        frequency_hz=config.pwm_frequency_hz,
        i2c_factory=i2c_factory,
        pca_factory=pca_factory,
    )
