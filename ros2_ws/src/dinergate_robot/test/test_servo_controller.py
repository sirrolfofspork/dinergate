"""Unit tests for servo controller backend construction and cleanup."""

from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

sys.modules.setdefault("rclpy", MagicMock())
sys.modules.setdefault(
    "rclpy.node",
    SimpleNamespace(Node=object),
)
sys.modules.setdefault(
    "sensor_msgs.msg",
    SimpleNamespace(JointState=MagicMock()),
)
sys.modules.setdefault(
    "std_msgs.msg",
    SimpleNamespace(String=MagicMock()),
)

import pytest  # noqa: E402

from dinergate_robot.servo_backend import (  # noqa: E402
    PCA9685_MODE1,
    ServoSafetyError,
    ServoWriteError,
    effective_frequency_from_prescale,
    target_prescale_for_frequency,
)
from dinergate_robot.servo_controller import ServoController  # noqa: E402
from dinergate_robot import LEG_NAMES  # noqa: E402
from test_servo_backend import FakeTransport, build_hardware_backend  # noqa: E402


class FakeParam:
    def __init__(self, value):
        self.value = value


class FakeLogger:
    def __init__(self):
        self.messages = []

    def info(self, message):
        self.messages.append(("info", message))

    def error(self, message):
        self.messages.append(("error", message))

    def fatal(self, message):
        self.messages.append(("fatal", message))


def make_controller(**overrides):
    defaults = {
        "use_mock_hardware": True,
        "enable_servo_output": False,
        "channels": [0, 1, 2, 3],
        "neutral_pulse_us": [1500, 1500, 1500, 1500],
        "min_angle_rad": [-0.25, -0.25, -0.25, -0.25],
        "max_angle_rad": [0.25, 0.25, 0.25, 0.25],
        "direction": [1, -1, 1, -1],
        "pca9685_address": 0x40,
        "pwm_frequency_hz": 50,
        "i2c_bus": 1,
        "write_retries": 3,
        "retry_delay_s": 0.05,
        "update_timeout_s": 0.25,
    }
    defaults.update(overrides)
    params = {name: FakeParam(value) for name, value in defaults.items()}
    controller = ServoController.__new__(ServoController)
    controller.get_parameter = lambda name: params[name]
    controller._logger = FakeLogger()
    controller.get_logger = lambda: controller._logger
    return controller


def test_build_backend_mock_skips_prepare_and_logs_nothing():
    controller = make_controller()
    backend = controller._build_backend()

    assert backend.frequency_hz == 50
    assert controller._logger.messages == []


def test_build_backend_logs_successful_hardware_preparation(monkeypatch):
    fake_transport = FakeTransport()
    controller = make_controller(use_mock_hardware=False, enable_servo_output=True)
    monkeypatch.setattr(
        "dinergate_robot.servo_controller.build_servo_backend",
        lambda config, **kwargs: build_hardware_backend(fake_transport),
    )

    backend = controller._build_backend()
    target_prescale = target_prescale_for_frequency(50)
    effective_hz = effective_frequency_from_prescale(target_prescale)

    assert backend.is_prepared is True
    info_messages = [message for level, message in controller._logger.messages if level == "info"]
    assert len(info_messages) == 1
    assert "requested_frequency_hz=50" in info_messages[0]
    assert f"prescale=0x{target_prescale:02x}" in info_messages[0]
    assert f"effective_frequency_hz={effective_hz:.6f}" in info_messages[0]
    assert "controls_written=True" in info_messages[0]
    assert "already_ready=False" in info_messages[0]


def test_build_backend_deinits_when_prepare_raises_safety_error(monkeypatch):
    class UnsafePrepareBackend:
        def __init__(self):
            self.transport = FakeTransport()
            self.deinitialized = False

        def prepare_for_output(self):
            raise ServoSafetyError("unsafe channel state")

        def deinit(self):
            self.deinitialized = True
            self.transport.close()

    unsafe = UnsafePrepareBackend()
    controller = make_controller(use_mock_hardware=False, enable_servo_output=True)
    monkeypatch.setattr(
        "dinergate_robot.servo_controller.build_servo_backend",
        lambda config, **kwargs: unsafe,
    )

    with pytest.raises(ServoSafetyError, match="unsafe channel state"):
        controller._build_backend()

    assert unsafe.deinitialized is True
    assert unsafe.transport.closed is True
    error_messages = [message for level, message in controller._logger.messages if level == "error"]
    assert any("preparation refused" in message for message in error_messages)


def test_build_backend_deinits_when_prepare_raises_write_error(monkeypatch):
    fake_transport = FakeTransport(fail_reads={PCA9685_MODE1: 1})
    controller = make_controller(use_mock_hardware=False, enable_servo_output=True)
    monkeypatch.setattr(
        "dinergate_robot.servo_controller.build_servo_backend",
        lambda config, **kwargs: build_hardware_backend(fake_transport),
    )

    with pytest.raises(ServoWriteError, match="read failed"):
        controller._build_backend()

    assert fake_transport.closed is True
    error_messages = [message for level, message in controller._logger.messages if level == "error"]
    assert any("preparation I/O failed" in message for message in error_messages)


def test_build_backend_preserves_prepare_error_when_cleanup_also_fails(monkeypatch):
    class FailingCleanupBackend:
        transport = FakeTransport()

        def prepare_for_output(self):
            raise ServoWriteError("prepare failed")

        def deinit(self):
            raise RuntimeError("cleanup failed")

    controller = make_controller(use_mock_hardware=False, enable_servo_output=True)
    monkeypatch.setattr(
        "dinergate_robot.servo_controller.build_servo_backend",
        lambda config, **kwargs: FailingCleanupBackend(),
    )

    with pytest.raises(ServoWriteError, match="prepare failed"):
        controller._build_backend()

    cleanup_errors = [message for level, message in controller._logger.messages if level == "error"]
    assert any("cleanup after preparation failure also failed" in message for message in cleanup_errors)


def test_build_backend_deinits_on_unexpected_prepare_error(monkeypatch):
    class UnexpectedPrepareBackend:
        def __init__(self):
            self.deinitialized = False

        def prepare_for_output(self):
            raise RuntimeError("unexpected preparation failure")

        def deinit(self):
            self.deinitialized = True

    backend = UnexpectedPrepareBackend()
    controller = make_controller(use_mock_hardware=False, enable_servo_output=True)
    monkeypatch.setattr(
        "dinergate_robot.servo_controller.build_servo_backend",
        lambda config, **kwargs: backend,
    )

    with pytest.raises(RuntimeError, match="unexpected preparation failure"):
        controller._build_backend()

    assert backend.deinitialized is True
    error_messages = [message for level, message in controller._logger.messages if level == "error"]
    assert any("failed unexpectedly" in message for message in error_messages)


class FakeTime:
    def __init__(self, nanoseconds):
        self.nanoseconds = nanoseconds

    def __sub__(self, other):
        return FakeDuration(self.nanoseconds - other.nanoseconds)


class FakeDuration:
    def __init__(self, nanoseconds):
        self.nanoseconds = nanoseconds


class FakeClock:
    def __init__(self, now_ns=0):
        self._now_ns = now_ns

    def now(self):
        return FakeTime(self._now_ns)

    def advance(self, seconds):
        self._now_ns += int(seconds * 1e9)


class FakeRuntimeBackend:
    def __init__(self):
        self.write_calls = []
        self.off_calls = 0
        self.write_error = None
        self.off_error = None

    def write_angles(self, angles):
        self.write_calls.append(list(angles))
        if self.write_error is not None:
            raise self.write_error

    def all_off(self):
        self.off_calls += 1
        if self.off_error is not None:
            raise self.off_error


def valid_target(positions=(0.0, 0.0, 0.0, 0.0)):
    return SimpleNamespace(name=list(LEG_NAMES), position=list(positions))


def make_runtime_controller(clock, backend, **overrides):
    controller = make_controller(update_timeout_s=0.25, **overrides)
    controller.get_clock = lambda: clock
    controller.backend = backend
    controller._timeout_disarmed = False
    controller._fault_disarmed = False
    controller.last_target = clock.now()
    published = []
    controller.publish_state = lambda value: published.append(value)
    controller._published = published
    return controller


def test_watchdog_timeout_calls_all_off_and_publishes_once():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    controller = make_runtime_controller(clock, backend)

    clock.advance(0.30)
    controller.watchdog()

    assert backend.off_calls == 1
    assert controller._published == ["timeout_disarmed"]
    assert controller._timeout_disarmed is True


def test_repeated_watchdog_ticks_after_timeout_are_no_ops():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    controller = make_runtime_controller(clock, backend)

    clock.advance(0.30)
    controller.watchdog()
    controller.watchdog()
    controller.watchdog()

    assert backend.off_calls == 1
    assert controller._published == ["timeout_disarmed"]


def test_valid_target_after_timeout_writes_first_clears_latch_and_publishes_tracking():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    controller = make_runtime_controller(clock, backend)

    clock.advance(0.30)
    controller.watchdog()
    before = clock.now()
    clock.advance(0.05)
    controller.on_targets(valid_target((0.1, 0.0, -0.1, 0.0)))

    assert backend.write_calls == [[0.1, 0.0, -0.1, 0.0]]
    assert backend.off_calls == 1
    assert controller._timeout_disarmed is False
    assert controller.last_target.nanoseconds == clock.now().nanoseconds
    assert controller.last_target.nanoseconds > before.nanoseconds
    assert controller._published[-1] == "tracking_mock"


def test_invalid_target_after_timeout_does_not_rearm():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    controller = make_runtime_controller(clock, backend)

    clock.advance(0.30)
    controller.watchdog()
    controller.on_targets(SimpleNamespace(name=["wrong"], position=[0.0]))

    assert backend.write_calls == []
    assert backend.off_calls == 1
    assert controller._timeout_disarmed is True
    assert controller._published == ["timeout_disarmed"]


@pytest.mark.parametrize("write_error", [ServoWriteError("write failed"), ServoSafetyError("unsafe")])
def test_write_error_enters_fault_and_attempts_all_off(write_error):
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    backend.write_error = write_error
    controller = make_runtime_controller(clock, backend)

    controller.on_targets(valid_target())

    assert backend.write_calls == [[0.0, 0.0, 0.0, 0.0]]
    assert backend.off_calls == 1
    assert controller._fault_disarmed is True
    assert controller._published == ["fault_disarmed"]
    error_messages = [message for level, message in controller._logger.messages if level == "error"]
    assert any("Servo write failed" in message for message in error_messages)


def test_fault_cleanup_failure_preserves_initiating_fault_and_remains_latched():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    backend.write_error = ServoWriteError("write failed")
    backend.off_error = RuntimeError("cleanup failed")
    controller = make_runtime_controller(clock, backend)

    controller.on_targets(valid_target())

    assert backend.off_calls == 1
    assert controller._fault_disarmed is True
    assert controller._published == ["fault_disarmed"]
    error_messages = [message for level, message in controller._logger.messages if level == "error"]
    assert any("Servo write failed" in message and "write failed" in message for message in error_messages)
    assert any("Fault cleanup failed" in message and "cleanup failed" in message for message in error_messages)


def test_later_targets_and_watchdog_after_fault_perform_zero_hardware_calls():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    backend.write_error = ServoSafetyError("unsafe")
    controller = make_runtime_controller(clock, backend)

    controller.on_targets(valid_target())
    backend.write_calls.clear()
    backend.off_calls = 0
    controller._published.clear()

    controller.on_targets(valid_target())
    controller.on_targets(SimpleNamespace(name=["wrong"], position=[0.0]))
    clock.advance(1.0)
    controller.watchdog()

    assert backend.write_calls == []
    assert backend.off_calls == 0
    assert controller._published == []
    assert controller._fault_disarmed is True


def test_watchdog_cleanup_failure_enters_fault_exactly_once():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    backend.off_error = RuntimeError("off failed")
    controller = make_runtime_controller(clock, backend)

    clock.advance(0.30)
    controller.watchdog()
    controller.watchdog()

    assert backend.off_calls == 1
    assert controller._fault_disarmed is True
    assert controller._timeout_disarmed is True
    assert controller._published == ["fault_disarmed"]
    error_messages = [message for level, message in controller._logger.messages if level == "error"]
    assert any("Watchdog cleanup failed" in message for message in error_messages)


def test_successful_target_before_timeout_does_not_call_all_off():
    clock = FakeClock()
    backend = FakeRuntimeBackend()
    controller = make_runtime_controller(clock, backend)

    controller.on_targets(valid_target((0.05, 0.0, 0.0, 0.0)))
    clock.advance(0.10)
    controller.watchdog()

    assert backend.write_calls == [[0.05, 0.0, 0.0, 0.0]]
    assert backend.off_calls == 0
    assert controller._published == ["tracking_mock"]
    assert controller._timeout_disarmed is False
