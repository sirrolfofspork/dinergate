# Stacked HAT EEPROM-suppression cold-boot test

**Test ID:** `20260823T141219Z`
**Target:** `dinergate.local`
**Kernel:** `Linux 7.0.0-1017-raspi`
**Classification:** **Case D — PCA9685 corrupt, Sense HAT invalid**

## Objective

Test whether suppressing firmware HAT EEPROM probing and automatic HAT overlay application allows the physically stacked Sense HAT v2 and PCA9685 Servo HAT to coexist on runtime I2C bus 1.

This test separated two fault domains:

- HAT identification bus: `ID_SD` / `ID_SC`, where both legacy HAT EEPROMs are expected at `0x50`.
- Runtime I2C bus: GPIO2 / GPIO3, where the Sense HAT devices and PCA9685 `0x40` operate.

## Safety state and subsequent correction

Both HATs remained physically stacked and no servo, PWM-channel, MODE1, MODE2, PRE_SCALE, or ALL_LED data writes were issued. Camera behavior remained out of scope.

After the original run, SKK corrected the physical-state record: the servos and external Servo HAT power had actually remained connected during this first test. Therefore, the original run by itself could not eliminate actuator wiring, servo load, or the powered `V+` rail as electrical contributors.

SKK then powered down, disconnected Servo HAT external power, unplugged every servo, and booted again with both HATs still stacked. The complete repeat under the corrected physical state is preserved at [`repeat-no-actuators-20260823T144430Z/`](repeat-no-actuators-20260823T144430Z/). It reproduced the exact same final set of 25 failed PCA9685 registers, the same nine reset mismatches, boot-time `SDA stuck at low`, and invalid Sense HAT IMU data. The repeat therefore eliminates the connected actuator subsystem as a sufficient cause.

The PCA9685 diagnostic performs only combined Linux `I2C_RDWR` register-pointer-write plus one-byte-read transactions. It has no data-register write API and excludes `ALL_LED_*` readback from pass/fail criteria.

## Pre-change evidence

The complete pre-change capture is under [`pre/`](pre/), including:

- `uname -a`
- exact `/boot/firmware/config.txt`
- `i2cdetect -l`
- root `i2cdetect -y 1`
- active I2C device/driver ownership
- kernel Sense HAT/I2C messages
- IIO and hwmon inventories
- overlay help and HAT device-tree inspection
- raw PCA9685 per-attempt JSONL

Pre-change bus-1 addresses were:

```text
0x1c (UU), 0x40, 0x46 (UU), 0x5c (UU), 0x5f, 0x6a, 0x70
```

The pre-change combined-transaction PCA9685 diagnostic read 67 meaningful registers:

- 43 registers succeeded.
- 24 registers exhausted all three attempts.
- All 72 failed attempts reported `errno 121` / `Remote I/O error`.

The pre-change diagnostic was initially generated with MODE1 reset metadata `0x01`. The correct PCA9685 power-on MODE1 value is `0x11` (SLEEP + ALLCALL). Reset matching was not enabled for the pre-change run, so the incorrect metadata did not affect its pass/fail result. The implementation and tests were corrected before the canonical post-boot run.

## Sense HAT revision selection

Software evidence alone was insufficient to distinguish the installed overlay revision:

- competing EEPROMs produced no `/proc/device-tree/hat` identity;
- both installed `rpi-sense` DTBOs describe the same `0x1c`, `0x5c`, `0x5f`, and `0x6a` sensor addresses;
- their observed DTBO difference is the `0x6a` device-tree node name.

SKK inspected the physical PCB and reported the marking:

```text
Sense Hat version 2
```

The manually selected overlay was therefore `rpi-sense-v2`. No overlay revision was guessed.

## Boot configuration and rollback

Timestamped target backup:

```text
/boot/firmware/config.txt.pre-stacked-hat-eeprom-test-20260823T141219Z
```

Hashes:

```text
pre/backup SHA-256: a12426d2d8a5a26020ad44721ea9e8351f7011fdc9c7cb662e8c47dde426c006
config under test: 52f053fd8b20f038211a3495010c9d47f0eb73dd6fb680fa01e1189b9e003805
```

Only the previous Dinergate Sense HAT block was changed. The effective delta was:

```diff
-# Dinergate Sense HAT enablement — added 20260724T174133Z UTC
-dtoverlay=rpi-sense
+# Dinergate stacked-HAT EEPROM isolation test — 20260823T141219Z UTC
+# Suppress firmware HAT EEPROM probing/automatic HAT overlay application.
+force_eeprom_read=0
+dtoverlay=
+# Sense HAT PCB marking reported by SKK: "Sense Hat version 2".
+# i2c_arm is already explicitly enabled in the base-interface block above.
+dtoverlay=rpi-sense-v2
```

The unrelated boot configuration was preserved. `dtparam=i2c_arm=on` remained active in the base-interface block. See [`config-under-test.txt`](config-under-test.txt), [`config-backup-verification.txt`](config-backup-verification.txt), and [`config-test-metadata.json`](config-test-metadata.json).

## Cold boot

The Pi accepted `shutdown -h now` and was confirmed unreachable. SKK then reported power off/on after being instructed to leave power fully disconnected for at least ten seconds. The off interval was operator-executed and was not independently timed by software.

Post-boot evidence confirms a fresh boot:

- boot start: `2026-08-23 14:24:23 UTC`
- post-capture uptime: approximately 137 seconds
- kernel: `7.0.0-1017-raspi`

Firmware log evidence shows only the intended manual Sense HAT overlay:

```text
Loaded overlay 'bcm2712d0'
Loaded overlay 'imx708'
Loaded overlay 'vc4-kms-v3d-pi5'
Loaded overlay 'dwc2'
Loaded overlay 'rpi-sense-v2'
```

There was no `/proc/device-tree/hat` node. Root pinctrl inspection showed:

```text
GPIO0 / ID_SDA: none
GPIO1 / ID_SCL: none
GPIO2 / SDA1: active
GPIO3 / SCL1: active
```

This is consistent with HAT EEPROM probing/automatic overlay application being suppressed while runtime I2C remained enabled.

## Post-boot runtime bus

Detected bus-1 addresses:

```text
0x1c, 0x40, 0x46 (UU), 0x5c, 0x5f, 0x6a, 0x70
```

The presence of `0x40` was not treated as PCA9685 health evidence.

At boot, runtime I2C driver probing still logged electrical/bus failures:

```text
i2c_dw_handle_tx_abort: lost arbitration
i2c_dw_handle_tx_abort: SDA stuck at low
st-press-i2c 1-005c: failed to read Who-Am-I; probe failed -121
st-magn-i2c 1-001c: failed to read Who-Am-I; probe failed -121
```

Only the Sense HAT MFD at `1-0046` bound successfully. The `1-001c`, `1-005c`, and `1-006a` devices existed from the manual overlay but had no bound kernel driver. No IIO sensor devices were exposed.

## Corrected PCA9685 diagnostic result

Canonical post-boot register log:

- [`post/pca9685-attempts.jsonl`](post/pca9685-attempts.jsonl)
- [`post/pca9685-summary.json`](post/pca9685-summary.json)

Coverage:

- MODE1, MODE2, PRE_SCALE
- LED0_ON_L through LED15_OFF_H
- 67 registers total
- ALL_LED registers explicitly excluded
- three attempts per register on error
- every attempt includes UTC timestamp, expected reset value, actual byte, errno/exception, and attempt count

Result:

```text
42 registers succeeded
25 registers failed after retries
76 failed attempts reported errno 121
9 successfully read channel registers did not match reset state
```

Control registers were clean and at defined reset values:

```text
MODE1=0x11
MODE2=0x04
PRE_SCALE=0x1e
```

The 24 registers that failed before the change all failed again. One additional register, `LED1_ON_H`, failed after the cold boot. The failure pattern therefore remained deterministic rather than becoming clean.

An initial post-run using the incorrect MODE1 reset metadata is retained as `post/pca9685-*.initial-incorrect-mode1-reset.*` for auditability and is excluded from the canonical result.

## Sense HAT validation

Kernel-facing evidence:

- `1-0046` bound to `simple-mfd-i2c` as `sensehat`.
- `1-001c` (`lsm9ds1_magn`) existed but was unbound after an `errno 121` probe failure.
- `1-005c` (`lps25h`) existed but was unbound after an `errno 121` probe failure.
- `1-006a` (`lsm9ds1-accel`) existed but was unbound.
- No IIO devices exposed raw/scale files, so no valid kernel raw/scaled samples were available.

Userspace `sense-hat 2.2.0` validation collected five spaced samples without LED access:

| Sensor/API | Result |
|---|---|
| Construction | Succeeded |
| Accelerometer | Five `x=y=z=0` samples; vector norm `0.0 g` |
| Gyroscope | Five all-zero samples |
| Magnetometer | Five all-zero samples |
| Orientation | Five all-zero samples |
| Temperature via humidity | `Humidity Init Failed` on all samples |
| Humidity | `Humidity Init Failed` on all samples |
| Temperature via pressure | Returned `0` on all samples |
| Pressure | Returned `0` on all samples |

A stationary accelerometer should expose a plausible gravity vector near `1 g`; the measured `0.0 g` norm is physically invalid. Because kernel/IIO values were also unavailable, this is not classified as a userspace-only integration fault.

Full userspace data: [`post/sense-hat-high-level.json`](post/sense-hat-high-level.json).

## Classification

**Case D: PCA9685 corrupt, Sense HAT invalid.**

Firmware-supported EEPROM suppression and explicit manual Sense HAT v2 overlay loading did not resolve the stacked failure. The follow-up with all servos and Servo HAT `V+` disconnected reproduced the exact same final set of 25 failed PCA9685 registers. This substantially weakens both legacy HAT auto-detection and the connected actuator subsystem as primary causes.

The runtime bus reported `lost arbitration`, `SDA stuck at low`, and deterministic `errno 121` failures whenever both HATs were physically stacked. Unpowered resistance measurements found matched 2.0 kΩ pull-ups from both SDA and SCL to 3.3 V ([evidence](electrical-measurements.md)); a verified 50 kHz cold-boot test reproduced the exact same 25-register failure set ([evidence](i2c-50khz-test/20260823T160328Z/)).

Physical Sense HAT removal then resolved every failed PCA9685 register while preserving the existing boot configuration. Ten complete Servo HAT-only maps produced 670 successful reads, zero errors, and byte-for-byte identical snapshots; `lost arbitration` and `SDA stuck at low` also disappeared ([evidence](servo-hat-only/20260823T172645Z/)). The fault is therefore isolated to the Sense HAT's physical presence in the shared stack/runtime-I2C topology, though the exact mechanism may still be board electrical interaction or stack/contact geometry.

## Recommended next action

Keep all servo output blocked. The physical isolation has now produced a clean Servo HAT-only baseline:

1. Completed: unpowered SDA/SCL pull-ups measured at 2.0 kΩ on both lines.
2. Completed: verified 50 kHz stacked-HAT cold boot; no improvement.
3. Completed: physical Sense HAT removal; 10 clean PCA9685 maps, 670 reads, zero errors.
4. Completed: stale manual `rpi-sense-v2` overlay removed under rollback backup; cold boot eliminated ghost devices and preserved a 67/67 clean map.
5. Completed: verified nominal 50 Hz restored through the project-owned transport using only MODE1/MODE2/PRESCALE writes; all channels remained FULL_OFF and the post-map was clean.
6. Next: connect intended servos with external rail still off, then rerun the read-only map.
7. If clean, power the external rail while channels remain FULL_OFF and rerun the map before any motion.
8. Perform no motion until the hardware state, clean map, cutoff access, channel, pulse range, and supervision are explicitly confirmed.

The EEPROM suppression configuration remains a diagnostic configuration under test, not yet a declared permanent provisioning change.
