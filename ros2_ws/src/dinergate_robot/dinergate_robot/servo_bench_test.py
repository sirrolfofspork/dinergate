"""Supervised LED-cued servo bench test utility.

This module is intentionally separate from gait/standing/walking code. It is a
manual bring-up tool for one or more PCA9685 channels after the operator has
confirmed servo wiring, power, and cutoff access.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from typing import Callable, Protocol, Sequence

from .servo_backend import (
    ServoBackendConfig,
    ServoConfigurationError,
    ServoSafetyError,
    ServoWriteError,
    Smbus2Pca9685ServoBackend,
    pulse_us_to_tick_count,
)

Color = tuple[int, int, int]
BLACK: Color = (0, 0, 0)
BLUE: Color = (0, 0, 128)
GREEN: Color = (0, 128, 0)
WHITE: Color = (128, 128, 128)
YELLOW: Color = (128, 96, 0)
RED: Color = (128, 0, 0)


@dataclass(frozen=True)
class PulsePhase:
    """One visibly cued pulse phase."""

    name: str
    pulse_us: int
    duration_s: float
    color: Color


def parse_channels(value: str) -> tuple[int, ...]:
    """Parse comma-separated PCA9685 channel numbers."""

    channels = []
    for raw in value.split(","):
        item = raw.strip()
        if not item:
            continue
        channel = int(item)
        if channel < 0 or channel > 15:
            raise argparse.ArgumentTypeError(f"channel out of PCA9685 range: {channel}")
        channels.append(channel)
    if not channels:
        raise argparse.ArgumentTypeError("at least one channel is required")
    return tuple(channels)


def build_phases(neutral_us: int, positive_us: int, negative_us: int, neutral_hold_s: float, offset_hold_s: float) -> tuple[PulsePhase, ...]:
    """Build the conservative visible movement sequence."""

    return (
        PulsePhase("neutral", int(neutral_us), float(neutral_hold_s), GREEN),
        PulsePhase("positive", int(positive_us), float(offset_hold_s), WHITE),
        PulsePhase("negative", int(negative_us), float(offset_hold_s), YELLOW),
    )


class SenseHatCue:
    """Small Sense HAT LED wrapper that degrades to printed cues if unavailable."""

    def __init__(self, *, enabled: bool = True):
        self.enabled = enabled
        self._sense = None
        if not enabled:
            return
        try:
            from sense_hat import SenseHat  # type: ignore[import-not-found]

            self._sense = SenseHat()
            self._sense.clear()
        except Exception as exc:  # pragma: no cover - exercised on target hardware
            self.enabled = False
            print(f"SENSE_HAT_UNAVAILABLE {type(exc).__name__}: {exc}")

    def fill(self, color: Color, label: str) -> None:
        print(f"LED_{label.upper()} rgb={color}")
        if self.enabled and self._sense is not None:
            self._sense.clear(color)

    def countdown(self, sleep: Callable[[float], None]) -> None:
        for index in range(3, 0, -1):
            self.fill(BLUE, f"blue_countdown_{index}")
            sleep(0.2)
            self.clear()
            sleep(0.1)

    def clear(self) -> None:
        if self.enabled and self._sense is not None:
            self._sense.clear()
        print("SENSE_HAT_LEDS_CLEARED")


class BenchServoBackend(Protocol):
    frequency_hz: int

    @property
    def effective_frequency_hz(self) -> float:
        ...

    def prepare_for_output(self):
        ...

    def write_pulse_us(self, channel: int, pulse_us: int) -> None:
        ...

    def off_channel(self, channel: int) -> None:
        ...


class LedCue(Protocol):
    def fill(self, color: Color, label: str) -> None:
        ...

    def countdown(self, sleep: Callable[[float], None]) -> None:
        ...

    def clear(self) -> None:
        ...


def run_servo_sequence(
    backend: BenchServoBackend,
    *,
    channels: Sequence[int],
    phases: Sequence[PulsePhase],
    cue: LedCue,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Run a supervised per-channel pulse sequence.

    Returns the number of channels that completed every phase.
    """

    completed = 0
    try:
        cue.countdown(sleep)
        for channel in channels:
            print(f"CHANNEL_{channel}_TEST_START")
            try:
                for phase in phases:
                    cue.fill(phase.color, f"channel_{channel}_{phase.name}_{phase.pulse_us}us")
                    tick_count = pulse_us_to_tick_count(phase.pulse_us, backend.effective_frequency_hz)
                    print(
                        f"CHANNEL_{channel}_{phase.name.upper()}_PULSE_ON "
                        f"pulse_us={phase.pulse_us} tick_count={tick_count} duration_s={phase.duration_s}"
                    )
                    backend.write_pulse_us(channel, phase.pulse_us)
                    sleep(phase.duration_s)
                cue.fill(RED, f"channel_{channel}_off")
                backend.off_channel(channel)
                print(f"CHANNEL_{channel}_PWM_OFF_CONFIRMED")
                completed += 1
            except (OSError, ServoWriteError) as exc:
                print(f"CHANNEL_{channel}_TEST_ABORT {type(exc).__name__}: {exc}")
                break
    finally:
        cue.fill(RED, "cleanup_all_off")
        for channel in channels:
            try:
                backend.off_channel(channel)
                print(f"CHANNEL_{channel}_CLEANUP_OFF_OK")
            except Exception as exc:  # keep trying every channel
                print(f"CHANNEL_{channel}_CLEANUP_OFF_FAIL {type(exc).__name__}: {exc}")
        cue.clear()
    return completed


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a supervised LED-cued PCA9685 servo bench test.")
    parser.add_argument("--enable-motion", action="store_true", help="required safety acknowledgement for real servo output")
    parser.add_argument("--channels", type=parse_channels, default=(0,), help="comma-separated PCA9685 channels, e.g. 0,1,2,3")
    parser.add_argument("--address", type=lambda value: int(value, 0), default=0x40)
    parser.add_argument("--i2c-bus", type=int, default=1)
    parser.add_argument("--frequency-hz", type=int, default=50)
    parser.add_argument("--write-retries", type=int, default=3)
    parser.add_argument("--retry-delay-s", type=float, default=0.05)
    parser.add_argument("--neutral-us", type=int, default=1500)
    parser.add_argument("--positive-us", type=int, default=1750)
    parser.add_argument("--negative-us", type=int, default=1250)
    parser.add_argument("--neutral-hold-s", type=float, default=0.4)
    parser.add_argument("--offset-hold-s", type=float, default=0.9)
    parser.add_argument("--no-led", action="store_true", help="print cues without using the Sense HAT LEDs")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    if not args.enable_motion:
        print("REFUSING_MOTION: pass --enable-motion after bench safety gates are satisfied")
        return 2

    phases = build_phases(
        args.neutral_us,
        args.positive_us,
        args.negative_us,
        args.neutral_hold_s,
        args.offset_hold_s,
    )
    print("DG_SERVO_BENCH_TEST_START")
    print(f"channels={','.join(str(channel) for channel in args.channels)}")
    print("TRANSPORT=smbus2_I2C_RDWR")
    print(f"requested_frequency_hz={args.frequency_hz}")
    for phase in phases:
        print(
            f"phase={phase.name} pulse_us={phase.pulse_us} "
            f"requested_tick_count={pulse_us_to_tick_count(phase.pulse_us, args.frequency_hz)} "
            f"duration_s={phase.duration_s}"
        )

    backend = None
    completed = 0
    exit_code = 1
    try:
        channel_count = len(args.channels)
        config = ServoBackendConfig(
            use_mock_hardware=False,
            enable_servo_output=True,
            channels=args.channels,
            neutral_pulse_us=tuple(args.neutral_us for _ in args.channels),
            min_angle_rad=tuple(-0.25 for _ in range(channel_count)),
            max_angle_rad=tuple(0.25 for _ in range(channel_count)),
            direction=tuple(1 for _ in range(channel_count)),
            pca9685_address=args.address,
            pwm_frequency_hz=args.frequency_hz,
            i2c_bus=args.i2c_bus,
            write_retries=args.write_retries,
            retry_delay_s=args.retry_delay_s,
        )
        backend = Smbus2Pca9685ServoBackend(
            config.calibrations(),
            address=config.pca9685_address,
            frequency_hz=config.pwm_frequency_hz,
            i2c_bus=config.i2c_bus,
            write_retries=config.write_retries,
            retry_delay_s=config.retry_delay_s,
        )
        preparation = backend.prepare_for_output()
        print(
            "PCA9685_PREPARED "
            f"effective_frequency_hz={preparation.effective_frequency_hz:.6f} "
            f"controls_written={preparation.controls_written} "
            f"already_ready={preparation.already_ready}"
        )
        for phase in phases:
            print(
                f"phase={phase.name} effective_tick_count="
                f"{pulse_us_to_tick_count(phase.pulse_us, preparation.effective_frequency_hz)}"
            )
        cue = SenseHatCue(enabled=not args.no_led)
        completed = run_servo_sequence(backend, channels=args.channels, phases=phases, cue=cue)
        print(f"DG_SERVO_BENCH_TEST_DONE completed_channels={completed}/{len(args.channels)}")
        exit_code = 0 if completed == len(args.channels) else 1
    except (ServoSafetyError, ServoConfigurationError) as exc:
        print(f"CONFIGURATION_ABORT {type(exc).__name__}: {exc}")
        exit_code = 2
    except Exception as exc:
        print(f"DG_SERVO_BENCH_TEST_ABORT {type(exc).__name__}: {exc}")
        exit_code = 1
    finally:
        if backend is not None:
            try:
                backend.deinit()
            except Exception as cleanup_exc:
                print(f"BACKEND_DEINIT_FAIL {type(cleanup_exc).__name__}: {cleanup_exc}")
    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv[1:]))
