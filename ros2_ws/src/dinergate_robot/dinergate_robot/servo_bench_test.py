"""Supervised LED-cued servo bench test utility.

This module is intentionally separate from gait/standing/walking code. It is a
manual bring-up tool for one or more PCA9685 channels after the operator has
confirmed servo wiring, power, and cutoff access.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Protocol, Sequence

from .servo_backend import (
    PreparationState,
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

SINGLE_SAMPLE_MIN_PULSE_US = 1400
SINGLE_SAMPLE_MAX_PULSE_US = 1600
SINGLE_SAMPLE_MAX_DURATION_S = 0.5
SOFTWARE_PWM_DISCLAIMER = (
    "Software-side PWM command only; does not assert physical servo movement."
)


@dataclass(frozen=True)
class PulsePhase:
    """One visibly cued pulse phase."""

    name: str
    pulse_us: int
    duration_s: float
    color: Color


class SingleSampleValidationError(ValueError):
    """Raised when a single-sample calibration request is out of bounds."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def validate_single_sample_request(
    *,
    channels: Sequence[int],
    pulse_us: int,
    duration_s: float,
) -> None:
    """Reject unsafe or ambiguous single-sample requests before transport I/O."""

    if len(channels) != 1:
        raise SingleSampleValidationError(
            f"single-sample mode requires exactly one channel, got {len(channels)}"
        )
    if pulse_us < SINGLE_SAMPLE_MIN_PULSE_US or pulse_us > SINGLE_SAMPLE_MAX_PULSE_US:
        raise SingleSampleValidationError(
            "single-sample pulse_us must be within "
            f"{SINGLE_SAMPLE_MIN_PULSE_US}..{SINGLE_SAMPLE_MAX_PULSE_US}, got {pulse_us}"
        )
    if duration_s <= 0:
        raise SingleSampleValidationError(
            f"single-sample duration_s must be positive, got {duration_s}"
        )
    if duration_s > SINGLE_SAMPLE_MAX_DURATION_S:
        raise SingleSampleValidationError(
            "single-sample duration_s must not exceed "
            f"{SINGLE_SAMPLE_MAX_DURATION_S}, got {duration_s}"
        )


def build_phases(neutral_us: int, positive_us: int, negative_us: int, neutral_hold_s: float, offset_hold_s: float) -> tuple[PulsePhase, ...]:
    """Build the conservative visible movement sequence."""

    return (
        PulsePhase("neutral", int(neutral_us), float(neutral_hold_s), GREEN),
        PulsePhase("positive", int(positive_us), float(offset_hold_s), WHITE),
        PulsePhase("negative", int(negative_us), float(offset_hold_s), YELLOW),
    )


def preparation_to_dict(preparation: PreparationState) -> dict[str, Any]:
    return {
        "controls_written": preparation.controls_written,
        "already_ready": preparation.already_ready,
        "mode1": f"0x{preparation.mode1:02x}",
        "mode2": f"0x{preparation.mode2:02x}",
        "prescale": f"0x{preparation.prescale:02x}",
        "effective_frequency_hz": preparation.effective_frequency_hz,
        "requested_frequency_hz": preparation.requested_frequency_hz,
    }


def format_register_tuple(registers: Sequence[int]) -> list[str]:
    return [f"0x{value:02x}" for value in registers]


def emit_single_sample_report(report: dict[str, Any]) -> None:
    print(json.dumps(report, sort_keys=True))


def build_single_sample_report(
    *,
    channel: int,
    pulse_us: int,
    duration_s: float,
    requested_frequency_hz: int,
) -> dict[str, Any]:
    return {
        "mode": "single_sample",
        "started_utc": utc_now_iso(),
        "disclaimer": SOFTWARE_PWM_DISCLAIMER,
        "authorized_scope": {
            "channel": channel,
            "pulse_us": pulse_us,
            "commanded_duration_s": duration_s,
            "maximum_duration_s": SINGLE_SAMPLE_MAX_DURATION_S,
        },
        "ticks": {
            "requested_frequency_hz": requested_frequency_hz,
            "requested_tick_count": pulse_us_to_tick_count(pulse_us, requested_frequency_hz),
            "effective_frequency_hz": None,
            "effective_tick_count": None,
        },
        "preparation": None,
        "command": {
            "attempted": False,
            "succeeded": False,
            "error": None,
        },
        "elapsed_duration_s": None,
        "cleanup": {
            "attempted": False,
            "off_channel_succeeded": False,
            "readback_registers": None,
            "readback_full_off": False,
            "error": None,
        },
        "finished_utc": None,
    }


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

    def read_channel_registers(self, channel: int) -> tuple[int, int, int, int]:
        ...

    def is_channel_full_off(self, channel: int) -> bool:
        ...


class LedCue(Protocol):
    def fill(self, color: Color, label: str) -> None:
        ...

    def countdown(self, sleep: Callable[[float], None]) -> None:
        ...

    def clear(self) -> None:
        ...


def run_single_sample(
    backend: BenchServoBackend,
    *,
    channel: int,
    pulse_us: int,
    duration_s: float,
    requested_frequency_hz: int,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Run one bounded single-channel pulse and return a machine-parseable report."""

    report = build_single_sample_report(
        channel=channel,
        pulse_us=pulse_us,
        duration_s=duration_s,
        requested_frequency_hz=requested_frequency_hz,
    )
    command_error: Exception | None = None
    cleanup_error: Exception | None = None
    pulse_started_at: float | None = None
    pulse_write_succeeded = False

    try:
        preparation = backend.prepare_for_output()
        report["preparation"] = preparation_to_dict(preparation)
        report["ticks"]["effective_frequency_hz"] = preparation.effective_frequency_hz
        report["ticks"]["effective_tick_count"] = pulse_us_to_tick_count(
            pulse_us, preparation.effective_frequency_hz
        )

        report["command"]["attempted"] = True
        pulse_started_at = monotonic()
        backend.write_pulse_us(channel, pulse_us)
        pulse_write_succeeded = True
        sleep(duration_s)
        report["elapsed_duration_s"] = monotonic() - pulse_started_at
        report["command"]["succeeded"] = True
    except Exception as exc:
        command_error = exc
        if pulse_write_succeeded and pulse_started_at is not None:
            report["elapsed_duration_s"] = monotonic() - pulse_started_at
        report["command"]["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        report["cleanup"]["attempted"] = True
        try:
            backend.off_channel(channel)
            report["cleanup"]["off_channel_succeeded"] = True
            readback = backend.read_channel_registers(channel)
            report["cleanup"]["readback_registers"] = format_register_tuple(readback)
            report["cleanup"]["readback_full_off"] = backend.is_channel_full_off(channel)
        except Exception as exc:
            cleanup_error = exc
            report["cleanup"]["error"] = {"type": type(exc).__name__, "message": str(exc)}

    report["finished_utc"] = utc_now_iso()
    if command_error is not None or cleanup_error is not None or not report["cleanup"]["readback_full_off"]:
        report["outcome"] = "failed"
    else:
        report["outcome"] = "completed"
    return report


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
    parser.add_argument(
        "--pulse-us",
        type=int,
        default=None,
        help="single-sample mode: one bounded pulse width in microseconds (1400..1600)",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=None,
        help=f"single-sample mode: hold duration in seconds (0 < duration <= {SINGLE_SAMPLE_MAX_DURATION_S})",
    )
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


def resolve_single_sample_mode(args: argparse.Namespace) -> tuple[int, int, float] | None:
    if args.pulse_us is None and args.duration_s is None:
        return None
    if args.pulse_us is None or args.duration_s is None:
        raise SingleSampleValidationError("single-sample mode requires both --pulse-us and --duration-s")
    return args.channels[0], int(args.pulse_us), float(args.duration_s)


def build_backend_config(args: argparse.Namespace, channels: Sequence[int]) -> ServoBackendConfig:
    channel_count = len(channels)
    return ServoBackendConfig(
        use_mock_hardware=False,
        enable_servo_output=True,
        channels=channels,
        neutral_pulse_us=tuple(args.neutral_us for _ in channels),
        min_angle_rad=tuple(-0.25 for _ in range(channel_count)),
        max_angle_rad=tuple(0.25 for _ in range(channel_count)),
        direction=tuple(1 for _ in range(channel_count)),
        pca9685_address=args.address,
        pwm_frequency_hz=args.frequency_hz,
        i2c_bus=args.i2c_bus,
        write_retries=args.write_retries,
        retry_delay_s=args.retry_delay_s,
    )


def run_single_sample_main(args: argparse.Namespace, *, channel: int, pulse_us: int, duration_s: float) -> int:
    backend = None
    report: dict[str, Any] | None = None
    exit_code = 1
    try:
        config = build_backend_config(args, (channel,))
        backend = Smbus2Pca9685ServoBackend(
            config.calibrations(),
            address=config.pca9685_address,
            frequency_hz=config.pwm_frequency_hz,
            i2c_bus=config.i2c_bus,
            write_retries=config.write_retries,
            retry_delay_s=config.retry_delay_s,
        )
        report = run_single_sample(
            backend,
            channel=channel,
            pulse_us=pulse_us,
            duration_s=duration_s,
            requested_frequency_hz=args.frequency_hz,
        )
        exit_code = 0 if report["outcome"] == "completed" else 1
    except (ServoSafetyError, ServoConfigurationError) as exc:
        report = build_single_sample_report(
            channel=channel,
            pulse_us=pulse_us,
            duration_s=duration_s,
            requested_frequency_hz=args.frequency_hz,
        )
        report["command"]["error"] = {"type": type(exc).__name__, "message": str(exc)}
        report["finished_utc"] = utc_now_iso()
        report["outcome"] = "failed"
        exit_code = 2
    except Exception as exc:
        report = build_single_sample_report(
            channel=channel,
            pulse_us=pulse_us,
            duration_s=duration_s,
            requested_frequency_hz=args.frequency_hz,
        )
        report["command"]["attempted"] = True
        report["command"]["error"] = {"type": type(exc).__name__, "message": str(exc)}
        report["finished_utc"] = utc_now_iso()
        report["outcome"] = "failed"
        exit_code = 1
    finally:
        if backend is not None:
            try:
                backend.deinit()
            except Exception as cleanup_exc:
                if report is None:
                    report = build_single_sample_report(
                        channel=channel,
                        pulse_us=pulse_us,
                        duration_s=duration_s,
                        requested_frequency_hz=args.frequency_hz,
                    )
                    report["finished_utc"] = utc_now_iso()
                report["deinit_error"] = {"type": type(cleanup_exc).__name__, "message": str(cleanup_exc)}
                report["outcome"] = "failed"
                exit_code = 1
        if report is not None:
            emit_single_sample_report(report)
    return exit_code


def run_sequence_main(args: argparse.Namespace) -> int:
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
        config = build_backend_config(args, args.channels)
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


def main(argv: Sequence[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)

    try:
        single_sample = resolve_single_sample_mode(args)
    except SingleSampleValidationError as exc:
        report = {
            "mode": "single_sample",
            "outcome": "rejected",
            "disclaimer": SOFTWARE_PWM_DISCLAIMER,
            "validation_error": {"type": type(exc).__name__, "message": str(exc)},
            "finished_utc": utc_now_iso(),
        }
        emit_single_sample_report(report)
        return 2

    if single_sample is not None:
        channel, pulse_us, duration_s = single_sample
        try:
            validate_single_sample_request(
                channels=args.channels,
                pulse_us=pulse_us,
                duration_s=duration_s,
            )
        except SingleSampleValidationError as exc:
            report = build_single_sample_report(
                channel=channel,
                pulse_us=pulse_us,
                duration_s=duration_s,
                requested_frequency_hz=args.frequency_hz,
            )
            report["outcome"] = "rejected"
            report["validation_error"] = {"type": type(exc).__name__, "message": str(exc)}
            report["finished_utc"] = utc_now_iso()
            emit_single_sample_report(report)
            return 2

        if not args.enable_motion:
            report = build_single_sample_report(
                channel=channel,
                pulse_us=pulse_us,
                duration_s=duration_s,
                requested_frequency_hz=args.frequency_hz,
            )
            report["outcome"] = "refused"
            report["refusal"] = "pass --enable-motion after bench safety gates are satisfied"
            report["finished_utc"] = utc_now_iso()
            emit_single_sample_report(report)
            return 2

        return run_single_sample_main(args, channel=channel, pulse_us=pulse_us, duration_s=duration_s)

    if not args.enable_motion:
        print("REFUSING_MOTION: pass --enable-motion after bench safety gates are satisfied")
        return 2

    return run_sequence_main(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main(sys.argv[1:]))
