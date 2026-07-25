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
from dinergate_robot.servo_backend import ServoWriteError  # noqa: E402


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
    def close(self):
        pass


class FakeBackend:
    frequency_hz = 50

    def __init__(self, *, fail_on=None):
        self.fail_on = fail_on
        self.pulses = []
        self.offs = []

    def write_pulse_us(self, channel, pulse_us):
        if self.fail_on == (channel, pulse_us):
            raise ServoWriteError("forced failure")
        self.pulses.append((channel, pulse_us))

    def off_channel(self, channel):
        self.offs.append(channel)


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
            created["channels"] = tuple(cal.channel for cal in calibrations)
            created["kwargs"] = kwargs

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", MainFakeBackend)
    monkeypatch.setattr(bench_module, "SenseHatCue", lambda enabled=True: FakeCue())

    assert main(["--enable-motion", "--channels", "4", "--neutral-hold-s", "0", "--offset-hold-s", "0"]) == 0
    assert created["channels"] == (4,)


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
