"""Strictly read-only PCA9685 register diagnostic for Dinergate bring-up.

Inspects a bounded slice of PCA9685 registers using smbus2 Linux I2C_RDWR
combined pointer-write plus one-byte-read transactions. This module never
writes PCA9685 data registers.

Coverage:
* MODE1 (0x00), MODE2 (0x01)
* LED0_ON_L .. LED15_OFF_H (0x06 .. 0x45)
* PRE_SCALE (0xFE)

Explicitly excluded:
* ALL_LED_ON_L .. ALL_LED_OFF_H (0xFA .. 0xFD)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional, Protocol, Sequence, TextIO

PCA9685_MODE1 = 0x00
PCA9685_MODE2 = 0x01
PCA9685_LED0_ON_L = 0x06
PCA9685_LED15_OFF_H = 0x45
PCA9685_PRE_SCALE = 0xFE

PCA9685_ALL_LED_ON_L = 0xFA
PCA9685_ALL_LED_OFF_H = 0xFD

EXCLUDED_ALL_LED_REGISTERS = tuple(range(PCA9685_ALL_LED_ON_L, PCA9685_ALL_LED_OFF_H + 1))

LED_REGISTER_SUFFIXES = ("ON_L", "ON_H", "OFF_L", "OFF_H")

POWER_ON_RESET_VALUES: dict[int, int] = {
    # PCA9685 power-on MODE1 has SLEEP and ALLCALL set (0b00010001).
    PCA9685_MODE1: 0x11,
    PCA9685_MODE2: 0x04,
    PCA9685_PRE_SCALE: 0x1E,
}
for _address in range(PCA9685_LED0_ON_L, PCA9685_LED15_OFF_H + 1):
    POWER_ON_RESET_VALUES[_address] = 0x00


class Pca9685ReadOnlyTransport(Protocol):
    """Minimal read-only PCA9685 transport."""

    def read_register(self, address: int, register: int) -> int:
        """Read one PCA9685 register via a pointer write plus data read."""

    def close(self) -> None:
        """Release transport resources."""


@dataclass(frozen=True)
class RegisterSpec:
    """One bounded PCA9685 register included in the diagnostic slice."""

    name: str
    address: int
    reset_value: int


def led_register_name(address: int) -> str:
    offset = address - PCA9685_LED0_ON_L
    channel = offset // 4
    suffix = LED_REGISTER_SUFFIXES[offset % 4]
    return f"LED{channel}_{suffix}"


def build_register_specs() -> tuple[RegisterSpec, ...]:
    """Return the exact 67-register bounded diagnostic slice."""

    specs: list[RegisterSpec] = [
        RegisterSpec("MODE1", PCA9685_MODE1, POWER_ON_RESET_VALUES[PCA9685_MODE1]),
        RegisterSpec("MODE2", PCA9685_MODE2, POWER_ON_RESET_VALUES[PCA9685_MODE2]),
    ]
    for address in range(PCA9685_LED0_ON_L, PCA9685_LED15_OFF_H + 1):
        specs.append(RegisterSpec(led_register_name(address), address, 0x00))
    specs.append(
        RegisterSpec("PRE_SCALE", PCA9685_PRE_SCALE, POWER_ON_RESET_VALUES[PCA9685_PRE_SCALE])
    )
    return tuple(specs)


REGISTER_SPECS = build_register_specs()


class Smbus2Pca9685ReadOnlyTransport:
    """Read-only PCA9685 transport using one combined I2C_RDWR transaction."""

    def __init__(self, bus_number: int = 1):
        from smbus2 import SMBus, i2c_msg  # type: ignore[import-not-found]

        self._bus = SMBus(int(bus_number))
        self._i2c_msg = i2c_msg

    def read_register(self, address: int, register: int) -> int:
        write_msg = self._i2c_msg.write(int(address), [int(register) & 0xFF])
        read_msg = self._i2c_msg.read(int(address), 1)
        self._bus.i2c_rdwr(write_msg, read_msg)
        return list(read_msg)[0]

    def close(self) -> None:
        close = getattr(self._bus, "close", None)
        if callable(close):
            close()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def format_hex(value: int) -> str:
    return f"0x{int(value) & 0xFF:02x}"


@dataclass(frozen=True)
class ReadAttemptLog:
    timestamp_utc: str
    register_name: str
    address: int
    address_hex: str
    reset_value: int
    reset_value_hex: str
    actual_byte: Optional[int]
    actual_byte_hex: Optional[str]
    status: str
    errno: Optional[int]
    exception: Optional[str]
    attempt: int
    retry_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "timestamp_utc": self.timestamp_utc,
            "register_name": self.register_name,
            "address": self.address,
            "address_hex": self.address_hex,
            "reset_value": self.reset_value,
            "reset_value_hex": self.reset_value_hex,
            "actual_byte": self.actual_byte,
            "actual_byte_hex": self.actual_byte_hex,
            "status": self.status,
            "errno": self.errno,
            "exception": self.exception,
            "attempt": self.attempt,
            "retry_count": self.retry_count,
        }


@dataclass
class RegisterReadResult:
    spec: RegisterSpec
    actual_byte: Optional[int]
    success: bool
    attempts: tuple[ReadAttemptLog, ...]


@dataclass(frozen=True)
class DiagnosticConfig:
    i2c_bus: int = 1
    address: int = 0x40
    retries: int = 3
    retry_delay_s: float = 0.05
    expect_reset_state: bool = False


@dataclass
class DiagnosticSummary:
    timestamp_utc: str
    i2c_bus: int
    address: int
    address_hex: str
    register_count: int
    excluded_registers: list[int]
    reads_attempted: int
    reads_succeeded: int
    reads_failed: int
    reset_mismatches: int
    expect_reset_state: bool
    exit_code: int
    registers: list[dict[str, object]]

    def to_dict(self) -> dict[str, object]:
        return {
            "timestamp_utc": self.timestamp_utc,
            "i2c_bus": self.i2c_bus,
            "address": self.address,
            "address_hex": self.address_hex,
            "register_count": self.register_count,
            "excluded_registers": self.excluded_registers,
            "reads_attempted": self.reads_attempted,
            "reads_succeeded": self.reads_succeeded,
            "reads_failed": self.reads_failed,
            "reset_mismatches": self.reset_mismatches,
            "expect_reset_state": self.expect_reset_state,
            "exit_code": self.exit_code,
            "registers": self.registers,
        }


class Pca9685ReadOnlyDiagnostic:
    """Bounded read-only PCA9685 register inspector with JSONL attempt logging."""

    def __init__(
        self,
        config: DiagnosticConfig,
        *,
        transport_factory: Optional[Callable[[int], Pca9685ReadOnlyTransport]] = None,
        sleep: Callable[[float], None] = time.sleep,
        stdout: TextIO = sys.stdout,
        attempt_log: Optional[TextIO] = None,
    ):
        self.config = config
        self._sleep = sleep
        self._stdout = stdout
        self._attempt_log = attempt_log
        if transport_factory is None:
            transport_factory = Smbus2Pca9685ReadOnlyTransport
        self._transport_factory = transport_factory
        self.attempt_logs: list[ReadAttemptLog] = []

    def _log_attempt(self, entry: ReadAttemptLog) -> None:
        self.attempt_logs.append(entry)
        line = json.dumps(entry.to_dict(), sort_keys=True)
        if self._attempt_log is not None:
            self._attempt_log.write(line + "\n")
            self._attempt_log.flush()

    def _read_register_with_retries(
        self,
        transport: Pca9685ReadOnlyTransport,
        spec: RegisterSpec,
    ) -> RegisterReadResult:
        attempts: list[ReadAttemptLog] = []
        actual_byte: Optional[int] = None
        success = False

        for attempt in range(1, self.config.retries + 1):
            timestamp = utc_now_iso()
            try:
                actual_byte = int(transport.read_register(self.config.address, spec.address)) & 0xFF
                attempts.append(
                    ReadAttemptLog(
                        timestamp_utc=timestamp,
                        register_name=spec.name,
                        address=spec.address,
                        address_hex=format_hex(spec.address),
                        reset_value=spec.reset_value,
                        reset_value_hex=format_hex(spec.reset_value),
                        actual_byte=actual_byte,
                        actual_byte_hex=format_hex(actual_byte),
                        status="success",
                        errno=None,
                        exception=None,
                        attempt=attempt,
                        retry_count=self.config.retries,
                    )
                )
                success = True
                break
            except OSError as exc:
                attempts.append(
                    ReadAttemptLog(
                        timestamp_utc=timestamp,
                        register_name=spec.name,
                        address=spec.address,
                        address_hex=format_hex(spec.address),
                        reset_value=spec.reset_value,
                        reset_value_hex=format_hex(spec.reset_value),
                        actual_byte=None,
                        actual_byte_hex=None,
                        status="error",
                        errno=int(exc.errno) if exc.errno is not None else None,
                        exception=str(exc),
                        attempt=attempt,
                        retry_count=self.config.retries,
                    )
                )
                if attempt < self.config.retries:
                    self._sleep(self.config.retry_delay_s * attempt)

        for entry in attempts:
            self._log_attempt(entry)

        return RegisterReadResult(spec=spec, actual_byte=actual_byte, success=success, attempts=tuple(attempts))

    def run(self) -> int:
        transport = self._transport_factory(self.config.i2c_bus)
        results: list[RegisterReadResult] = []
        try:
            for spec in REGISTER_SPECS:
                results.append(self._read_register_with_retries(transport, spec))
        finally:
            transport.close()

        reads_failed = sum(1 for result in results if not result.success)
        reads_succeeded = len(results) - reads_failed
        reset_mismatches = 0
        if self.config.expect_reset_state:
            for result in results:
                if result.success and result.actual_byte != result.spec.reset_value:
                    reset_mismatches += 1

        exit_code = 0
        if reads_failed:
            exit_code = 1
        elif self.config.expect_reset_state and reset_mismatches:
            exit_code = 2

        register_rows: list[dict[str, object]] = []
        for result in results:
            row: dict[str, object] = {
                "register_name": result.spec.name,
                "address": result.spec.address,
                "address_hex": format_hex(result.spec.address),
                "reset_value": result.spec.reset_value,
                "reset_value_hex": format_hex(result.spec.reset_value),
                "actual_byte": result.actual_byte,
                "actual_byte_hex": format_hex(result.actual_byte) if result.actual_byte is not None else None,
                "success": result.success,
            }
            if self.config.expect_reset_state and result.success:
                row["reset_match"] = result.actual_byte == result.spec.reset_value
            register_rows.append(row)

        summary = DiagnosticSummary(
            timestamp_utc=utc_now_iso(),
            i2c_bus=self.config.i2c_bus,
            address=self.config.address,
            address_hex=format_hex(self.config.address),
            register_count=len(REGISTER_SPECS),
            excluded_registers=list(EXCLUDED_ALL_LED_REGISTERS),
            reads_attempted=len(results),
            reads_succeeded=reads_succeeded,
            reads_failed=reads_failed,
            reset_mismatches=reset_mismatches,
            expect_reset_state=self.config.expect_reset_state,
            exit_code=exit_code,
            registers=register_rows,
        )
        self._stdout.write(json.dumps(summary.to_dict(), sort_keys=True) + "\n")
        self._stdout.flush()
        return exit_code


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only PCA9685 register diagnostic using smbus2 I2C_RDWR."
    )
    parser.add_argument("--i2c-bus", type=int, default=1, help="Linux I2C bus number")
    parser.add_argument("--address", type=lambda value: int(value, 0), default=0x40, help="PCA9685 I2C address")
    parser.add_argument("--retries", type=int, default=3, help="read attempts per register")
    parser.add_argument("--retry-delay-s", type=float, default=0.05, help="delay multiplier between read retries")
    parser.add_argument("--output", type=str, default=None, help="JSONL path for per-attempt logs")
    parser.add_argument(
        "--expect-reset-state",
        action="store_true",
        help="exit nonzero when any read value differs from PCA9685 power-on reset",
    )
    return parser


def run_from_args(
    args: argparse.Namespace,
    *,
    transport_factory: Optional[Callable[[int], Pca9685ReadOnlyTransport]] = None,
    sleep: Callable[[float], None] = time.sleep,
    stdout: TextIO = sys.stdout,
) -> int:
    if args.retries < 1:
        raise ValueError("retries must be at least 1")
    if args.retry_delay_s < 0:
        raise ValueError("retry_delay_s must not be negative")

    config = DiagnosticConfig(
        i2c_bus=int(args.i2c_bus),
        address=int(args.address),
        retries=int(args.retries),
        retry_delay_s=float(args.retry_delay_s),
        expect_reset_state=bool(args.expect_reset_state),
    )

    attempt_log: Optional[TextIO] = None
    if args.output:
        attempt_log = open(args.output, "w", encoding="utf-8")

    try:
        diagnostic = Pca9685ReadOnlyDiagnostic(
            config,
            transport_factory=transport_factory,
            sleep=sleep,
            stdout=stdout,
            attempt_log=attempt_log,
        )
        return diagnostic.run()
    finally:
        if attempt_log is not None:
            attempt_log.close()


def main(argv: Optional[Sequence[str]] = None) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    raise SystemExit(run_from_args(args))


if __name__ == "__main__":
    main()
