# Servo hardware staged reintroduction

**Test ID:** `20260823T174603Z`
**Kernel:** `7.0.0-1017-raspi`
**Result:** Clean with servos connected on channels 0–3, both external rail off and external rail on

## Starting baseline

The Sense HAT remained absent. The stale Sense overlay had been removed. The prior Servo HAT-only baseline had verified clean PCA9685 transport, nominal 50 Hz, and all sixteen channels FULL_OFF.

SKK connected four servos to PCA9685 channels `0–3` while the Pi was off and external Servo HAT `V+` remained disconnected, then restored Pi power.

No motion commands or PCA channel writes were issued during this investigation.

## Stage 1 — servos connected, external rail off

After the cold boot:

```text
67 successful PCA9685 reads
0 failed reads
0 error attempts
MODE1=0x11
MODE2=0x04
PRE_SCALE=0x1e
16/16 channels FULL_OFF
all other channel bytes zero
```

The cold boot reset PCA control state, so the established no-motion restore sequence was repeated under rail-off conditions. It issued only four control-register writes:

```text
MODE1 [0x00, 0x10]
PRE_SCALE [0xfe, 0x79]
MODE2 [0x01, 0x04]
MODE1 [0x00, 0x20]
```

Verification after restore:

```text
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
frequency=50.028816598360656 Hz
channel_writes=0
all channel bytes unchanged
post-map: 67/67 reads, zero errors
```

## Stage 2 — external Servo HAT rail on

With the Pi still running and every channel verified FULL_OFF, SKK de-energized the external supply, connected it to the Servo HAT, then energized it with immediate cutoff access.

SKK reported **no unexpected movement**.

The rail-on read-only map produced:

```text
67 successful PCA9685 reads
0 failed reads
0 error attempts
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
all other channel bytes zero
```

The complete 67-register rail-on snapshot was byte-for-byte identical to the rail-off post-50-Hz snapshot. No control or channel state changed when external servo power was introduced.

Kernel logs remained free of `lost arbitration`, `SDA stuck at low`, and PCA9685 I2C failures.

## Conclusion

The Servo HAT-only system passed both non-motion hardware reintroduction gates:

1. servos connected on channels 0–3 with external rail off;
2. external rail powered with channels FULL_OFF.

Communication remains clean and the PCA9685 remains at verified nominal 50 Hz. The system is now eligible for—but has **not yet performed**—one explicitly approved, supervised, unloaded, single-channel motion test.

## Motion gate

Before any pulse is sent, SKK must explicitly confirm:

- the mechanism is unloaded or safely restrained;
- he is watching the selected servo;
- immediate external-power cutoff is available;
- the selected channel is confirmed;
- the allowed pulse and duration are confirmed.

Recommended first motion scope:

```text
channel 0 only
1500 µs neutral pulse
0.5 seconds maximum
immediate FULL_OFF cleanup
post-motion read-only verification
```

No sweep, gait, multi-channel command, or repeated movement is authorized by this report.
