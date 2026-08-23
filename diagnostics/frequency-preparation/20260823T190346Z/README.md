# DG-019 — Fail-closed PCA9685 frequency preparation

**Validation ID:** `20260823T190346Z`
**Target:** `leva@dinergate.local`
**Kernel:** `7.0.0-1017-raspi`
**Physical topology:** Sense HAT absent; Servo HAT installed; servos connected to channels 0–3

## Problem

The hardware backend accepted `frequency_hz=50` for pulse-to-tick calculations but did not program or verify PCA9685 MODE1/MODE2/PRE_SCALE. A full power cycle reset the controller to `PRE_SCALE=0x1e` (about 197 Hz), allowing software to calculate nominal 50 Hz pulses against the wrong hardware period.

## Implemented behavior

`Smbus2Pca9685ServoBackend` now has an explicit fail-closed lifecycle:

```text
construct (zero register I/O)
  -> prepare_for_output()
  -> verified control state and effective frequency
  -> motion writes permitted
```

Preparation:

- reads MODE1, MODE2, PRE_SCALE, and all 64 channel bytes;
- refuses any channel state other than all-zero or exact FULL_OFF;
- computes target prescale from the nominal 25 MHz PCA9685 oscillator;
- if needed, uses only the proven MODE1/PRE_SCALE/MODE2/MODE1 sequence;
- reads controls and channels back;
- requires exact controls and byte-identical channel state;
- derives effective frequency from the verified prescale;
- remains unprepared on any failure.

Motion calls before preparation raise `ServoSafetyError`. Output-write exhaustion invalidates preparation. A partial `write_angles` batch failure now attempts FULL_OFF on every configured channel while preserving the original error. Cleanup remains callable while unprepared.

The constructor remains register-I/O silent. The mock backend remains inert. Both `servo_controller.py` and `servo_bench_test.py` now prepare explicitly before hardware output.

## Local verification

Independent coordinator verification:

```text
robot package: 63 passed
simulation: 3 passed
compileall: passed
git diff --check: passed
```

An independent read-only Cursor review found no blocker for rail-off frequency preparation. Its partial multi-channel write concern was subsequently fixed and covered by deterministic fake-transport tests.

A separate pre-existing concern remains outside DG-019: the ROS controller watchdog currently publishes timeout state but does not itself call `all_off()`. Normal ROS hardware tracking must remain blocked until that runtime-disarm path is handled and tested. The supervised bounded utilities are not affected by that watchdog path.

## Rail-off cold-reset validation

SKK confirmed:

- Pi input power removed for at least 10 seconds and restored;
- external Servo HAT `V+` remained off;
- servos remained connected on channels 0–3;
- Sense HAT remained absent.

Before preparation:

```text
67/67 successful reads
0 read failures
0 error attempts
MODE1=0x11
MODE2=0x04
PRE_SCALE=0x1e
all 16 channels safely disabled
```

The retained [`run_prepare_only.py`](run_prepare_only.py) refused operation without `--execute`, then called the new backend preparation method twice.

First call:

```text
controls_written=True
already_ready=False
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
effective_frequency_hz=50.028816598360656
channel_writes=0
```

Exact control write log:

```text
[0x00, 0x10]  MODE1 sleep
[0xfe, 0x79]  PRE_SCALE
[0x01, 0x04]  MODE2
[0x00, 0x20]  MODE1 wake + auto-increment
```

All four writes succeeded on attempt 1.

Second call:

```text
controls_written=False
already_ready=True
no additional writes
```

The independent post-preparation map was `67/67` clean. The only changed register bytes were:

```text
MODE1:     0x11 -> 0x20
PRE_SCALE: 0x1e -> 0x79
```

MODE2 remained `0x04`. All 64 channel bytes were byte-for-byte identical before and after preparation.

## Explicitly approved channel-0 canaries

After rail-off validation, SKK energized external Servo HAT power with cutoff access and reported no unexpected movement. SKK then explicitly approved one bounded canary:

```text
new backend prepare_for_output()
channel 0 only
1500 us
0.5 seconds maximum
FULL_OFF in finally
post-canary read-only map
```

First canary software result:

```text
prepare: already_ready=True, controls_written=False
pulse: [0x06, 0x00, 0x00, 0x33, 0x01], attempt 1
duration: 0.500763058000075 s
cleanup: [0x06, 0x00, 0x00, 0x00, 0x10], attempt 1
cleanup readback: verified
control readback: verified
post-map: 67/67 clean
```

SKK requested one exact repeat without escalation.

Repeat software result:

```text
prepare: already_ready=True, controls_written=False
pulse: [0x06, 0x00, 0x00, 0x33, 0x01], attempt 1
duration: 0.5007452149999381 s
cleanup: [0x06, 0x00, 0x00, 0x00, 0x10], attempt 1
cleanup readback: verified
control readback: verified
final map: 67/67 clean
```

SKK observed **no visible movement** during the repeat. This is consistent with channel 0 already sitting at the same 1500 us neutral position, but it is not proof of physical actuation. No offset, sweep, multi-channel command, or amplitude escalation was attempted.

After the final map, SKK de-energized external Servo HAT power.

## Final state

```text
Pi running
Sense HAT absent
servos connected on channels 0–3
external Servo HAT V+ off
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
channel 0 FULL_OFF
67/67 final reads clean
```

The frequency mismatch is fixed and verified. Supervised single-channel utilities can now rely on explicit preparation. General ROS hardware tracking remains blocked on a separate runtime watchdog/disarm card.
