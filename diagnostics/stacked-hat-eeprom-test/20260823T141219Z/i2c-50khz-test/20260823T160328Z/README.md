# Runtime I2C 50 kHz cold-boot test

**Test ID:** `20260823T160328Z`
**Parent investigation:** `20260823T141219Z`
**Kernel:** `7.0.0-1017-raspi`
**Result:** No improvement; Case D reproduced exactly

## Purpose

Test whether reducing runtime bus 1 from its default 100 kHz configuration to 50 kHz changes the stacked Sense HAT v2 and PCA9685 failure while keeping the actuator subsystem disconnected.

## Safety and physical state

- Both HATs remained physically stacked.
- All servos remained unplugged.
- Servo HAT external `V+` remained disconnected.
- No servo, PWM-channel, MODE1, MODE2, PRE_SCALE, or ALL_LED data writes were issued.
- The PCA9685 diagnostic used only combined register-pointer-write plus one-byte-read Linux `I2C_RDWR` transactions.

## Configuration and rollback

The target's installed overlay documentation identifies `i2c_arm_baudrate` as the supported ARM-I2C baud parameter with default `100000`.

A non-overwriting backup was created:

```text
/boot/firmware/config.txt.pre-i2c-50khz-test-20260823T160328Z
```

Its SHA-256 matched the preserved pre-change configuration. The sole boot-config delta was:

```diff
-dtparam=i2c_arm=on
+dtparam=i2c_arm=on,i2c_arm_baudrate=50000
```

EEPROM suppression and the explicit Sense HAT v2 overlay remained unchanged:

```ini
force_eeprom_read=0
dtoverlay=
dtoverlay=rpi-sense-v2
```

SKK removed Pi input power for at least ten seconds and restored it. The live runtime device-tree node then confirmed:

```text
of_node=/sys/firmware/devicetree/base/axi/pcie@1000120000/rp1/i2c@74000
clock_frequency_hz=50000
clock_frequency_hex=0000c350
status=okay
compatible=snps,designware-i2c
```

The unrelated `brcmstb-i2c ... @97500hz` kernel messages belong to other adapters and were not used as evidence for runtime bus 1.

The Pi initially booted with a stale RTC date, then reported `NTPSynchronized=yes` and the correct UTC time before the evidence capture. Both the initial boot timestamp and synchronized capture state were preserved.

## PCA9685 comparison

| Metric | Default-rate actuator-disconnected run | Verified 50 kHz run |
|---|---:|---:|
| Registers covered | 67 | 67 |
| Successful final reads | 42 | 42 |
| Registers exhausting retries | 25 | 25 |
| Reset mismatches among successful reads | 9 | 9 |
| Failed attempts | 75 | 75 |
| Control values | `0x11`, `0x04`, `0x1e` | `0x11`, `0x04`, `0x1e` |

The exact same 25 registers exhausted retries in both runs. There were no failures unique to either rate.

Raw evidence:

- [`pca9685-attempts.jsonl`](pca9685-attempts.jsonl)
- [`pca9685-summary.json`](pca9685-summary.json)
- [`device-tree-bus1-frequency.txt`](device-tree-bus1-frequency.txt)

## Sense HAT result

Boot behavior was unchanged:

```text
lost arbitration
SDA stuck at low
magnetometer Who-Am-I failed with -121
pressure Who-Am-I failed with -121
```

Only the Sense HAT MFD at `0x46` bound. The sensor nodes at `0x1c`, `0x5c`, and `0x6a` remained unbound, with no IIO devices exposed.

Five userspace samples returned:

- accelerometer, gyro, magnetometer, and orientation: all zero;
- acceleration vector norm: `0.0 g` every time;
- humidity and humidity-derived temperature: `Humidity Init Failed` every time;
- pressure and pressure-derived temperature: zero every time.

The Sense HAT therefore remained physically invalid and did not improve at 50 kHz.

## Conclusion

Reducing the verified runtime bus frequency to 50 kHz produced **no measurable improvement**. The deterministic byte-position failure map was exactly unchanged, which makes a marginal rise-time problem that would be corrected merely by halving clock rate unlikely.

Case D remains confirmed. Leading causes remain physical board interaction, intermittent device-held-low behavior, or stack/header/contact topology—not HAT EEPROM probing, connected actuators, static pull-up resistance, or nominal 100 kHz timing alone.

The 50 kHz configuration was rolled back because it provided no benefit. The restored configuration matched the timestamped pre-test backup byte-for-byte. After a second operator-performed ten-second cold power cycle, live runtime bus 1 reported `clock-frequency=100000`, and the active configuration again contained only `dtparam=i2c_arm=on` with no baud override. See [`rollback.json`](rollback.json), [`config-restored.txt`](config-restored.txt), and [`rollback-live-verification.txt`](rollback-live-verification.txt).

Servo output remains blocked. The next useful isolation is a GPIO interposer/extender, alternate I2C bus, or physically separating one subsystem while preserving a read-only comparison.
