# Servo HAT-only read-only baseline

**Capture ID:** `20260823T172645Z`
**Parent investigation:** `20260823T141219Z`
**Kernel:** `7.0.0-1017-raspi`
**Result:** PCA9685 transport became completely clean and stable after physical Sense HAT removal

## Controlled change

SKK physically removed the Sense HAT and left the Servo HAT installed. The Pi had a fresh boot starting at `2026-08-23 17:20:50 UTC`.

The software configuration was intentionally left unchanged for this first comparison:

```ini
dtparam=i2c_arm=on
force_eeprom_read=0
dtoverlay=
dtoverlay=rpi-sense-v2
```

Live runtime bus 1 reported `clock-frequency=100000`. Retaining the manual Sense HAT overlay means the physical removal was the only controlled variable, although the overlay continued to create ghost Sense HAT device-tree nodes.

No PCA9685 mode, frequency, PWM-channel, ALL_LED, or servo data writes were issued. All PCA9685 operations were combined register-pointer-write plus one-byte-read Linux `I2C_RDWR` transactions. `pemmican-cli` remained silent and exited `0`.

## Bus and kernel evidence

The bus scan contained:

```text
0x40  PCA9685
0x46  UU, ghost Sense HAT MFD instantiated by the retained overlay
0x70  PCA9685 ALLCALL response while MODE1.ALLCALL remains set
```

The former physical Sense HAT sensor responses at `0x1c`, `0x5c`, `0x5f`, and `0x6a` were absent from the scan.

Because `rpi-sense-v2` remained active, the kernel attempted to probe absent Sense devices and logged expected `-121` Who-Am-I failures for the ghost `0x1c` and `0x5c` nodes. Crucially, unlike every physically stacked run, the kernel did **not** log:

```text
lost arbitration
SDA stuck at low
```

The simple MFD node at `0x46` can bind without establishing that physical Sense HAT sensors are present; it must not be mistaken for physical detection.

## PCA9685 result

### First complete map

| Metric | Stacked Sense + Servo HAT | Servo HAT only |
|---|---:|---:|
| Registers covered | 67 | 67 |
| Successful final reads | 42 | 67 |
| Registers exhausting retries | 25 | 0 |
| Error attempts | 75 | 0 |
| Control values | `0x11`, `0x04`, `0x1e` | `0x11`, `0x04`, `0x1e` |

All 25 register positions that deterministically failed while the Sense HAT was stacked became readable immediately after physical removal. No new failures appeared.

### Ten-map stability check

Ten additional complete read-only maps produced:

```text
10 runs
670 successful final register reads
0 failed final reads
0 error attempts
all snapshots byte-for-byte identical
```

This excludes a lucky single pass. The Servo HAT-only PCA9685 transport is clean and repeatable.

### Channel state

Every channel's `LEDn_OFF_H` register read `0x10`, meaning the PCA9685 `FULL_OFF` bit was set on all sixteen channels. This is a safe output-disabled state. It differs from the diagnostic's power-on-reset expectation and therefore causes exit code `2`, but it is **not** an I2C transport failure.

The origin of that pre-existing channel state was not determined by this test. The diagnostic issued no data writes and did not alter it. Control registers remained at:

```text
MODE1=0x11
MODE2=0x04
PRE_SCALE=0x1e
```

`PRE_SCALE=0x1e` is not a servo-safe 50 Hz configuration; no motion or frequency restoration should occur merely because reads are now clean.

## Conclusion

**Yes: physically removing the Sense HAT fixes the PCA9685 communication failure.**

The evidence now isolates the fault to the Sense HAT's physical presence in the shared stack/runtime-I2C topology:

- the exact deterministic 25-register failure pattern disappears;
- repeated PCA9685 maps are completely stable;
- boot-time `lost arbitration` and `SDA stuck at low` disappear;
- EEPROM suppression, actuator disconnection, and verified 50 kHz timing had previously failed to change the stacked fault.

This does not identify whether the root mechanism is the Sense HAT board itself, stacking/contact geometry, or the electrical interaction between the two boards. It does establish that the Servo HAT and PCA9685 operate cleanly when the Sense HAT is physically absent.

## Follow-up completed

The stale manual Sense overlay was removed under a timestamped rollback backup, followed by a cold boot. Ghost Sense devices and probe errors disappeared while the PCA9685 map remained 67/67 clean.

The previously proven no-motion control sequence then restored `MODE1=0x20`, `MODE2=0x04`, and `PRE_SCALE=0x79` (approximately 50.03 Hz) using only four MODE1/MODE2/PRESCALE writes. All sixteen channels remained `FULL_OFF`, all 64 channel bytes were unchanged, and an independent post-restore map remained 67/67 clean with zero errors. Full evidence: [`post-overlay-cleanup/20260823T173338Z/`](post-overlay-cleanup/20260823T173338Z/).

Physical motion remains blocked. Reintroduce one variable at a time: servos connected with rail off and a clean map, then rail on with channels FULL_OFF and another clean map, then one explicitly approved supervised unloaded channel test.
