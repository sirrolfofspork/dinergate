# Servo HAT-only overlay cleanup and 50 Hz restore

**Test ID:** `20260823T173338Z`
**Parent baseline:** `../..` (`20260823T172645Z`)
**Kernel:** `7.0.0-1017-raspi`
**Result:** Ghost Sense overlay removed; Servo HAT-only PCA9685 remained clean; 50 Hz restored with zero channel writes

## Scope and physical state

- Sense HAT remained physically absent.
- Servos and external Servo HAT `V+` remained disconnected under the existing controlled-test state.
- Both cold boots used full Pi input-power removal for at least ten seconds.
- No servo motion was attempted.
- No PCA9685 channel or ALL_LED data writes were issued.

## Stale overlay removal

A non-overwriting backup was created:

```text
/boot/firmware/config.txt.pre-remove-sense-overlay-20260823T173338Z
```

Its SHA-256 matched the preserved pre-change configuration. The exact boot-config delta removed only the stale manual Sense HAT overlay and its two explanatory comments, replacing them with a removal note:

```diff
-# Sense HAT PCB marking reported by SKK: "Sense Hat version 2".
-# i2c_arm is already explicitly enabled in the base-interface block above.
-dtoverlay=rpi-sense-v2
+# Sense HAT physically removed; stale manual overlay removed — 20260823T173338Z UTC.
```

The broader EEPROM-isolation controls remained unchanged:

```ini
dtparam=i2c_arm=on
force_eeprom_read=0
dtoverlay=
```

## Post-cleanup cold boot

After the cold boot and NTP synchronization:

- runtime bus 1 remained at `100000` Hz;
- bus scan showed only PCA9685 `0x40` and its current ALLCALL response at `0x70`;
- ghost Sense addresses and the software-instantiated `0x46` MFD disappeared;
- no Sense sensor devices existed in I2C sysfs;
- kernel logs contained no Sense probe failures, `lost arbitration`, or `SDA stuck at low`.

The pre-write PCA9685 map remained clean:

```text
67 successful final reads
0 failed final reads
0 error attempts
MODE1=0x11
MODE2=0x04
PRE_SCALE=0x1e
16/16 channels FULL_OFF
```

The diagnostic returned `2` only because the safe `FULL_OFF` channel state differed from power-on-reset expectations.

## No-motion 50 Hz restore

The restore used `Smbus2Pca9685Transport` from the repository's `servo_backend.py`. The retained script [`pca9685_50hz_restore.py`](pca9685_50hz_restore.py) required an explicit `--execute` gate and refused execution without it.

### Preconditions enforced before writing

- Exact control state: `MODE1=0x11`, `MODE2=0x04`, `PRE_SCALE=0x1e`.
- All 64 channel bytes readable.
- Every channel exactly `FULL_OFF`: ON bytes and `OFF_L` zero, `OFF_H=0x10`.

### Authorized writes

Exactly four two-byte writes were sent, limited to control registers:

```text
MODE1_SLEEP_FOR_PRESCALE       [0x00, 0x10]
PRESCALE_50HZ                  [0xfe, 0x79]
MODE2_TOTEM_POLE               [0x01, 0x04]
MODE1_WAKE_AUTO_INCREMENT      [0x00, 0x20]
```

No channel or ALL_LED register was written.

### Verification

The restore report confirmed:

```text
status=success
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
estimated_frequency_hz=50.028816598360656
channel_writes=0
channels_unchanged=true
```

An independent full read-only map afterward confirmed:

```text
67 successful final reads
0 failed final reads
0 error attempts
MODE1=0x20
MODE2=0x04
PRE_SCALE=0x79
16/16 channels FULL_OFF
all other channel bytes zero
```

The post-map return code was again `2` solely because the diagnostic compares against power-on-reset state; transport and safety-state verification both passed.

## Conclusion

The Servo HAT-only software and hardware baseline is now clean:

- stale Sense overlay removed;
- no ghost Sense devices or probe errors;
- PCA9685 transport clean;
- servo-safe nominal 50 Hz restored;
- every channel remains explicitly FULL_OFF;
- no actuator or channel writes issued.

This completes the non-actuating preparation. Physical motion remains blocked until SKK explicitly establishes the next hardware state and supervises it. Reintroduction should remain one variable at a time:

1. servos connected to intended channels while external servo rail remains off;
2. repeat read-only map;
3. external servo rail powered while channels remain FULL_OFF;
4. repeat read-only map;
5. only then authorize one bounded, unloaded, single-channel motion with cutoff access.
