"""Hardware-independent tests for gated servo backend behavior."""

from pathlib import Path
import sys

import pytest

PACKAGE_ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from dinergate_robot.servo_backend import (  # noqa: E402
    MockServoBackend,
    PCA9685_CANONICAL_MODE1,
    PCA9685_CANONICAL_MODE2,
    PCA9685_LED0_ON_L,
    PCA9685_MODE1,
    PCA9685_MODE2,
    PCA9685_PRE_SCALE,
    ServoBackendConfig,
    ServoConfigurationError,
    ServoSafetyError,
    ServoWriteError,
    Smbus2Pca9685ServoBackend,
    build_servo_backend,
    effective_frequency_from_prescale,
    pulse_us_to_duty_cycle,
    pulse_us_to_tick_count,
    target_prescale_for_frequency,
)

PCA9685_LED15_OFF_H = 0x45


def cold_reset_registers() -> dict[int, int]:
    """Power-on PCA9685 control state observed on Dinergate bench bring-up."""

    return {
        PCA9685_MODE1: 0x11,
        PCA9685_MODE2: 0x04,
        PCA9685_PRE_SCALE: 0x1E,
    }


def canonical_ready_registers(frequency_hz: int = 50) -> dict[int, int]:
    prescale = target_prescale_for_frequency(frequency_hz)
    return {
        PCA9685_MODE1: PCA9685_CANONICAL_MODE1,
        PCA9685_MODE2: PCA9685_CANONICAL_MODE2,
        PCA9685_PRE_SCALE: prescale,
    }


class FakeTransport:
    def __init__(self, _bus_number=1, *, fail_labels=None, fail_reads=None, initial_registers=None):
        self.writes = []
        self.reads = []
        self.closed = False
        self.failures_before_success = dict(fail_labels or {})
        self.fail_reads = dict(fail_reads or {})
        self.registers = dict(cold_reset_registers())
        if initial_registers:
            self.registers.update(initial_registers)

    def write(self, address, payload):
        key = tuple(payload)
        remaining = self.failures_before_success.get(key, 0)
        if remaining > 0:
            self.failures_before_success[key] = remaining - 1
            raise OSError(121, "Remote I/O error")
        self.writes.append((address, list(payload)))
        if len(payload) == 2:
            self.registers[payload[0]] = payload[1]
        elif len(payload) == 5:
            base = payload[0]
            for index, value in enumerate(payload[1:]):
                self.registers[base + index] = value

    def read_register(self, address, register):
        remaining = self.fail_reads.get(register, 0)
        if remaining > 0:
            self.fail_reads[register] = remaining - 1
            raise OSError(121, "Remote I/O error")
        self.reads.append((address, register))
        return self.registers.get(register, 0)

    def close(self):
        self.closed = True


class MismatchReadbackTransport(FakeTransport):
    """Return stale MODE1 during post-prepare control verification."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._control_writes = 0

    def write(self, address, payload):
        super().write(address, payload)
        if len(payload) == 2 and payload[0] in (PCA9685_MODE1, PCA9685_MODE2, PCA9685_PRE_SCALE):
            self._control_writes += 1

    def read_register(self, address, register):
        value = super().read_register(address, register)
        if self._control_writes >= 4 and register == PCA9685_MODE1:
            return 0x11
        return value


class VerifyCorruptingTransport(FakeTransport):
    """Return mutated channel bytes during post-prepare verification reads."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._control_writes = 0
        self._verify_reads = False

    def write(self, address, payload):
        super().write(address, payload)
        if len(payload) == 2 and payload[0] in (PCA9685_MODE1, PCA9685_MODE2, PCA9685_PRE_SCALE):
            self._control_writes += 1
            if self._control_writes >= 4:
                self._verify_reads = True

    def read_register(self, address, register):
        if self._verify_reads and PCA9685_LED0_ON_L <= register <= PCA9685_LED15_OFF_H:
            self.reads.append((address, register))
            return 0x01
        return super().read_register(address, register)


def build_hardware_backend(fake_transport, *, frequency_hz=50, channels=(0, 1, 2, 3)):
    channel_list = tuple(channels)
    config = ServoBackendConfig(
        use_mock_hardware=False,
        enable_servo_output=True,
        channels=channel_list,
        neutral_pulse_us=tuple(1500 for _ in channel_list),
        min_angle_rad=tuple(-0.25 for _ in channel_list),
        max_angle_rad=tuple(0.25 for _ in channel_list),
        direction=tuple((1, -1, 1, -1)[index % 4] for index in range(len(channel_list))),
        pwm_frequency_hz=frequency_hz,
    )
    return build_servo_backend(config, transport_factory=lambda _bus: fake_transport)


def control_write_payloads(target_prescale: int) -> list[list[int]]:
    return [
        [PCA9685_MODE1, 0x10],
        [PCA9685_PRE_SCALE, target_prescale],
        [PCA9685_MODE2, PCA9685_CANONICAL_MODE2],
        [PCA9685_MODE1, PCA9685_CANONICAL_MODE1],
    ]


def channel_register_base(channel: int) -> int:
    return PCA9685_LED0_ON_L + 4 * channel


def channel_register_tuple(registers: dict[int, int], channel: int) -> tuple[int, int, int, int]:
    base = channel_register_base(channel)
    return (
        registers.get(base, 0),
        registers.get(base + 1, 0),
        registers.get(base + 2, 0),
        registers.get(base + 3, 0),
    )


def is_channel_full_off(registers: dict[int, int], channel: int) -> bool:
    return channel_register_tuple(registers, channel) == (0, 0, 0, 0x10)


def off_channel_payload(channel: int) -> list[int]:
    base = channel_register_base(channel)
    return [base, 0, 0, 0, 0x10]


def motion_payload(channel: int, pulse_us: int, *, frequency_hz: int = 50) -> list[int]:
    effective_hz = effective_frequency_from_prescale(target_prescale_for_frequency(frequency_hz))
    tick_count = pulse_us_to_tick_count(pulse_us, effective_hz)
    base = channel_register_base(channel)
    return [base, 0, 0, tick_count & 0xFF, tick_count >> 8]


def test_default_backend_is_mock_and_inert():
    backend = build_servo_backend(ServoBackendConfig())

    assert isinstance(backend, MockServoBackend)
    backend.write_angles([0.0, 0.0, 0.0, 0.0])
    assert backend.last_pulses_us == (1500, 1500, 1500, 1500)


def test_mock_prepare_for_output_is_noop():
    backend = build_servo_backend(ServoBackendConfig())
    state = backend.prepare_for_output()

    assert state.already_ready is True
    assert state.controls_written is False
    assert state.requested_frequency_hz == 50
    assert state.effective_frequency_hz == pytest.approx(effective_frequency_from_prescale(state.prescale))
    backend.write_angles([0.0, 0.0, 0.0, 0.0])
    assert backend.last_pulses_us == (1500, 1500, 1500, 1500)


def test_mock_prepare_uses_configured_frequency():
    backend = build_servo_backend(ServoBackendConfig(pwm_frequency_hz=100))
    state = backend.prepare_for_output()

    assert backend.frequency_hz == 100
    assert state.requested_frequency_hz == 100
    assert state.prescale == target_prescale_for_frequency(100)
    assert state.effective_frequency_hz == pytest.approx(effective_frequency_from_prescale(state.prescale))


def test_hardware_requires_explicit_output_gate_before_transport_runs():
    called = False

    def forbidden_transport_factory(_bus_number):
        nonlocal called
        called = True
        raise AssertionError("transport factory must not run when safety gate is closed")

    config = ServoBackendConfig(use_mock_hardware=False, enable_servo_output=False)

    with pytest.raises(ServoSafetyError):
        build_servo_backend(config, transport_factory=forbidden_transport_factory)
    assert called is False


def test_hardware_backend_constructs_only_after_both_gates_without_register_io():
    fake_transport = FakeTransport()
    backend = build_hardware_backend(fake_transport)

    assert isinstance(backend, Smbus2Pca9685ServoBackend)
    assert fake_transport.writes == []
    assert fake_transport.reads == []
    backend.deinit()
    assert fake_transport.writes == [
        (0x40, [0x06, 0, 0, 0, 0x10]),
        (0x40, [0x0A, 0, 0, 0, 0x10]),
        (0x40, [0x0E, 0, 0, 0, 0x10]),
        (0x40, [0x12, 0, 0, 0, 0x10]),
    ]
    assert fake_transport.closed is True


def test_motion_before_prepare_refuses_with_zero_channel_writes():
    fake_transport = FakeTransport()
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(ServoSafetyError, match="not prepared"):
        backend.write_angles([0.0, 0.0, 0.0, 0.0])

    assert fake_transport.writes == []


def test_prepare_from_cold_reset_uses_exact_four_control_writes():
    fake_transport = FakeTransport()
    backend = build_hardware_backend(fake_transport)
    target_prescale = target_prescale_for_frequency(50)

    state = backend.prepare_for_output()

    assert state.controls_written is True
    assert state.already_ready is False
    assert fake_transport.writes == [(0x40, payload) for payload in control_write_payloads(target_prescale)]
    assert backend.is_prepared is True
    assert state.effective_frequency_hz == pytest.approx(effective_frequency_from_prescale(target_prescale))


def test_prepare_when_already_ready_issues_zero_control_writes():
    target_prescale = target_prescale_for_frequency(50)
    fake_transport = FakeTransport(initial_registers=canonical_ready_registers())
    backend = build_hardware_backend(fake_transport)

    state = backend.prepare_for_output()

    assert state.controls_written is False
    assert state.already_ready is True
    assert fake_transport.writes == []
    assert backend.is_prepared is True


def test_prepare_refuses_active_channel_without_control_writes():
    fake_transport = FakeTransport(initial_registers={PCA9685_LED0_ON_L + 4: 0x01})
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(ServoSafetyError, match="not safely disabled"):
        backend.prepare_for_output()

    assert fake_transport.writes == []
    assert backend.is_prepared is False


def test_prepare_refuses_active_nonconfigured_channel_without_writes():
    channel_5_on_l = PCA9685_LED0_ON_L + 4 * 5
    fake_transport = FakeTransport(initial_registers={channel_5_on_l: 0x01})
    backend = build_hardware_backend(fake_transport, channels=(0,))

    with pytest.raises(ServoSafetyError, match="channel 5"):
        backend.prepare_for_output()

    assert fake_transport.writes == []
    assert backend.is_prepared is False


def test_prepare_accepts_all_zero_and_full_off_channel_states():
    target_prescale = target_prescale_for_frequency(50)
    registers = dict(canonical_ready_registers())
    registers[PCA9685_LED0_ON_L + 3] = 0x10
    fake_transport = FakeTransport(initial_registers=registers)
    backend = build_hardware_backend(fake_transport)

    state = backend.prepare_for_output()

    assert state.already_ready is True
    assert fake_transport.writes == []


def test_prepare_read_failure_remains_unprepared():
    fake_transport = FakeTransport(fail_reads={PCA9685_MODE1: 1})
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(ServoWriteError, match="read failed"):
        backend.prepare_for_output()

    assert backend.is_prepared is False
    assert fake_transport.writes == []


def test_prepare_control_write_failure_remains_unprepared_and_attempts_cleanup():
    target_prescale = target_prescale_for_frequency(50)
    fail_payload = tuple([PCA9685_PRE_SCALE, target_prescale])
    fake_transport = FakeTransport(fail_labels={fail_payload: 3})
    backend = build_hardware_backend(fake_transport, channels=(0,))

    with pytest.raises(ServoWriteError):
        backend.prepare_for_output()

    assert backend.is_prepared is False
    assert fake_transport.writes[0] == (0x40, [PCA9685_MODE1, 0x10])
    assert any(write[1][0] == PCA9685_LED0_ON_L for write in fake_transport.writes)


def test_prepare_verification_mismatch_remains_unprepared():
    fake_transport = MismatchReadbackTransport()
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(ServoSafetyError, match="control verification failed"):
        backend.prepare_for_output()

    assert backend.is_prepared is False


def test_prepare_channel_mutation_during_control_sequence_fails():
    fake_transport = VerifyCorruptingTransport()
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(ServoSafetyError, match="channel registers changed"):
        backend.prepare_for_output()

    assert backend.is_prepared is False


class InterruptingTransport(FakeTransport):
    def read_register(self, address, register):
        raise KeyboardInterrupt


def test_prepare_keyboard_interrupt_propagates_without_cleanup_swallow():
    fake_transport = InterruptingTransport()
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(KeyboardInterrupt):
        backend.prepare_for_output()

    assert backend.is_prepared is False


class UnexpectedFailureTransport(FakeTransport):
    def read_register(self, address, register):
        raise RuntimeError("unexpected transport failure")


def test_prepare_unexpected_exception_invalidates_and_propagates():
    fake_transport = UnexpectedFailureTransport()
    backend = build_hardware_backend(fake_transport)

    with pytest.raises(RuntimeError, match="unexpected transport failure"):
        backend.prepare_for_output()

    assert backend.is_prepared is False
    assert fake_transport.writes == []


def test_prepare_reentry_invalidates_before_reverification():
    fake_transport = FakeTransport(initial_registers=canonical_ready_registers())
    backend = build_hardware_backend(fake_transport)
    backend.prepare_for_output()

    assert backend.is_prepared is True
    backend.prepare_for_output()
    assert backend.is_prepared is True


def test_channel_writes_use_effective_frequency_after_prepare():
    target_prescale = target_prescale_for_frequency(50)
    effective_hz = effective_frequency_from_prescale(target_prescale)
    fake_transport = FakeTransport(initial_registers=canonical_ready_registers())
    backend = build_hardware_backend(fake_transport)
    backend.prepare_for_output()

    backend.write_angles([0.0, 0.0, 0.0, 0.0])

    expected_count = pulse_us_to_tick_count(1500, effective_hz)
    expected_payloads = [
        (0x40, [0x06, 0, 0, expected_count & 0xFF, expected_count >> 8]),
        (0x40, [0x0A, 0, 0, expected_count & 0xFF, expected_count >> 8]),
        (0x40, [0x0E, 0, 0, expected_count & 0xFF, expected_count >> 8]),
        (0x40, [0x12, 0, 0, expected_count & 0xFF, expected_count >> 8]),
    ]
    assert fake_transport.writes == expected_payloads


def test_prepare_is_idempotent_without_rewriting_canonical_controls():
    fake_transport = FakeTransport()
    backend = build_hardware_backend(fake_transport)

    first = backend.prepare_for_output()
    writes_after_first = list(fake_transport.writes)
    second = backend.prepare_for_output()

    assert first.controls_written is True
    assert second.controls_written is False
    assert second.already_ready is True
    assert fake_transport.writes == writes_after_first


def test_runtime_write_failure_invalidates_preparation():
    target_prescale = target_prescale_for_frequency(50)
    effective_count = pulse_us_to_tick_count(1500, effective_frequency_from_prescale(target_prescale))
    payload = [0x06, 0, 0, effective_count & 0xFF, effective_count >> 8]
    fake_transport = FakeTransport(
        initial_registers=canonical_ready_registers(),
        fail_labels={tuple(payload): 3},
    )
    backend = build_hardware_backend(fake_transport, channels=(0,))
    backend.prepare_for_output()

    with pytest.raises(ServoWriteError):
        backend.write_angles([0.0])

    assert backend.is_prepared is False
    with pytest.raises(ServoSafetyError):
        backend.write_angles([0.0])


def test_off_channel_and_all_off_work_while_unprepared():
    fake_transport = FakeTransport()
    backend = build_hardware_backend(fake_transport)

    backend.off_channel(0)
    backend.all_off()

    assert len(fake_transport.writes) == 5
    assert backend.is_prepared is False


def test_pulse_count_matches_bench_observed_counts():
    frequency_hz = effective_frequency_from_prescale(121)

    assert pulse_us_to_tick_count(1500, frequency_hz) == 307
    assert pulse_us_to_tick_count(1600, frequency_hz) == 328
    assert pulse_us_to_tick_count(1750, frequency_hz) == 359
    assert pulse_us_to_tick_count(1250, frequency_hz) == 256


def test_target_prescale_for_50hz_matches_bench_restore():
    assert target_prescale_for_frequency(50) == 0x79


def test_retries_transient_i2c_write_failure():
    target_prescale = target_prescale_for_frequency(50)
    effective_hz = effective_frequency_from_prescale(target_prescale)
    expected_count = pulse_us_to_tick_count(1500, effective_hz)
    payload = [0x06, 0, 0, expected_count & 0xFF, expected_count >> 8]
    fake_transport = FakeTransport(
        initial_registers=canonical_ready_registers(),
        fail_labels={tuple(payload): 2},
    )
    backend = Smbus2Pca9685ServoBackend(
        [ServoBackendConfig().calibrations()[0]],
        transport_factory=lambda _bus: fake_transport,
        write_retries=3,
        retry_delay_s=0,
    )
    backend.prepare_for_output()

    backend.write_angles([0.0])

    assert fake_transport.writes == [(0x40, payload)]
    assert backend.write_log == [(3, payload)]


def test_raises_after_retry_exhaustion():
    target_prescale = target_prescale_for_frequency(50)
    effective_hz = effective_frequency_from_prescale(target_prescale)
    expected_count = pulse_us_to_tick_count(1500, effective_hz)
    payload = [0x06, 0, 0, expected_count & 0xFF, expected_count >> 8]
    fake_transport = FakeTransport(
        initial_registers=canonical_ready_registers(),
        fail_labels={tuple(payload): 3},
    )
    backend = Smbus2Pca9685ServoBackend(
        [ServoBackendConfig().calibrations()[0]],
        transport_factory=lambda _bus: fake_transport,
        write_retries=3,
        retry_delay_s=0,
    )
    backend.prepare_for_output()

    with pytest.raises(ServoWriteError):
        backend.write_angles([0.0])

    assert fake_transport.writes == [(0x40, off_channel_payload(0))]


def test_write_angles_batch_failure_cleans_up_all_configured_channels():
    ch0_motion = tuple(motion_payload(0, 1500))
    ch1_motion = tuple(motion_payload(1, 1500))
    fake_transport = FakeTransport(
        initial_registers=canonical_ready_registers(),
        fail_labels={ch1_motion: 3},
    )
    backend = build_hardware_backend(fake_transport, channels=(0, 1))
    backend.prepare_for_output()

    with pytest.raises(ServoWriteError, match="channel 1 pulse"):
        backend.write_angles([0.0, 0.0])

    assert backend.is_prepared is False
    assert is_channel_full_off(fake_transport.registers, 0)
    assert is_channel_full_off(fake_transport.registers, 1)
    assert fake_transport.writes == [
        (0x40, list(ch0_motion)),
        (0x40, off_channel_payload(0)),
        (0x40, off_channel_payload(1)),
    ]


def test_write_angles_batch_failure_preserves_original_error_when_cleanup_also_fails():
    ch1_motion = tuple(motion_payload(1, 1500))
    ch1_off = tuple(off_channel_payload(1))
    fake_transport = FakeTransport(
        initial_registers=canonical_ready_registers(),
        fail_labels={
            ch1_motion: 3,
            ch1_off: 3,
        },
    )
    backend = build_hardware_backend(fake_transport, channels=(0, 1))
    backend.prepare_for_output()

    with pytest.raises(ServoWriteError, match="channel 1 pulse") as exc_info:
        backend.write_angles([0.0, 0.0])

    assert backend.is_prepared is False
    assert is_channel_full_off(fake_transport.registers, 0)
    assert not is_channel_full_off(fake_transport.registers, 1)
    assert "channel 1 off" not in str(exc_info.value)
    assert fake_transport.writes == [
        (0x40, motion_payload(0, 1500)),
        (0x40, off_channel_payload(0)),
    ]
    assert fake_transport.failures_before_success[ch1_off] == 0


def test_rejects_mismatched_calibration_lengths():
    config = ServoBackendConfig(channels=(0, 1), neutral_pulse_us=(1500,))

    with pytest.raises(ServoConfigurationError):
        build_servo_backend(config)


def test_rejects_out_of_range_angle_before_pwm_write():
    fake_transport = FakeTransport(initial_registers=canonical_ready_registers())
    backend = build_hardware_backend(fake_transport)
    backend.prepare_for_output()

    with pytest.raises(ServoConfigurationError):
        backend.write_angles([1.0, 0.0, 0.0, 0.0])

    motion_payloads = [write for write in fake_transport.writes if len(write[1]) == 5]
    assert motion_payloads == []


def test_read_channel_registers_and_full_off_verification():
    fake_transport = FakeTransport(initial_registers=canonical_ready_registers())
    backend = build_hardware_backend(fake_transport)
    backend.prepare_for_output()
    backend.write_pulse_us(0, 1500)
    backend.off_channel(0)

    assert backend.read_channel_registers(0) == (0, 0, 0, 0x10)
    assert backend.is_channel_full_off(0) is True

    fake_transport.registers[channel_register_base(0)] = 0x01
    assert backend.is_channel_full_off(0) is False


def test_legacy_duty_cycle_conversion_remains_available():
    assert pulse_us_to_duty_cycle(1500, 50) == 4915
