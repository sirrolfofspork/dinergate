"""Hardware-independent tests for the bounded PCA9685 read-only diagnostic."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot.pca9685_readonly_diagnostic import (  # noqa: E402
    EXCLUDED_ALL_LED_REGISTERS,
    PCA9685_ALL_LED_OFF_H,
    PCA9685_ALL_LED_ON_L,
    PCA9685_LED0_ON_L,
    PCA9685_LED15_OFF_H,
    PCA9685_MODE1,
    PCA9685_MODE2,
    PCA9685_PRE_SCALE,
    POWER_ON_RESET_VALUES,
    REGISTER_SPECS,
    DiagnosticConfig,
    Pca9685ReadOnlyDiagnostic,
    Smbus2Pca9685ReadOnlyTransport,
    build_register_specs,
    run_from_args,
)


class FakeReadOnlyTransport:
    """In-memory read-only transport for deterministic diagnostic tests."""

    def __init__(self, _bus_number: int = 1, *, registers: dict[int, int] | None = None, fail_registers=None):
        self.read_calls: list[tuple[int, int]] = []
        self.closed = False
        self.registers = dict(POWER_ON_RESET_VALUES)
        if registers is not None:
            self.registers.update(registers)
        self.fail_registers = dict(fail_registers or {})

    def read_register(self, address: int, register: int) -> int:
        self.read_calls.append((address, register))
        remaining = self.fail_registers.get(register, 0)
        if remaining > 0:
            self.fail_registers[register] = remaining - 1
            raise OSError(121, "Remote I/O error")
        return self.registers.get(register, 0)

    def close(self) -> None:
        self.closed = True


def test_register_slice_covers_exactly_67_registers():
    specs = build_register_specs()
    addresses = [spec.address for spec in specs]

    assert len(specs) == 67
    assert specs[0].name == "MODE1"
    assert specs[0].address == PCA9685_MODE1
    assert specs[0].reset_value == 0x11
    assert specs[1].name == "MODE2"
    assert specs[1].address == PCA9685_MODE2
    assert specs[2].name == "LED0_ON_L"
    assert specs[2].address == PCA9685_LED0_ON_L
    assert specs[-2].name == "LED15_OFF_H"
    assert specs[-2].address == PCA9685_LED15_OFF_H
    assert specs[-1].name == "PRE_SCALE"
    assert specs[-1].address == PCA9685_PRE_SCALE
    assert len(addresses) == len(set(addresses))


def test_all_led_registers_are_explicitly_excluded():
    covered = {spec.address for spec in REGISTER_SPECS}

    assert EXCLUDED_ALL_LED_REGISTERS == (PCA9685_ALL_LED_ON_L, PCA9685_ALL_LED_ON_L + 1, PCA9685_ALL_LED_ON_L + 2, PCA9685_ALL_LED_OFF_H)
    assert all(address not in covered for address in EXCLUDED_ALL_LED_REGISTERS)


def test_read_only_transport_has_no_write_api():
    assert not hasattr(Smbus2Pca9685ReadOnlyTransport, "write")
    assert "write" not in Smbus2Pca9685ReadOnlyTransport.__dict__


def test_successful_run_reads_every_register_once_and_writes_summary(capsys):
    fake = FakeReadOnlyTransport()
    stdout = io.StringIO()
    config = DiagnosticConfig(address=0x40, retries=3)

    diagnostic = Pca9685ReadOnlyDiagnostic(
        config,
        transport_factory=lambda _bus: fake,
        sleep=lambda _seconds: None,
        stdout=stdout,
    )
    exit_code = diagnostic.run()

    assert exit_code == 0
    assert fake.closed is True
    assert len(fake.read_calls) == 67
    assert all(address == 0x40 for address, _register in fake.read_calls)
    assert [register for _address, register in fake.read_calls] == [spec.address for spec in REGISTER_SPECS]

    summary = json.loads(stdout.getvalue().strip())
    assert summary["register_count"] == 67
    assert summary["reads_succeeded"] == 67
    assert summary["reads_failed"] == 0
    assert summary["reset_mismatches"] == 0
    assert summary["exit_code"] == 0
    assert summary["excluded_registers"] == list(EXCLUDED_ALL_LED_REGISTERS)


def test_retry_attempts_are_logged_as_jsonl(tmp_path: Path):
    fake = FakeReadOnlyTransport(fail_registers={PCA9685_MODE1: 2})
    output_path = tmp_path / "attempts.jsonl"
    stdout = io.StringIO()
    config = DiagnosticConfig(retries=3, retry_delay_s=0.0)

    with open(output_path, "w", encoding="utf-8") as attempt_log:
        diagnostic = Pca9685ReadOnlyDiagnostic(
            config,
            transport_factory=lambda _bus: fake,
            sleep=lambda _seconds: None,
            stdout=stdout,
            attempt_log=attempt_log,
        )
        exit_code = diagnostic.run()

    assert exit_code == 0
    lines = output_path.read_text(encoding="utf-8").strip().splitlines()
    mode1_lines = [json.loads(line) for line in lines if json.loads(line)["register_name"] == "MODE1"]
    assert len(mode1_lines) == 3
    assert mode1_lines[0]["status"] == "error"
    assert mode1_lines[0]["attempt"] == 1
    assert mode1_lines[0]["retry_count"] == 3
    assert mode1_lines[0]["errno"] == 121
    assert mode1_lines[0]["actual_byte"] is None
    assert mode1_lines[2]["status"] == "success"
    assert mode1_lines[2]["attempt"] == 3


def test_exhausted_read_errors_exit_nonzero():
    fake = FakeReadOnlyTransport(fail_registers={PCA9685_PRE_SCALE: 3})
    stdout = io.StringIO()
    config = DiagnosticConfig(retries=3, retry_delay_s=0.0)

    diagnostic = Pca9685ReadOnlyDiagnostic(
        config,
        transport_factory=lambda _bus: fake,
        sleep=lambda _seconds: None,
        stdout=stdout,
    )
    exit_code = diagnostic.run()

    assert exit_code == 1
    summary = json.loads(stdout.getvalue().strip())
    assert summary["reads_failed"] == 1
    assert summary["exit_code"] == 1


def test_expect_reset_state_exits_nonzero_on_mismatch():
    fake = FakeReadOnlyTransport(registers={PCA9685_MODE2: 0x00})
    stdout = io.StringIO()
    config = DiagnosticConfig(expect_reset_state=True)

    diagnostic = Pca9685ReadOnlyDiagnostic(
        config,
        transport_factory=lambda _bus: fake,
        sleep=lambda _seconds: None,
        stdout=stdout,
    )
    exit_code = diagnostic.run()

    assert exit_code == 2
    summary = json.loads(stdout.getvalue().strip())
    assert summary["reset_mismatches"] == 1
    assert summary["exit_code"] == 2
    mode2_row = next(row for row in summary["registers"] if row["register_name"] == "MODE2")
    assert mode2_row["reset_match"] is False


def test_expect_reset_state_passes_for_power_on_reset_values():
    fake = FakeReadOnlyTransport()
    stdout = io.StringIO()
    config = DiagnosticConfig(expect_reset_state=True)

    diagnostic = Pca9685ReadOnlyDiagnostic(
        config,
        transport_factory=lambda _bus: fake,
        sleep=lambda _seconds: None,
        stdout=stdout,
    )
    exit_code = diagnostic.run()

    assert exit_code == 0
    summary = json.loads(stdout.getvalue().strip())
    assert summary["reset_mismatches"] == 0


def test_run_from_args_honors_output_and_expect_reset_state(tmp_path: Path, monkeypatch):
    fake = FakeReadOnlyTransport()
    monkeypatch.setattr(
        "dinergate_robot.pca9685_readonly_diagnostic.Smbus2Pca9685ReadOnlyTransport",
        lambda bus_number: fake,
    )
    output_path = tmp_path / "attempts.jsonl"
    stdout = io.StringIO()
    args = type(
        "Args",
        (),
        {
            "i2c_bus": 1,
            "address": 0x40,
            "retries": 2,
            "retry_delay_s": 0.0,
            "output": str(output_path),
            "expect_reset_state": True,
        },
    )()

    exit_code = run_from_args(args, stdout=stdout)

    assert exit_code == 0
    assert output_path.exists()
    assert len(output_path.read_text(encoding="utf-8").strip().splitlines()) == 67


def test_invalid_retry_configuration_is_rejected():
    args = type(
        "Args",
        (),
        {
            "i2c_bus": 1,
            "address": 0x40,
            "retries": 0,
            "retry_delay_s": 0.0,
            "output": None,
            "expect_reset_state": False,
        },
    )()

    with pytest.raises(ValueError, match="retries must be at least 1"):
        run_from_args(args, transport_factory=lambda _bus: FakeReadOnlyTransport())
