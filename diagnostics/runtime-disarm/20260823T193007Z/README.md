# DG-020 — ROS hardware timeout and runtime disarm

**Validation ID:** `20260823T193007Z`
**Target:** `leva@dinergate.local`
**Kernel:** `7.0.0-1017-raspi`
**Physical state:** Sense HAT absent; servos connected on channels 0–3; external Servo HAT `V+` off

## Problem

The ROS servo controller previously published `timeout_disarmed` after target updates expired but did not actually disable PCA9685 outputs. Callback-time servo write failures also propagated without a controller-level terminal fault latch or observable disarm policy.

## Implemented state machine

`ServoController` now maintains two explicit latches:

```text
_timeout_disarmed
_fault_disarmed
```

### Watchdog timeout

On the first timer tick after `update_timeout_s` expires:

1. latch timeout before touching hardware;
2. call `backend.all_off()` once;
3. publish `timeout_disarmed` once on success.

Further timer ticks perform no backend writes and do not republish the state.

If timeout cleanup fails, the controller:

- records the cleanup error;
- enters terminal fault-disarmed state;
- publishes `fault_disarmed` once;
- does not retry cleanup on every timer tick.

### Timeout re-arm

A valid target received after successful timeout disarm:

1. attempts `write_angles()` while the timeout latch remains set;
2. only on success clears the timeout latch;
3. updates `last_target`;
4. publishes the appropriate tracking state.

Invalid name/count, non-finite, and out-of-range targets never clear a latch.

### Runtime write fault

A callback-time `ServoSafetyError` or `ServoWriteError`:

- logs the initiating error;
- enters terminal fault-disarmed state;
- makes one controller-level best-effort `all_off()` pass;
- logs cleanup failure separately without masking the initiating error;
- publishes `fault_disarmed` once;
- rejects later targets and watchdog activity without touching hardware.

Fault recovery requires node restart. The callback never attempts implicit PCA re-preparation.

The DG-019 backend also performs its own bounded cleanup after a partial multi-channel batch failure. The controller cleanup is an intentional second, bounded safety pass rather than an unbounded timer loop.

## Local verification

Independent coordinator verification:

```text
robot package: 73 passed
simulation: 3 passed
compileall: passed
git diff --check: passed
```

Deterministic fake clock/backend tests cover:

- one-shot timeout FULL_OFF and state publication;
- repeated timer no-ops;
- successful timeout re-arm ordering;
- invalid target rejection while timed out;
- `ServoSafetyError` and `ServoWriteError` fault entry;
- cleanup failure preserving the initiating fault;
- zero hardware calls from valid or invalid messages after fault;
- watchdog cleanup failure entering fault exactly once;
- no premature cleanup before timeout.

## Target preflight

Before runtime-disarm validation:

```text
67/67 successful PCA9685 reads
0 failed reads
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
external Servo HAT V+ off
```

No target messages or pulse writes were authorized.

## Method-level real-hardware watchdog validation

The retained [`run_watchdog_validation.py`](run_watchdog_validation.py) refused execution without `--execute`. It loaded the actual DG-019 backend and DG-020 controller methods, used the real PCA9685 transport, and supplied only deterministic clock, parameter, logger, and publisher adapters.

Observed result:

```text
preparation_writes=[]
watchdog_calls=3
timeout_off_writes:
  [0x06, 0x00, 0x00, 0x00, 0x10]
  [0x0a, 0x00, 0x00, 0x00, 0x10]
  [0x0e, 0x00, 0x00, 0x00, 0x10]
  [0x12, 0x00, 0x00, 0x00, 0x10]
states=[timeout_disarmed]
timeout_disarmed=true
fault_disarmed=false
target_messages_sent=0
motion_writes=0
```

The first watchdog call issued exactly one FULL_OFF write to each configured channel. The next two watchdog calls issued no writes and no duplicate state publication. Controls remained `0x20/0x04/0x79`; all 16 channels read FULL_OFF.

The independent post-timeout map was `67/67` clean with zero failed reads.

## Real rclpy executor validation

The retained [`run_rclpy_watchdog_validation.py`](run_rclpy_watchdog_validation.py) also refused operation without `--execute`. It initialized real ROS 2 Lyrical `rclpy`, instantiated the actual `ServoController`, subscribed to `/dinergate/servo_state`, and ran a `SingleThreadedExecutor` for approximately 0.8 seconds without publishing any target.

The controller logged:

```text
PCA9685 prepared requested_frequency_hz=50 prescale=0x79
effective_frequency_hz=50.028817 controls_written=False already_ready=True
```

Observed executor result:

```text
states=[timeout_disarmed]
timeout_disarmed_count=1
write_log:
  [0x06, 0x00, 0x00, 0x00, 0x10]
  [0x0a, 0x00, 0x00, 0x00, 0x10]
  [0x0e, 0x00, 0x00, 0x00, 0x10]
  [0x12, 0x00, 0x00, 0x00, 0x10]
timeout_disarmed=true
fault_disarmed=false
target_messages_sent=0
motion_writes=0
```

No tracking state appeared because no target was sent. The timer continued well beyond the 0.25-second timeout without a second FULL_OFF pass.

## Final map and state

After the real rclpy test and normal backend deinitialization:

```text
67/67 successful final reads
0 failed reads
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
external Servo HAT V+ off
```

## Conclusion

DG-020 closes the timeout and callback-fault disarm gap. The timeout is now a real, latched hardware action rather than a status string, and controller faults become observable terminal disarm states without repeated timer writes.

This validation did not send a servo target or power the actuator rail. Powered ROS tracking, coordinated stance, gait, and autonomous movement remain separate future gates.
