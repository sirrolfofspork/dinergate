# Repeat with servos and Servo HAT V+ disconnected

**Capture ID:** `20260823T144430Z`
**Parent test:** `20260823T141219Z`
**Kernel:** `7.0.0-1017-raspi`
**Result:** Case D reproduced with the actuator subsystem physically removed

## Corrected physical state

SKK clarified that servos and external Servo HAT power had still been connected during the original EEPROM-suppression cold-boot test. That meant the original software-only result did not eliminate actuator wiring or Servo HAT V+ as possible electrical contributors.

For this repeat, SKK reported:

- Pi powered off before disconnection;
- Servo HAT external power unplugged;
- all servos unplugged;
- both HATs left physically stacked;
- Pi powered back on.

The retained boot configuration was verified after startup:

```ini
dtparam=i2c_arm=on
force_eeprom_read=0
dtoverlay=
dtoverlay=rpi-sense-v2
```

The fresh boot started at `2026-08-23 14:43:36 UTC`. `pemmican-cli` remained silent and exited `0`.

No servo, PWM-channel, MODE1, MODE2, PRE_SCALE, or ALL_LED data writes were issued. The PCA9685 diagnostic used only combined register-pointer-write plus one-byte-read `I2C_RDWR` transactions.

## Runtime I2C evidence

Bus 1 again exposed:

```text
0x1c, 0x40, 0x46 (UU), 0x5c, 0x5f, 0x6a, 0x70
```

At boot, the kernel again logged:

```text
lost arbitration
SDA stuck at low
st-magn-i2c Who-Am-I read failed with -121
st-press-i2c Who-Am-I read failed with -121
```

Only the Sense HAT MFD at `0x46` bound. The `0x1c`, `0x5c`, and `0x6a` devices remained unbound, and no IIO sensor devices were exposed.

## PCA9685 comparison

| Metric | Original run, actuators connected | Repeat, actuators disconnected |
|---|---:|---:|
| Registers covered | 67 | 67 |
| Successful final reads | 42 | 42 |
| Registers exhausting retries | 25 | 25 |
| Reset mismatches among successful reads | 9 | 9 |
| Failed attempts | 76 | 75 |
| Control values | `0x11`, `0x04`, `0x1e` | `0x11`, `0x04`, `0x1e` |

The exact same 25 registers exhausted retries in both runs. There were no registers unique to either final failure set. The one-attempt difference reflects retry history, not a change in which registers ultimately failed.

This repeat eliminates connected servos, servo wiring, servo load, and the externally powered Servo HAT V+ rail as sufficient explanations for the deterministic PCA9685 register corruption.

Raw evidence:

- [`pca9685-attempts.jsonl`](pca9685-attempts.jsonl)
- [`pca9685-summary.json`](pca9685-summary.json)
- [`kernel-sense-i2c-log.txt`](kernel-sense-i2c-log.txt)
- [`i2cdetect-bus1.txt`](i2cdetect-bus1.txt)

## Sense HAT result

Five userspace samples produced:

- accelerometer: all axes zero; norm `0.0 g` in every sample;
- gyroscope: all axes zero;
- magnetometer: all axes zero;
- orientation: all axes zero;
- humidity and humidity-derived temperature: `Humidity Init Failed` every time;
- pressure: `0`, `0`, approximately `995.60`, `0`, approximately `995.61 mbar`;
- pressure-derived temperature: approximately `75.82 C` for three reads, then `0`, `0`.

The occasional plausible pressure value does not establish a healthy subsystem because kernel driver probing failed, pressure reads were intermittent zeros, the derived temperature was implausibly high, and the IMU remained physically invalid at `0.0 g`.

Full userspace output: [`sense-hat-high-level.json`](sense-hat-high-level.json).

## Classification

**Case D remains confirmed.**

EEPROM suppression and explicit `rpi-sense-v2` loading did not solve the stack with or without the actuator subsystem connected. The identical PCA9685 failure set and repeated boot-time `SDA stuck at low` evidence move the leading diagnosis to the physically stacked runtime-I2C domain:

- pull-up network/effective resistance;
- bus capacitance or signal integrity;
- stack/header contact geometry;
- Sense HAT/PCA9685 board interaction;
- one device intermittently holding SDA low.

Keep servo output blocked. The next useful experiment is electrical characterization or a separately documented reduced-I2C-baud cold boot, not servo motion.
