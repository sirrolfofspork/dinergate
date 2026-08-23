# DG-021 — Supervised per-channel servo calibration

**Evidence root:** `20260823T194457Z`
**Target:** `leva@dinergate.local`
**Kernel:** `7.0.0-1017-raspi`

## Purpose

Establish PCA9685 channel mapping, neutral response, and observed servo direction one bounded sample at a time before any coordinated stance or gait work.

Production calibration in `robot.yaml` remains unchanged until physical observations support specific channel, direction, and neutral values.

## Safety scope

The DG-021 single-sample mode permits only:

- exactly one channel;
- one pulse between 1400 and 1600 µs;
- one hold no longer than 0.5 seconds;
- explicit `--enable-motion` authorization;
- DG-019 `prepare_for_output()` before output;
- selected-channel FULL_OFF cleanup in `finally`;
- selected-channel register readback after cleanup;
- one machine-parseable JSON report that explicitly does not claim physical movement.

No sweep, simultaneous channels, endpoint discovery, loaded stance, gait, or walking is authorized.

## Software verification

Independent local verification before target use:

```text
robot package: 87 passed
simulation: 3 passed
compileall: passed
git diff --check: passed
```

Tests prove:

- a closed motion gate constructs no backend;
- invalid channel count, pulse, or duration constructs no backend;
- single-sample mode writes exactly one selected-channel pulse;
- requested sleep is bounded to at most 0.5 seconds;
- cleanup is attempted after successful output, write failure, and sleep failure;
- cleanup FULL_OFF is verified by register readback;
- deinitialization failure is included in the same single JSON object;
- software output is not represented as observed physical movement.

## Target closed-gate smoke

Command scope:

```text
channel=0
pulse_us=1500
duration_s=0.5
enable_motion=false
```

Result:

```text
return_code=2
outcome=refused
command.attempted=false
cleanup.attempted=false
```

The refusal occurred before backend construction or transport access.

## Rail-off preflight

External Servo HAT `V+` remained off.

```text
67/67 successful reads
0 failed reads
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
```

## Channel 0 neutral sample

SKK separately confirmed before execution:

- mechanism unloaded or safely restrained;
- watching the servo connected to channel 0;
- immediate external-power cutoff available;
- external Servo HAT `V+` energized for this sample only;
- exact authorization: channel 0, 1500 µs, 0.5 seconds.

Software report:

```text
outcome=completed
preparation.already_ready=true
preparation.controls_written=false
effective_frequency_hz=50.028816598360656
effective_tick_count=307
command.attempted=true
command.succeeded=true
elapsed_duration_s=0.5007165910001277
cleanup.off_channel_succeeded=true
cleanup.readback_registers=[0x00,0x00,0x00,0x10]
cleanup.readback_full_off=true
```

Independent post-sample map:

```text
67/67 successful reads
0 failed reads
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
```

Operator observation:

```text
No visible movement.
```

Classification:

- software command delivery and cleanup succeeded;
- physical displacement was not observed;
- no direction information was established;
- this is compatible with channel 0 already resting near 1500 µs neutral;
- it does not prove that the attached servo moved;
- no offset escalation was attempted under this authorization.

SKK turned external Servo HAT `V+` off after the sample.

## Channel 0 positive-offset sample

SKK separately reconfirmed restraint, observation of the channel-0 servo, immediate cutoff access, and external `V+` energized for exactly one channel-0 sample at 1600 µs for 0.5 seconds.

Software report:

```text
outcome=completed
preparation.already_ready=true
preparation.controls_written=false
effective_frequency_hz=50.028816598360656
effective_tick_count=328
command.attempted=true
command.succeeded=true
elapsed_duration_s=0.5007303540000976
cleanup.off_channel_succeeded=true
cleanup.readback_registers=[0x00,0x00,0x00,0x10]
cleanup.readback_full_off=true
```

Independent post-sample map:

```text
67/67 successful reads
0 failed reads
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
```

Operator observation:

```text
Visible counterclockwise twitch from SKK's viewing position.
```

Classification:

- channel 0 is electrically and mechanically responsive to a +100 µs offset from neutral;
- observed direction at 1600 µs was counterclockwise from the operator's viewing position;
- the viewing position is not yet defined relative to a ROS joint axis, so this does not justify a production `direction` value;
- external `V+` was switched off after the sample;
- no opposite-offset sample was included in this authorization.

## Channel 0 negative-offset sample

SKK separately reconfirmed restraint, observation of the channel-0 servo, immediate cutoff access, and external `V+` energized for exactly one channel-0 sample at 1400 µs for 0.5 seconds.

Software report:

```text
outcome=completed
preparation.already_ready=true
preparation.controls_written=false
effective_frequency_hz=50.028816598360656
effective_tick_count=287
command.attempted=true
command.succeeded=true
elapsed_duration_s=0.5007308899998861
cleanup.off_channel_succeeded=true
cleanup.readback_registers=[0x00,0x00,0x00,0x10]
cleanup.readback_full_off=true
```

Independent post-sample map:

```text
67/67 successful reads
0 failed reads
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
```

Operator observation:

```text
Visible clockwise twitch from SKK's viewing position.
```

## Channel 0 classification

```text
1400 µs -> clockwise twitch
1500 µs -> no visible displacement
1600 µs -> counterclockwise twitch
```

This establishes a coherent bounded response around neutral for the standalone servo connected to channel 0. The robot body is not yet printed, so no leg/joint identity or ROS-axis sign can be assigned. Production `robot.yaml` remains unchanged.

External `V+` was switched off after the sample.

## Channel 1 samples

Each channel-1 sample had separate SKK confirmation of restraint, observation, cutoff access, and external `V+` energized for that sample only. Every command used a 0.5-second bound and ended with selected-channel FULL_OFF verification plus an independent 67-register map.

| Pulse | Effective ticks | Actual duration | Operator observation | Cleanup/map |
|---:|---:|---:|---|---|
| 1400 µs | 287 | 0.5007196300002761 s | Clockwise twitch | FULL_OFF; 67/67 |
| 1500 µs | 307 | 0.5007262230001288 s | Counterclockwise twitch | FULL_OFF; 67/67 |
| 1600 µs | 328 | 0.5007151670001804 s | Twitch; direction hard to determine | FULL_OFF; 67/67 |

All three preparations were already-ready at `50.028816598360656 Hz` and required zero control writes. Each post-map retained `MODE1=0x20`, `MODE2=0x04`, `PRE_SCALE=0x79`, and 16/16 channels FULL_OFF.

Classification:

- the standalone servo on channel 1 responds throughout the conservative 1400–1600 µs range;
- 1400 µs produced a clearly clockwise response;
- the raw 1500/1600 observations are retained without inferring a precise direction curve because each sample began from the servo's prior unpowered mechanical position;
- no body/joint mapping or ROS-axis sign can be assigned;
- external `V+` was switched off after every sample.

## Channel 2 samples

Each channel-2 sample had separate SKK confirmation of restraint, observation, cutoff access, and external `V+` energized for that sample only. Every command used a 0.5-second bound and ended with FULL_OFF verification plus an independent 67-register map.

| Pulse | Effective ticks | Actual duration | Operator observation | Cleanup/map |
|---:|---:|---:|---|---|
| 1400 µs | 287 | 0.500716148999345 s | Clockwise twitch | FULL_OFF; 67/67 |
| 1500 µs | 307 | 0.5007227969999803 s | Counterclockwise twitch | FULL_OFF; 67/67 |
| 1600 µs | 328 | 0.5007311300000765 s | Probably counterclockwise | FULL_OFF; 67/67 |

All preparations were already-ready at `50.028816598360656 Hz` with zero control writes. Post-maps retained `0x20/0x04/0x79` and 16/16 channels FULL_OFF.

Classification:

- the standalone servo on channel 2 responds throughout 1400–1600 µs;
- 1400 µs produced a clearly clockwise response;
- 1500 µs produced counterclockwise movement;
- the 1600 µs direction remains explicitly uncertain but was probably counterclockwise;
- no body/joint mapping or ROS-axis sign can be assigned;
- external `V+` was switched off after every sample.

## Channel 3 samples

Each channel-3 sample had separate SKK confirmation of restraint, observation, cutoff access, and external `V+` energized for that sample only. Every command used a 0.5-second bound and ended with FULL_OFF verification plus an independent 67-register map.

| Pulse | Effective ticks | Actual duration | Operator observation | Cleanup/map |
|---:|---:|---:|---|---|
| 1400 µs | 287 | 0.5007227310006783 s | Clockwise twitch | FULL_OFF; 67/67 |
| 1500 µs | 307 | 0.5007146489997467 s | Counterclockwise twitch | FULL_OFF; 67/67 |
| 1600 µs | 328 | 0.500724471000467 s | Counterclockwise twitch | FULL_OFF; 67/67 |

All preparations were already-ready at `50.028816598360656 Hz` with zero control writes. Post-maps retained `0x20/0x04/0x79` and 16/16 channels FULL_OFF. External `V+` was switched off after every sample.

## Standalone characterization summary

| Channel | 1400 µs | 1500 µs | 1600 µs |
|---:|---|---|---|
| 0 | Clockwise twitch | No visible movement | Counterclockwise twitch |
| 1 | Clockwise twitch | Counterclockwise twitch | Twitch; direction indeterminate |
| 2 | Clockwise twitch | Counterclockwise twitch | Probably counterclockwise |
| 3 | Clockwise twitch | Counterclockwise twitch | Counterclockwise twitch |

Confirmed facts:

- every servo connected to channels 0–3 responded within the conservative 1400–1600 µs range;
- all 12 bounded commands completed electronically;
- every command was limited to one channel for 0.5 seconds;
- every command ended with selected-channel FULL_OFF verification;
- every independent post-command map was 67/67 clean with controls unchanged and 16/16 channels FULL_OFF;
- external `V+` is off after the final sample.

Deferred until a body exists:

- leg and joint assignment;
- horn installation at mechanical neutral;
- ROS-axis direction;
- non-binding mechanical pulse limits;
- light-load validation;
- production calibration updates.

`robot.yaml` remains unchanged. The current data characterizes standalone bench response only and must not be treated as assembled-robot calibration.

## Next gate

No further powered servo work is justified until the body is printed and the servos can be assigned to documented joints. After assembly, repeat calibration one joint at a time with linkages initially removed, establish horn neutral, then identify conservative mechanical limits without driving to stall.
