"""Tests for the supervised servo bench utility."""

import json
from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot import servo_bench_test as bench_module  # noqa: E402
from dinergate_robot.servo_bench_test import (  # noqa: E402
    SINGLE_SAMPLE_MAX_DURATION_S,
    SOFTWARE_PWM_DISCLAIMER,
    build_phases,
    main,
    parse_channels,
    run_servo_sequence,
    run_single_sample,
    validate_single_sample_request,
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

    def __init__(self, *, fail_on=None, fail_sleep=False, readback=(0, 0, 0, 0x10)):
        self.fail_on = fail_on
        self.fail_sleep = fail_sleep
        self.readback = readback
        self.pulses = []
        self.offs = []
        self.prepared = False
        self.deinitialized = False
        self.prepare_calls = 0

    @property
    def effective_frequency_hz(self) -> float:
        return float(self.frequency_hz)

    def prepare_for_output(self):
        self.prepare_calls += 1
        self.prepared = True
        return type(
            "Prep",
            (),
            {
                "effective_frequency_hz": 50.028816598360656,
                "controls_written": False,
                "already_ready": True,
                "mode1": 0x20,
                "mode2": 0x04,
                "prescale": 0x79,
                "requested_frequency_hz": 50,
            },
        )()

    def write_pulse_us(self, channel, pulse_us):
        if self.fail_on == "write":
            raise ServoWriteError("forced write failure")
        if self.fail_on == (channel, pulse_us):
            raise ServoWriteError("forced failure")
        self.pulses.append((channel, pulse_us))

    def off_channel(self, channel):
        self.offs.append(channel)

    def read_channel_registers(self, channel):
        return self.readback

    def is_channel_full_off(self, channel):
        return self.readback == (0, 0, 0, 0x10)

    def deinit(self):
        self.deinitialized = True
        self.transport.close()


def parse_report(capsys):
    output = capsys.readouterr().out.strip()
    return json.loads(output)


def parse_single_json_stdout(capsys):
    """Parse stdout as exactly one JSON object with no extra non-empty lines."""

    output = capsys.readouterr().out
    lines = [line for line in output.splitlines() if line.strip()]
    assert len(lines) == 1, f"expected one stdout line, got {len(lines)}: {output!r}"
    return json.loads(lines[0])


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


def test_validate_single_sample_request_rejects_multi_channel_and_bounds():
    validate_single_sample_request(channels=(0,), pulse_us=1500, duration_s=0.25)

    with pytest.raises(Exception, match="exactly one channel"):
        validate_single_sample_request(channels=(0, 1), pulse_us=1500, duration_s=0.25)
    with pytest.raises(Exception, match="1400..1600"):
        validate_single_sample_request(channels=(0,), pulse_us=1399, duration_s=0.25)
    with pytest.raises(Exception, match="1400..1600"):
        validate_single_sample_request(channels=(0,), pulse_us=1601, duration_s=0.25)
    with pytest.raises(Exception, match="must be positive"):
        validate_single_sample_request(channels=(0,), pulse_us=1500, duration_s=0.0)
    with pytest.raises(Exception, match="must not exceed"):
        validate_single_sample_request(channels=(0,), pulse_us=1500, duration_s=0.51)


def test_main_refuses_without_enable_motion(capsys):
    assert main(["--channels", "0"]) == 2
    assert "REFUSING_MOTION" in capsys.readouterr().out


def test_single_sample_refuses_without_enable_motion_and_builds_no_backend(monkeypatch, capsys):
    created = {"count": 0}

    class CountingBackend(FakeBackend):
        def __init__(self, *args, **kwargs):
            created["count"] += 1
            super().__init__()
            self.transport = FakeTransport()

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", CountingBackend)

    assert main(["--channels", "0", "--pulse-us", "1500", "--duration-s", "0.25"]) == 2
    report = parse_report(capsys)
    assert report["outcome"] == "refused"
    assert report["mode"] == "single_sample"
    assert created["count"] == 0
    assert SOFTWARE_PWM_DISCLAIMER in report["disclaimer"]


@pytest.mark.parametrize(
    "argv,message",
    [
        (["--enable-motion", "--channels", "0,1", "--pulse-us", "1500", "--duration-s", "0.25"], "exactly one channel"),
        (["--enable-motion", "--channels", "0", "--pulse-us", "1300", "--duration-s", "0.25"], "1400..1600"),
        (["--enable-motion", "--channels", "0", "--pulse-us", "1500", "--duration-s", "0"], "must be positive"),
        (["--enable-motion", "--channels", "0", "--pulse-us", "1500", "--duration-s", "0.75"], "must not exceed"),
        (["--enable-motion", "--channels", "0", "--pulse-us", "1500"], "requires both --pulse-us and --duration-s"),
    ],
)
def test_single_sample_invalid_arguments_reject_before_backend(monkeypatch, capsys, argv, message):
    created = {"count": 0}

    class CountingBackend(FakeBackend):
        def __init__(self, *args, **kwargs):
            created["count"] += 1
            super().__init__()
            self.transport = FakeTransport()

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", CountingBackend)

    assert main(argv) == 2
    report = parse_report(capsys)
    assert report["outcome"] == "rejected"
    assert message in report["validation_error"]["message"]
    assert created["count"] == 0


def test_run_single_sample_writes_one_pulse_and_verifies_cleanup():
    backend = FakeBackend()
    sleeps = []

    report = run_single_sample(
        backend,
        channel=2,
        pulse_us=1500,
        duration_s=0.25,
        requested_frequency_hz=50,
        sleep=sleeps.append,
        monotonic=lambda: 0.0,
    )

    assert backend.prepare_calls == 1
    assert backend.pulses == [(2, 1500)]
    assert backend.offs == [2]
    assert sleeps == [0.25]
    assert report["outcome"] == "completed"
    assert report["command"]["succeeded"] is True
    assert report["cleanup"]["readback_full_off"] is True
    assert report["ticks"]["requested_tick_count"] == 307
    assert report["ticks"]["effective_tick_count"] == 307
    assert report["disclaimer"] == SOFTWARE_PWM_DISCLAIMER
    assert "motion" not in json.dumps(report).lower() or "does not assert physical servo movement" in report["disclaimer"]


def test_run_single_sample_bounded_sleep_uses_commanded_duration():
    backend = FakeBackend()
    sleeps = []

    run_single_sample(
        backend,
        channel=0,
        pulse_us=1500,
        duration_s=SINGLE_SAMPLE_MAX_DURATION_S,
        requested_frequency_hz=50,
        sleep=sleeps.append,
        monotonic=lambda: 0.0,
    )

    assert sleeps == [SINGLE_SAMPLE_MAX_DURATION_S]


def test_run_single_sample_cleanup_on_write_failure():
    backend = FakeBackend(fail_on="write")

    report = run_single_sample(
        backend,
        channel=0,
        pulse_us=1500,
        duration_s=0.1,
        requested_frequency_hz=50,
        sleep=lambda _s: None,
        monotonic=lambda: 0.0,
    )

    assert backend.pulses == []
    assert backend.offs == [0]
    assert report["command"]["succeeded"] is False
    assert report["cleanup"]["attempted"] is True
    assert report["outcome"] == "failed"


def test_run_single_sample_cleanup_on_sleep_failure():
    backend = FakeBackend()
    monotonic_values = iter([0.0, 0.04])

    def fail_sleep(_duration):
        raise RuntimeError("sleep interrupted")

    report = run_single_sample(
        backend,
        channel=0,
        pulse_us=1500,
        duration_s=0.1,
        requested_frequency_hz=50,
        sleep=fail_sleep,
        monotonic=lambda: next(monotonic_values),
    )

    assert backend.pulses == [(0, 1500)]
    assert backend.offs == [0]
    assert report["command"]["succeeded"] is False
    assert report["command"]["error"]["type"] == "RuntimeError"
    assert report["elapsed_duration_s"] == pytest.approx(0.04)
    assert report["cleanup"]["attempted"] is True
    assert report["outcome"] == "failed"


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
                    "mode1": 0x20,
                    "mode2": 0x04,
                    "prescale": 0x79,
                    "requested_frequency_hz": 50,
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


def test_main_single_sample_success_emits_json_report(monkeypatch, capsys):
    instances = []

    class SingleSampleBackend(FakeBackend):
        def __init__(self, calibrations, **kwargs):
            super().__init__()
            self.transport = FakeTransport()
            instances.append(self)

        def deinit(self):
            self.deinitialized = True
            self.transport.close()

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", SingleSampleBackend)

    assert main(["--enable-motion", "--channels", "0", "--pulse-us", "1500", "--duration-s", "0.25"]) == 0
    report = parse_single_json_stdout(capsys)
    assert report["mode"] == "single_sample"
    assert report["outcome"] == "completed"
    assert report["authorized_scope"] == {
        "channel": 0,
        "pulse_us": 1500,
        "commanded_duration_s": 0.25,
        "maximum_duration_s": 0.5,
    }
    assert len(instances) == 1
    assert instances[0].pulses == [(0, 1500)]
    assert instances[0].offs == [0]
    assert instances[0].deinitialized is True
    assert "deinit_error" not in report


def test_main_single_sample_emits_one_json_object_on_deinit_failure(monkeypatch, capsys):
    class DeinitFailingBackend(FakeBackend):
        def __init__(self, calibrations, **kwargs):
            super().__init__()
            self.transport = FakeTransport()

        def deinit(self):
            raise OSError(121, "Remote I/O error")

    monkeypatch.setattr(bench_module, "Smbus2Pca9685ServoBackend", DeinitFailingBackend)

    assert main(["--enable-motion", "--channels", "0", "--pulse-us", "1500", "--duration-s", "0.25"]) == 1
    report = parse_single_json_stdout(capsys)
    assert report["mode"] == "single_sample"
    assert report["outcome"] == "failed"
    assert report["command"]["succeeded"] is True
    assert report["deinit_error"] == {"type": "OSError", "message": "[Errno 121] Remote I/O error"}
    assert report["cleanup"]["readback_full_off"] is True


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
                    "mode1": 0x20,
                    "mode2": 0x04,
                    "prescale": 0x79,
                    "requested_frequency_hz": 50,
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
