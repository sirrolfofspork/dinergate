"""Gated servo backend abstractions for Dinergate.

The default path is deliberately inert. Real PCA9685 output requires both:

* ``use_mock_hardware`` set to ``False`` by the caller, and
* ``enable_servo_output`` set to ``True``.

Hardware output uses a small project-owned PCA9685 register driver over
``smbus2``/Linux ``I2C_RDWR``. The Adafruit ServoKit/Blinka/PureIO path is
intentionally avoided because bench testing on Dinergate reproduced
intermittent ``OSError: [Errno 121] Remote I/O error`` there while direct
I2C_RDWR writes moved servos successfully.

Importing this module, constructing the mock backend, or rejecting unsafe
hardware configuration does not touch I2C and cannot command PWM. The hardware
backend only imports ``smbus2`` after the explicit safety gate has passed, and
constructing it does not write PCA9685 registers. Servo output happens only via
explicit write calls or shutdown cleanup.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional, Protocol, Sequence

PCA9685_FULL_SCALE = 0xFFFF
PCA9685_TICKS = 4096
PCA9685_MODE1 = 0x00
PCA9685_MODE2 = 0x01
PCA9685_LED0_ON_L = 0x06
PCA9685_PRE_SCALE = 0xFE
PCA9685_DEFAULT_OSCILLATOR_HZ = 25_000_000
PCA9685_FULL_OFF_BIT = 0x10
PCA9685_CANONICAL_MODE1 = 0x20
PCA9685_CANONICAL_MODE2 = 0x04
PCA9685_CHANNEL_COUNT = 16
PCA9685_PREPARE_STABILIZATION_S = 0.005


class ServoSafetyError(RuntimeError):
    """Raised when real servo output is requested without required gates."""


class ServoConfigurationError(ValueError):
    """Raised when channel/calibration arrays are invalid."""


class ServoWriteError(IOError):
    """Raised when a PCA9685 register write fails after configured retries."""


@dataclass(frozen=True)
class PreparationState:
    """Verified PCA9685 control state after ``prepare_for_output``."""

    mode1: int
    mode2: int
    prescale: int
    requested_frequency_hz: int
    effective_frequency_hz: float
    controls_written: bool
    already_ready: bool


def target_prescale_for_frequency(frequency_hz: int) -> int:
    """Return the 8-bit PCA9685 prescale for the requested PWM frequency."""

    if frequency_hz <= 0:
        raise ServoConfigurationError("PWM frequency must be positive")
    prescale = round(PCA9685_DEFAULT_OSCILLATOR_HZ / (PCA9685_TICKS * frequency_hz)) - 1
    if prescale < 0 or prescale > 0xFF:
        raise ServoConfigurationError(
            f"PWM frequency {frequency_hz} Hz yields prescale {prescale}, outside 8-bit range"
        )
    return int(prescale)


def effective_frequency_from_prescale(prescale: int) -> float:
    """Derive the realized PWM frequency from a verified prescale register."""

    return PCA9685_DEFAULT_OSCILLATOR_HZ / (PCA9685_TICKS * (int(prescale) + 1))


def is_channel_register_set_safe(registers: Sequence[int]) -> bool:
    """Return True when a four-byte LED channel block is fully disabled."""

    on_l, on_h, off_l, off_h = (int(value) & 0xFF for value in registers)
    if (on_l, on_h, off_l, off_h) == (0, 0, 0, 0):
        return True
    if (on_l, on_h, off_l, off_h) == (0, 0, 0, PCA9685_FULL_OFF_BIT):
        return True
    return False


class Pca9685Transport(Protocol):
    """Minimal PCA9685 transport used by the hardware backend."""

    def write(self, address: int, payload: Sequence[int]) -> None:
        """Write a PCA9685 register payload."""
        ...

    def read_register(self, address: int, register: int) -> int:
        """Read one PCA9685 register."""
        ...

    def close(self) -> None:
        """Release transport resources."""
        ...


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
    i2c_bus: int = 1
    write_retries: int = 3
    retry_delay_s: float = 0.05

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
        if self.pwm_frequency_hz <= 0:
            raise ServoConfigurationError("PWM frequency must be positive")
        if self.write_retries < 1:
            raise ServoConfigurationError("write_retries must be at least 1")
        if self.retry_delay_s < 0:
            raise ServoConfigurationError("retry_delay_s must not be negative")
        return tuple(calibrations)


class ServoBackend(Protocol):
    """Common interface for mock and hardware servo backends."""

    def prepare_for_output(self) -> PreparationState:
        """Verify or program PCA9685 controls before motion writes."""
        ...

    def write_angles(self, angles_rad: Sequence[float]) -> None:
        """Write a full joint target set."""
        ...

    def all_off(self) -> None:
        """Disable PWM output for all configured channels."""
        ...

    def deinit(self) -> None:
        """Release hardware resources if any."""
        ...


class MockServoBackend:
    """Inert backend for desktop and default robot configuration."""

    def __init__(self, calibrations: Sequence[ServoCalibration], *, frequency_hz: int = 50):
        self.calibrations = tuple(calibrations)
        self.frequency_hz = int(frequency_hz)
        self.last_angles_rad: Optional[tuple[float, ...]] = None
        self.last_pulses_us: Optional[tuple[int, ...]] = None
        self.off_calls = 0

    def write_angles(self, angles_rad: Sequence[float]) -> None:
        if len(angles_rad) != len(self.calibrations):
            raise ServoConfigurationError("target count does not match calibration count")
        pulses = tuple(cal.pulse_for_angle(float(angle)) for cal, angle in zip(self.calibrations, angles_rad))
        self.last_angles_rad = tuple(float(angle) for angle in angles_rad)
        self.last_pulses_us = pulses

    def all_off(self) -> None:
        self.off_calls += 1

    def prepare_for_output(self) -> PreparationState:
        """No-op for the inert mock backend."""

        prescale = target_prescale_for_frequency(self.frequency_hz)
        effective_frequency_hz = effective_frequency_from_prescale(prescale)
        return PreparationState(
            mode1=0,
            mode2=0,
            prescale=prescale,
            requested_frequency_hz=self.frequency_hz,
            effective_frequency_hz=effective_frequency_hz,
            controls_written=False,
            already_ready=True,
        )

    def deinit(self) -> None:
        return None


class Smbus2Pca9685Transport:
    """PCA9685 transport using smbus2's Linux I2C_RDWR path."""

    def __init__(self, bus_number: int = 1):
        from smbus2 import SMBus, i2c_msg  # type: ignore[import-not-found]

        self._bus = SMBus(int(bus_number))
        self._i2c_msg = i2c_msg

    def write(self, address: int, payload: Sequence[int]) -> None:
        self._bus.i2c_rdwr(self._i2c_msg.write(int(address), [int(value) & 0xFF for value in payload]))

    def read_register(self, address: int, register: int) -> int:
        self.write(address, [register])
        read = self._i2c_msg.read(int(address), 1)
        self._bus.i2c_rdwr(read)
        return list(read)[0]

    def close(self) -> None:
        close = getattr(self._bus, "close", None)
        if callable(close):
            close()


def pulse_us_to_duty_cycle(pulse_us: int, frequency_hz: int) -> int:
    """Convert a hobby-servo pulse width to a PCA9685 16-bit duty cycle.

    Kept for compatibility with older tests and documentation. The smbus2
    backend uses 12-bit PCA9685 counts via ``pulse_us_to_tick_count``.
    """

    if frequency_hz <= 0:
        raise ServoConfigurationError("PWM frequency must be positive")
    period_us = 1_000_000 / frequency_hz
    duty = round((pulse_us / period_us) * PCA9685_FULL_SCALE)
    return max(0, min(PCA9685_FULL_SCALE, int(duty)))


def pulse_us_to_tick_count(pulse_us: int, frequency_hz: float) -> int:
    """Convert a hobby-servo pulse width to a 12-bit PCA9685 off count."""

    if frequency_hz <= 0:
        raise ServoConfigurationError("PWM frequency must be positive")
    period_us = 1_000_000 / float(frequency_hz)
    ticks = round((int(pulse_us) / period_us) * PCA9685_TICKS)
    return max(0, min(PCA9685_TICKS - 1, int(ticks)))


class Smbus2Pca9685ServoBackend:
    """Hardware backend for PCA9685 output after explicit safety gates.

    The constructor opens the I2C transport but does not access PCA9685
    registers. Explicit preparation owns the bounded MODE1/MODE2/PRE_SCALE
    sequence; motion writes remain limited to configured LEDn channels. This
    mirrors the bench-proven smbus2 path without ServoKit/Blinka/PureIO.
    """

    def __init__(
        self,
        calibrations: Sequence[ServoCalibration],
        *,
        address: int = 0x40,
        frequency_hz: int = 50,
        i2c_bus: int = 1,
        write_retries: int = 3,
        retry_delay_s: float = 0.05,
        transport_factory: Optional[Callable[[int], Pca9685Transport]] = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.calibrations = tuple(calibrations)
        self.address = int(address)
        self.frequency_hz = int(frequency_hz)
        self.write_retries = int(write_retries)
        self.retry_delay_s = float(retry_delay_s)
        self._sleep = sleep
        if self.frequency_hz <= 0:
            raise ServoConfigurationError("PWM frequency must be positive")
        if self.write_retries < 1:
            raise ServoConfigurationError("write_retries must be at least 1")
        if self.retry_delay_s < 0:
            raise ServoConfigurationError("retry_delay_s must not be negative")
        if transport_factory is None:
            transport_factory = Smbus2Pca9685Transport
        self.transport = transport_factory(int(i2c_bus))
        self.write_log: list[tuple[int, list[int]]] = []
        self.last_pulses_us: Optional[tuple[int, ...]] = None
        self._prepared = False
        self._effective_frequency_hz: Optional[float] = None

    @property
    def effective_frequency_hz(self) -> float:
        if self._effective_frequency_hz is None:
            raise ServoSafetyError("PCA9685 output not prepared; call prepare_for_output() first")
        return self._effective_frequency_hz

    @property
    def is_prepared(self) -> bool:
        return self._prepared

    def _invalidate_preparation(self) -> None:
        self._prepared = False
        self._effective_frequency_hz = None

    def _channel_base(self, channel: int) -> int:
        if channel < 0 or channel > 15:
            raise ServoConfigurationError(f"PCA9685 channel out of range: {channel}")
        return PCA9685_LED0_ON_L + 4 * int(channel)

    def _write_with_retry(self, payload: Sequence[int], label: str) -> None:
        last_error: Optional[Exception] = None
        for attempt in range(1, self.write_retries + 1):
            try:
                payload_list = [int(value) & 0xFF for value in payload]
                self.transport.write(self.address, payload_list)
                self.write_log.append((attempt, payload_list))
                return
            except OSError as exc:
                last_error = exc
                if attempt < self.write_retries:
                    self._sleep(self.retry_delay_s * attempt)
        raise ServoWriteError(
            f"PCA9685 write failed for {label} after {self.write_retries} attempt(s)"
        ) from last_error

    def _read_register(self, register: int, label: str) -> int:
        try:
            return int(self.transport.read_register(self.address, register)) & 0xFF
        except OSError as exc:
            raise ServoWriteError(f"PCA9685 read failed for {label}") from exc

    def _read_controls(self) -> tuple[int, int, int]:
        return (
            self._read_register(PCA9685_MODE1, "MODE1"),
            self._read_register(PCA9685_MODE2, "MODE2"),
            self._read_register(PCA9685_PRE_SCALE, "PRE_SCALE"),
        )

    def _read_all_channel_registers(self) -> tuple[tuple[int, int, int, int], ...]:
        channels: list[tuple[int, int, int, int]] = []
        for channel in range(PCA9685_CHANNEL_COUNT):
            base = self._channel_base(channel)
            channels.append(
                tuple(self._read_register(base + offset, f"LED{channel}") for offset in range(4))
            )
        return tuple(channels)

    def _assert_all_channels_safe(self, channels: Sequence[tuple[int, int, int, int]]) -> None:
        for channel, registers in enumerate(channels):
            if not is_channel_register_set_safe(registers):
                raise ServoSafetyError(
                    f"PCA9685 channel {channel} is not safely disabled before preparation: "
                    f"{list(registers)!r}"
                )

    def _best_effort_configured_channels_off(self) -> None:
        for calibration in self.calibrations:
            try:
                self.off_channel(calibration.channel)
            except Exception:
                continue

    def _canonical_controls_match(self, mode1: int, mode2: int, prescale: int, target_prescale: int) -> bool:
        return (
            mode1 == PCA9685_CANONICAL_MODE1
            and mode2 == PCA9685_CANONICAL_MODE2
            and prescale == target_prescale
        )

    def _program_canonical_controls(self, target_prescale: int) -> None:
        self._write_with_retry([PCA9685_MODE1, 0x10], "MODE1 sleep for prescale")
        self._sleep(PCA9685_PREPARE_STABILIZATION_S)
        self._write_with_retry([PCA9685_PRE_SCALE, target_prescale], f"PRE_SCALE {target_prescale}")
        self._write_with_retry([PCA9685_MODE2, PCA9685_CANONICAL_MODE2], "MODE2 totem pole")
        self._write_with_retry([PCA9685_MODE1, PCA9685_CANONICAL_MODE1], "MODE1 wake auto-increment")
        self._sleep(PCA9685_PREPARE_STABILIZATION_S)

    def prepare_for_output(self) -> PreparationState:
        """Read PCA9685 state, verify safe channels, and program the requested frequency."""

        self._invalidate_preparation()
        target_prescale = target_prescale_for_frequency(self.frequency_hz)
        controls_written = False
        channel_snapshot: Optional[tuple[tuple[int, int, int, int], ...]] = None

        try:
            mode1, mode2, prescale = self._read_controls()
            channel_snapshot = self._read_all_channel_registers()
            self._assert_all_channels_safe(channel_snapshot)

            already_ready = self._canonical_controls_match(mode1, mode2, prescale, target_prescale)
            if not already_ready:
                controls_written = True
                self._program_canonical_controls(target_prescale)
                mode1, mode2, prescale = self._read_controls()
                if not self._canonical_controls_match(mode1, mode2, prescale, target_prescale):
                    raise ServoSafetyError(
                        "PCA9685 control verification failed after frequency preparation: "
                        f"MODE1=0x{mode1:02x} MODE2=0x{mode2:02x} PRE_SCALE=0x{prescale:02x}"
                    )
                channels_after = self._read_all_channel_registers()
                if channels_after != channel_snapshot:
                    raise ServoSafetyError(
                        "PCA9685 channel registers changed during frequency preparation"
                    )

            effective_frequency_hz = effective_frequency_from_prescale(prescale)
            self._prepared = True
            self._effective_frequency_hz = effective_frequency_hz
            return PreparationState(
                mode1=mode1,
                mode2=mode2,
                prescale=prescale,
                requested_frequency_hz=self.frequency_hz,
                effective_frequency_hz=effective_frequency_hz,
                controls_written=controls_written,
                already_ready=already_ready,
            )
        except (KeyboardInterrupt, SystemExit):
            raise
        except (ServoSafetyError, ServoWriteError):
            self._invalidate_preparation()
            if controls_written:
                self._best_effort_configured_channels_off()
            raise
        except OSError as exc:
            self._invalidate_preparation()
            if controls_written:
                self._best_effort_configured_channels_off()
            raise ServoWriteError("PCA9685 preparation failed during transport I/O") from exc
        except Exception:
            self._invalidate_preparation()
            if controls_written:
                self._best_effort_configured_channels_off()
            raise

    def write_pulse_us(self, channel: int, pulse_us: int) -> None:
        """Write a pulse width to one PCA9685 channel."""

        if not self._prepared or self._effective_frequency_hz is None:
            raise ServoSafetyError(
                "PCA9685 output not prepared; call prepare_for_output() before motion writes"
            )
        tick_count = pulse_us_to_tick_count(int(pulse_us), self._effective_frequency_hz)
        base = self._channel_base(int(channel))
        payload = [base, 0, 0, tick_count & 0xFF, (tick_count >> 8) & 0x0F]
        try:
            self._write_with_retry(payload, f"channel {channel} pulse {pulse_us}us")
        except ServoWriteError:
            self._invalidate_preparation()
            raise

    def off_channel(self, channel: int) -> None:
        """Disable PWM output for one PCA9685 channel."""

        base = self._channel_base(int(channel))
        payload = [base, 0, 0, 0, PCA9685_FULL_OFF_BIT]
        self._write_with_retry(payload, f"channel {channel} off")

    def write_angles(self, angles_rad: Sequence[float]) -> None:
        if len(angles_rad) != len(self.calibrations):
            raise ServoConfigurationError("target count does not match calibration count")
        pulses = tuple(cal.pulse_for_angle(float(angle)) for cal, angle in zip(self.calibrations, angles_rad))
        try:
            for calibration, pulse_us in zip(self.calibrations, pulses):
                self.write_pulse_us(calibration.channel, pulse_us)
        except ServoWriteError:
            self._invalidate_preparation()
            self._best_effort_configured_channels_off()
            raise
        self.last_pulses_us = pulses

    def all_off(self) -> None:
        first_error: Optional[Exception] = None
        for calibration in self.calibrations:
            try:
                self.off_channel(calibration.channel)
            except Exception as exc:  # keep trying every channel before reporting
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error

    def read_prescale(self) -> int:
        """Read PCA9685 prescale for diagnostics; does not command PWM."""

        return int(self.transport.read_register(self.address, PCA9685_PRE_SCALE))

    def read_channel_registers(self, channel: int) -> tuple[int, int, int, int]:
        """Read one PCA9685 LED channel register block without commanding PWM."""

        base = self._channel_base(channel)
        return tuple(
            self._read_register(base + offset, f"LED{channel}[{offset}]") for offset in range(4)
        )

    def is_channel_full_off(self, channel: int) -> bool:
        """Return True when the channel register block matches FULL_OFF."""

        return self.read_channel_registers(channel) == (0, 0, 0, PCA9685_FULL_OFF_BIT)

    def deinit(self) -> None:
        try:
            self.all_off()
        finally:
            self.transport.close()


# Backward-compatible name for the production hardware backend.
Pca9685ServoBackend = Smbus2Pca9685ServoBackend


def build_servo_backend(
    config: ServoBackendConfig,
    *,
    transport_factory: Optional[Callable[[int], Pca9685Transport]] = None,
) -> ServoBackend:
    """Build a servo backend, refusing hardware unless both safety gates pass."""

    calibrations = config.calibrations()
    if config.use_mock_hardware:
        return MockServoBackend(calibrations, frequency_hz=config.pwm_frequency_hz)
    if not config.enable_servo_output:
        raise ServoSafetyError(
            "Real PCA9685 output requires enable_servo_output=true in addition to "
            "use_mock_hardware=false"
        )
    return Smbus2Pca9685ServoBackend(
        calibrations,
        address=config.pca9685_address,
        frequency_hz=config.pwm_frequency_hz,
        i2c_bus=config.i2c_bus,
        write_retries=config.write_retries,
        retry_delay_s=config.retry_delay_s,
        transport_factory=transport_factory,
    )
