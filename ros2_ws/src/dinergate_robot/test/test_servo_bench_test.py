"""Tests for the supervised servo bench utility."""

from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot import servo_bench_test as bench_module  # noqa: E402
from dinergate_robot.servo_bench_test import (  # noqa: E402
    build_phases,
    main,
    parse_channels,
    run_servo_sequence,
)
from dinergate_robot.servo_backend import ServoSafetyError, ServoWriteError  # noqa: E402


class FakeCue:
    def __init__(self):
        self.events = []

    def fill(self, color, label):
        self.events.append(("fill", label, color))

    def countdown(self, sleep):
        self.events.append(("countdown",))

    def clear(self):
        self.events.append(("clear",))


class FakeTransport:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class FakeBackend:
    frequency_hz = 50

    def __init__(self, *, fail_on=None):
        self.fail_on = fail_on
        self.pulses = []
        self.offs = []
        self.prepared = False
        self.deinitialized = False

    @property
    def effective_frequency_hz(self) -> float:
        return float(self.frequency_hz)

    def prepare_for_output(self):
        self.prepared = True
        return None

    def write_pulse_us(self, channel, pulse_us):
        if self.fail_on == (channel, pulse_us):
            raise ServoWriteError("forced failure")
        self.pulses.append((channel, pulse_us))

    def off_channel(self, channel):
        self.offs.append(channel)

    def deinit(self):
        self.deinitialized = True
        self.transport.close()


def test_parse_channels_accepts_comma_list():
    assert parse_channels("0, 1,2,3") == (0, 1, 2, 3)


def test_parse_channels_rejects_empty_and_out_of_range():
    with pytest.raises(Exception):
        parse_channels("")
    with pytest.raises(Exception):
        parse_channels("16")


def test_build_phases_uses_expected_names_and_pulses():
    phases = build_phases(1500, 1750, 1250, 0.4, 0.9)

    assert [(phase.name, phase.pulse_us, phase.duration_s) for phase in phases] == [
        ("neutral", 1500, 0.4),
        ("positive", 1750, 0.9),
        ("negative", 1250, 0.9),
    ]


def test_main_refuses_without_enable_motion(capsys):
    assert main(["--channels", "0"]) == 2
    assert "REFUSING_MOTION" in capsys.readouterr().out


def test_run_servo_sequence_runs_each_channel_and_cleans_up():
    backend = FakeBackend()
    cue = FakeCue()
    phases = build_phases(1500, 1750, 1250, 0, 0)

    completed = run_servo_sequence(backend, channels=(0, 1), phases=phases, cue=cue, sleep=lambda _s: None)

    assert completed == 2
    assert backend.pulses == [
        (0, 1500),
        (0, 1750),
        (0, 1250),
        (1, 1500),
        (1, 1750),
        (1, 1250),
    ]
    assert backend.offs == [0, 1, 0, 1]
    assert ("countdown",) in cue.events
    assert cue.events[-1] == ("clear",)


def test_main_with_enable_motion_accepts_single_nonzero_channel(monkeypatch):
    created = {}

    class MainFakeBackend(FakeBackend):
        def __init__(self, calibrations, **kwargs):
            super().__init__()
            self.calibrations = calibrations
            self.transport = FakeTransport()
            self.kwargs = kwargs
            created["channels"] = tuple(cal.channel for cal in calibrations)
            created["kwargs"] = kwargs
            created["prepared"] = False

        def prepare_for_output(self):
            created["prepared"] = True
            return type(
                "Prep",
                (),
                {
                    "effective_frequency_hz": 50.028816598360656,
                    "controls_written": False,
                    "already_ready": True,
                },
            )()

        def deinit(self):
            self.deinitialized = True
            self.transport.close()
            created["deinitialized"] = True

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", MainFakeBackend)
    monkeypatch.setattr(bench_module, "SenseHatCue", lambda enabled=True: FakeCue())

    assert main(["--enable-motion", "--channels", "4", "--neutral-hold-s", "0", "--offset-hold-s", "0"]) == 0
    assert created["channels"] == (4,)
    assert created["prepared"] is True
    assert created.get("deinitialized") is True


def test_main_deinitializes_when_prepare_fails(monkeypatch):
    created = {}

    class FailingPrepareBackend(FakeBackend):
        def __init__(self, calibrations, **kwargs):
            super().__init__()
            self.transport = FakeTransport()

        def prepare_for_output(self):
            raise ServoSafetyError("unsafe channel state")

        def deinit(self):
            self.deinitialized = True
            self.transport.close()
            created["deinitialized"] = True

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", FailingPrepareBackend)

    assert main(["--enable-motion", "--channels", "0"]) == 2
    assert created["deinitialized"] is True


def test_main_success_deinitializes_backend(monkeypatch, capsys):
    instances = []

    class SuccessBackend(FakeBackend):
        def __init__(self, calibrations, **kwargs):
            super().__init__()
            self.transport = FakeTransport()
            instances.append(self)

        def prepare_for_output(self):
            return type(
                "Prep",
                (),
                {
                    "effective_frequency_hz": 50.0,
                    "controls_written": False,
                    "already_ready": True,
                },
            )()

        def deinit(self):
            self.deinitialized = True
            self.transport.close()

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", SuccessBackend)
    monkeypatch.setattr(bench_module, "SenseHatCue", lambda enabled=True: FakeCue())

    assert main(["--enable-motion", "--channels", "0", "--neutral-hold-s", "0", "--offset-hold-s", "0"]) == 0
    assert len(instances) == 1
    assert instances[0].deinitialized is True
    assert instances[0].transport.closed is True
    output = capsys.readouterr().out
    assert "DG_SERVO_BENCH_TEST_DONE" in output
    assert "BACKEND_DEINIT_FAIL" not in output


def test_run_servo_sequence_aborts_on_failed_channel_but_attempts_cleanup():
    backend = FakeBackend(fail_on=(1, 1500))
    cue = FakeCue()
    phases = build_phases(1500, 1750, 1250, 0, 0)

    completed = run_servo_sequence(backend, channels=(0, 1, 2), phases=phases, cue=cue, sleep=lambda _s: None)

    assert completed == 1
    assert backend.pulses == [
        (0, 1500),
        (0, 1750),
        (0, 1250),
    ]
    assert backend.offs == [0, 0, 1, 2]
