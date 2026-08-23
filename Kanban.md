# Dinergate Kanban

## Backlog

- [ ] Select ROS 2 distribution and Raspberry Pi OS image after target baseline check.
- [ ] Create electronics power-bench card for dual-rail power, servo cutoff, and measurement records.
- [ ] Create single-leg linkage feasibility card after compute baseline and power bench are documented.

## Ready

### DG-001 — Validate Pi 5 compute baseline and mock ROS 2 stack on target hardware

**Status:** Superseded / historical baseline; replaced by DG-017 for the new Pi
**Owner:** SKK / Leva coordination
**Source:** Cursor read-only repository review, 2026-07-16
**Target:** Raspberry Pi 5 SSH verified at `leva@dinergate` using a local SSH config alias to `192.168.1.48` and operator-provided authentication. Note: Pi hostname is `dinergate`, but true LAN name resolution still depends on router DNS or mDNS/Avahi; this Hermes host currently uses the SSH alias.

#### Objective

Establish the Fast Brain host platform on the Raspberry Pi 5 using approved Pi-only power, confirm thermal/boot stability, build the existing mock ROS 2 workspace, and prove the full node graph runs with `use_mock_hardware:=true` — without energizing servo `V+`, connecting a LiPo pack, or enabling real actuator backends.

This advances AGENTS.md step 1, **hardware bring-up**, at the compute layer while staying before powered servo work.

#### Scope

- Confirm Pi 5, cooler, storage, OS version, and chosen ROS 2 distro.
- Clone/sync this repository to the Pi.
- Build `ros2_ws` on the Pi.
- Launch the mock ROS 2 stack with `use_mock_hardware:=true`.
- Publish one low-speed command and observe topic contracts.
- Confirm the real hardware path remains blocked when `use_mock_hardware:=false`.
- Record results with hardware revision, software commit, date, operator, and pass/fail status.
- Optional only if HATs are physically present and servo `V+` is confirmed disconnected: run I2C detection and record observed addresses.

#### Acceptance criteria

- [ ] Pi 5 boots reliably on Pi-only power with no undervoltage events during a 10-minute idle + mock-stack run.
- [ ] `colcon build` succeeds on the Pi.
- [ ] `ros2 launch dinergate_robot robot.launch.py use_mock_hardware:=true` starts all expected nodes without crash loops.
- [ ] Publishing one bounded `geometry_msgs/Twist` to `/dinergate/cmd_vel_safe` produces four named joints on `/dinergate/leg_targets`.
- [ ] `/dinergate/servo_state` reports mock tracking, not real hardware output.
- [ ] `/dinergate/system_state` reports mock IMU, battery, and servo paths alive.
- [ ] Launching with `use_mock_hardware:=false` fails safely with the expected `servo_controller` RuntimeError.
- [ ] ROS 2 distro and OS image version are written down for follow-up documentation.
- [ ] No servo rail, LiPo pack, or leg linkage is connected during this card.

#### Verification commands

Run on the Pi after repo sync and ROS setup:

```bash
uname -a
cat /etc/os-release
printenv ROS_DISTRO

cd ~/dinergate/ros2_ws   # adjust if cloned elsewhere
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash

# Terminal 1
ros2 launch dinergate_robot robot.launch.py use_mock_hardware:=true

# Terminal 2
ros2 topic pub --once /dinergate/cmd_vel_safe geometry_msgs/msg/Twist \
  "{linear: {x: 0.05}, angular: {z: 0.0}}"
ros2 topic echo /dinergate/leg_targets --once
ros2 topic echo /dinergate/servo_state --once
ros2 topic echo /dinergate/system_state --once

# Confirm real actuator path is still blocked
ros2 launch dinergate_robot robot.launch.py use_mock_hardware:=false

# Optional only if HATs are present and servo V+ is disconnected
sudo i2cdetect -y 1

# Undervoltage / throttling checks
dmesg | grep -i undervolt || true
vcgencmd get_throttled 2>/dev/null || true
```

Local dev-machine syntax check:

```bash
cd /home/erik-desimone/AI/projects/dinergate/ros2_ws/src/dinergate_robot
python3 -m pytest test/test_syntax.py -q
```

#### Non-goals

- Do not build or energize custom dual-rail robot power distribution.
- Do not connect or test servos, leg linkages, PCA9685 `V+`, or LiPo power.
- Do not implement PCA9685, Sense HAT IMU, camera, battery monitor, or Hermes transport backends.
- Do not treat the current gait waveform as validated locomotion.
- Do not invent servo specs, dimensions, current ratings, or measurements.

#### Notes from Cursor review

- Repository is a strong pre-prototype foundation: documentation, safety gates, and mock ROS 2 boundaries are coherent.
- Critical risks remain hardware-side: actuator feasibility, measured power budget, hardware E-stop/servo cutoff, battery monitoring, and the missing safety-supervisor node.
- The next safe work should stay in hardware bring-up / mock-stack validation before powered actuator work. Boring, deliberate, and much less likely to produce a tiny quadruped smoke machine.

#### Hardware/software bring-up notes — 2026-07-24

- Target host confirmed over SSH as `dinergate`, Ubuntu 26.04 LTS, Raspberry Pi kernel `7.0.0-1014-raspi`, `aarch64`.
- Installed Sense HAT support on Dinergate: `python3-sense-hat 2.2.0-0ubuntu2`, `sense-hat 1.3.1ubuntu2`; `i2c-tools 4.4-2build3` was already installed.
- Enabled the Sense HAT framebuffer path by appending `dtoverlay=rpi-sense` to `/boot/firmware/config.txt` after backing it up as `/boot/firmware/config.txt.bak-sensehat-20260724T174133Z`; dynamically loaded the overlay for current-session testing because Hermes cannot execute host reboot commands.
- `SenseHat()` now constructs successfully with `/dev/fb0`, `rpisense_fb`, and `sensehat_joystick` active; temperature, humidity, orientation, accelerometer, gyroscope, and compass reads succeed.
- SKK performed a post-boot verification at the Dinergate shell: `dtoverlay -l` reported `No overlays loaded`, but `/dev/fb0` existed and `SenseHat()` returned live temperature, humidity, and orientation readings. Treat Sense HAT runtime as verified while noting that Ubuntu's `dtoverlay -l` may not list boot-applied/firmware-managed overlays in this configuration.
- Pressure via `SenseHat.get_pressure()` conflicts with the kernel `st-press-i2c` binding for `lps25h` at `1-005c`; kernel IIO pressure reads succeed (`in_pressure_raw=4133523`, `in_pressure_scale=0.000024414`, roughly `1009 mbar`). Prefer an IIO-backed pressure adapter rather than unbinding kernel drivers during normal operation.
- `i2cdetect -y 1` saw devices at `0x1c`, `0x40`, `0x46`, `0x5c`, `0x5f`, `0x6a`, and `0x70` while servo rail/actuator testing remained out of scope.
- Camera stack sees an `imx708_noir` sensor on CSI via `rp1-cfe`; installed `rpicam-apps 1.11.1-1ubuntu2` and `v4l-utils 1.32.0-2ubuntu1`.
- Added `leva` to `video`, `render`, `i2c`, and `input` groups so new SSH sessions can run camera, I2C, framebuffer, and joystick utilities without sudo where device permissions allow.
- Non-root `rpicam-hello --list-cameras` reports camera `0 : imx708_noir [4608x2592 10-bit RGGB]` with modes `1536x864`, `2304x1296`, and `4608x2592`.
- Added `dinergate_robot.sensor_backend` with mock and Sense HAT backends. The hardware backend reads temperature/humidity/orientation/accelerometer/gyro/compass from `sense_hat` and pressure from Linux IIO when available, avoiding normal-operation pressure-driver unbinds.
- Updated `imu_node` so `use_mock_hardware:=true` keeps deterministic desktop/mock behavior and `use_mock_hardware:=false` selects the Sense HAT backend for `/dinergate/imu` publishing.
- Hardware-probed the new backend on Dinergate via a temporary `/tmp` copy: `SenseHatSensorBackend` returned temperature `35.32 C`, humidity `37.41%`, IIO pressure `1009.14 hPa`, orientation, accel, gyro, and compass values successfully; temporary probe file was removed.

### DG-002 — Servo HAT bench-safety and no-motion PCA9685 validation

**Status:** Completed / historical no-motion groundwork
**Owner:** SKK / Leva coordination
**Source:** Sense HAT/camera bring-up completed, 2026-07-24
**Target:** Dinergate Raspberry Pi 5 with servo HAT(s) physically installed, actuator rail treated as disconnected/off unless explicitly verified otherwise.

#### Objective

Prepare the servo subsystem for a later single-servo motion test by validating only the non-actuating control-plane prerequisites: power boundary, I2C identity, driver import/scaffold, and rollback procedure. This card must not move a servo.

#### Scope

- Photograph or verbally confirm current servo power wiring state before any software probe.
- SKK reported four servos are physically plugged into servo HAT channels `0` through `3` and confirmed connector orientation is correct: each servo's signal/V+/ground alignment matches the HAT header. Per-leg/body mapping is not yet identified; PWM output remains gated to explicitly approved single-channel tests.
- Confirm PCA9685/I2C addresses already visible on bus 1 and identify expected board(s).
- SKK reported the servo `V+` rail is currently plugged into the Adafruit servo-HAT wall AC/DC converter: 5V 2A / 2000mA switching power supply, UL Listed. Voltage/current rating and present connection are now identified; supply polarity/common-ground assumptions, current draw under load, cutoff access, channel map, and motion safety remain gated.
- Safe no-motion probe on Dinergate confirmed `leva` has `i2c` group access and `/dev/i2c-1` is `root:i2c` `crw-rw----`; non-sudo `i2cdetect -y 1` works.
- Safe no-motion I2C scan saw `0x40` and `0x70`, consistent with a PCA9685 servo HAT/default all-call behavior; Sense HAT/kernel-bound devices also appear (`0x1c`, `0x5f`, `0x6a`, and `UU` at `0x46`/`0x5c`). No PWM commands were sent.
- PCA9685 Python stack was installed into Dinergate user venv `~/dinergate-venv`: `adafruit-circuitpython-pca9685 3.4.22`, `adafruit-circuitpython-servokit 1.3.24`, `Adafruit-Blinka 9.1.0`, and dependencies. Blinka required system `python3-lgpio 0.2.0.0-0ubuntu6`, installed via apt with `liblgpio1`; the venv was configured with `include-system-site-packages = true` so it can import the distro `lgpio` module.
- Import-only verification in `~/dinergate-venv` succeeded for `lgpio`, `board`, `busio`, `adafruit_pca9685`, `adafruit_servokit`, and `adafruit_motor.servo`. No I2C object, PCA9685 object, ServoKit object, or PWM command was created/sent during this check.
- Safe PCA9685 object-only probe succeeded in `~/dinergate-venv`: `busio.I2C(board.SCL, board.SDA)` and `PCA9685(i2c, address=0x40)` constructed, `pca.frequency` read as about `196.89 Hz`, then `pca.deinit()` completed. No channel objects were accessed, no duty-cycle writes were sent, no ServoKit object was created, and no servo angle commands were sent.
- I2C scan before PCA9685 object probe showed `0x40` and `0x70`; scan after `pca.deinit()` still showed `0x40` but not `0x70`, consistent with the driver changing PCA9685 all-call/default response state while leaving the primary device address present. Treat this as a control-plane register side effect, not a motion test.
- Added `dinergate_robot.servo_backend` with inert `MockServoBackend`, gated `Pca9685ServoBackend`, pulse conversion helpers, and explicit `ServoSafetyError` refusal unless `use_mock_hardware=false` and `enable_servo_output=true` are both set.
- Updated `servo_controller` so default config stays mock/disarmed; real hardware output now requires `enable_servo_output: true` in addition to disabling mock hardware.
- Added hardware-independent tests proving closed safety gates do not call I2C/PCA factories, hardware construction alone does not write channels, channel PWM writes only occur after explicit `write_angles`, and out-of-range angles are rejected before any channel write.
- Target-side no-motion probe copied `servo_backend.py` temporarily to `/tmp` on Dinergate and verified the default mock backend plus closed hardware gate in `~/dinergate-venv`; the probe reported `TARGET_MOCK_BACKEND_OK (1500, 1500, 1500, 1500)`, `TARGET_CLOSED_GATE_REFUSED_OK`, `NO_I2C_OBJECT_CREATED`, `NO_PCA9685_OBJECT_CREATED`, and `NO_PWM_COMMANDS_SENT`, then removed the temporary files.
- Draft the later single-servo neutral-pulse test procedure with cutoff/supply/common-ground requirements.

#### Acceptance criteria

- [x] Servo rail power state is recorded as measured/observed, not guessed.
- [x] I2C scan confirms PCA9685 address(es), expected default `0x40`/all-call behavior noted.
- [x] No PWM channel command is sent while servo rail state is unknown or unsafe.
- [x] Any PCA9685 backend code defaults to mock/no-output unless both `use_mock_hardware:=false` and an explicit servo safety flag are set.
- [x] A rollback path exists for disabling servo backend configuration.
- [x] A separate future motion card exists before any physical servo movement.

#### Verification commands

Run on Dinergate only, with servo `V+` disconnected or confirmed off:

```bash
hostname
id
groups
ls -l /dev/i2c-1
sudo i2cdetect -y 1
python3 - <<'PY'
try:
    import adafruit_pca9685
    print("adafruit_pca9685 import OK")
except Exception as exc:
    print(f"adafruit_pca9685 import not ready: {type(exc).__name__}: {exc}")
PY
```

#### Non-goals

- Do not connect LiPo power.
- Do not change actuator power setup beyond the already reported Adafruit 5V 2A servo-HAT supply without a new bench power plan.
- Do not move servos.
- Do not attach leg linkages.
- Do not run gait, standing, or walking tests.

### DG-003 — Single-servo neutral-pulse bench test

**Status:** Blocked / future motion card
**Owner:** SKK / Leva coordination
**Source:** DG-002 safety gate

#### Objective

Perform one supervised single-channel neutral-pulse test only after SKK explicitly approves physical motion.

#### Attempt log

- 2026-07-24: SKK approved one unloaded single-servo neutral pulse on PCA9685 channel `0` and confirmed hand near power cutoff. Command targeted `50 Hz`, `1500 µs`, `0.75 s`, computed duty cycle `4915`.
- The attempt aborted before the neutral pulse was applied: setting `pca.frequency = 50` raised `OSError: [Errno 121] Remote I/O error` from the I2C write path. Cleanup wrote channel `0` duty cycle `0`, confirmed `CHANNEL_0_PWM_OFF_CONFIRMED`, and `pca.deinit()` completed. Do not assume the servo received a neutral pulse.
- Follow-up no-motion diagnostic showed I2C address `0x40` still present, `PCA_CONSTRUCT_OK`, `frequency_read_hz=50.0288`, `PCA_DEINIT_OK`, and no channel writes during diagnostic. This suggests the failed frequency write may have partially taken effect, but motion testing remains blocked pending operator observation and explicit retry approval.
- SKK reported no visible movement observed from the channel `0` attempt. Treat DG-003 as not yet successfully actuated.
- 2026-07-24 reduced retry used slightly different settings with explicit approval: did not set frequency again, read existing frequency as `50.0288 Hz`, computed channel `0` neutral duty cycle `4918` for `1500 µs`, held it for `0.5 s`, then wrote channel `0` duty cycle `0` and deinitialized. Command completed successfully with `CHANNEL_0_NEUTRAL_PULSE_ON`, `CHANNEL_0_PWM_OFF`, `CHANNEL_0_PWM_OFF_CONFIRMED`, `PCA9685_DEINIT_OK`, and `DG003_REDUCED_RETRY_DONE`. SKK reported no visible movement after the successful software-side retry; treat physical actuation as still unconfirmed.
- 2026-07-24 slightly larger channel `0` retry ran with SKK watching: frequency was not set again, existing frequency read as `50.0288 Hz`, command sent `1500 µs` neutral for `0.25 s` then `1600 µs` for `0.75 s`, computed duty cycles `4918` and `5246`, then wrote channel `0` duty cycle `0` and deinitialized. Command completed successfully with `CHANNEL_0_NEUTRAL_ON`, `CHANNEL_0_1600US_ON`, `CHANNEL_0_PWM_OFF_CONFIRMED`, `PCA9685_DEINIT_OK`, and `DG003_SLIGHTLY_LARGER_DONE`. SKK reported no visible movement; physical actuation remains unconfirmed despite successful software-side PWM write.
- 2026-07-24 channel-identification sweep was approved for channels `0` through `3` using `1500 µs` for `0.2 s` then `1600 µs` for `0.6 s` per channel, frequency read only (`50.0288 Hz`), no frequency set. Channel `0` sequence completed (`NEUTRAL_ON`, `1600US_ON`, `PWM_OFF`), but the sweep aborted at channel `1` neutral write with `OSError: [Errno 121] Remote I/O error`. Cleanup attempted all channels; channel `0` off confirmation also hit `Errno 121`, while channels `1`, `2`, and `3` off confirmations and `pca.deinit()` completed. Follow-up no-motion diagnostic showed `0x40` still present, `PCA_CONSTRUCT_OK`, `frequency_read_hz=50.0288`, `PCA_DEINIT_OK`, and no channel writes. SKK observed no movement from any servo. Treat channel sweep as failed/incomplete; stop further motion until electrical/power path is inspected.
- SKK provided Adafruit Servo HAT documentation URL: <https://learn.adafruit.com/adafruit-16-channel-pwm-servo-hat-for-raspberry-pi/overview>. User reports soldering appears correct by the documentation.
- Adafruit docs confirm the HAT has separate Raspberry Pi/VCC logic power and 5-6V `V+` servo power; use either the 2.1mm DC jack or terminal block, not both; brown/black ground wire belongs on the bottom row and yellow/white signal wire on the top row; 5V 2A is documented as suitable for up to perhaps 4 servos.
- No-motion I2C stability check after the failed sweep showed eight consecutive `i2cdetect -y 1` scans with `0x40_PRESENT`; recent kernel log query for I2C/PCA/voltage/brownout hints returned no matching lines visible to the `leva` user.
- SKK measured approximately `5V DC` between the servo header middle pin (`V+`/red wire) and bottom pin (`GND`/brown-black wire), confirming servo rail power is reaching the headers.
- SKK and Leva-prime completed an independent SSH/hardware investigation: repeated `i2cdetect`, `i2cset`, read/write verify loops, `i2ctransfer` five-byte writes, and a custom `smbus2`/Linux `I2C_RDWR` PCA9685 driver successfully drove servo motion for 500 movement cycles / 2000 servo writes with zero failures. The Adafruit ServoKit/Blinka/PureIO path reproduced intermittent `OSError: [Errno 121] Remote I/O error` under both Python 3.14 and Python 3.13. Engineering conclusion: hardware, servo power, Sense HAT coexistence, and soldering are not indicated as root cause; avoid `adafruit_servokit` for Dinergate production servo control and implement a lightweight `smbus2` PCA9685 driver with explicit register control, calibration, angle limits, neutral/off handling, graceful shutdown, and retry logic.
- After servos were plugged back into channels `0-3`, a no-motion preflight showed `0x40` still present on I2C bus 1, but `smbus2` was not installed in either system `python3` or `~/dinergate-venv`. Installed `smbus2==0.6.1` into `~/dinergate-venv` for Hermes-run custom-driver servo tests.
- 2026-07-24 custom `smbus2`/Linux `I2C_RDWR` channel `0` conservative test ran with SKK watching. It did not use Adafruit ServoKit/Blinka/PureIO and did not set frequency; it read `MODE1=0x20`, `MODE2=0x04`, `PRESCALE=121`, estimated frequency `50.0288 Hz`, computed counts `307` for `1500 µs` and `328` for `1600 µs`, wrote channel `0` neutral for `0.25 s`, channel `0` `1600 µs` for `0.75 s`, confirmed channel `0` off, restored mode registers, and exited `0`. SKK reported no visible movement.
- 2026-07-24 SKK requested Sense HAT LED timing cue. First LED-cued custom-driver attempt flashed the Sense HAT, read PCA9685 registers, then aborted before any channel write during a mode-register write with `OSError: [Errno 121] Remote I/O error`; Sense HAT LEDs were cleared. Follow-up no-motion diagnostic showed `0x40` present, `MODE1=0x20`, `MODE2=0x04`, `PRESCALE=0x79`, channel `0` off registers `LED0_OFF_L=0x00`, `LED0_OFF_H=0x10`, and no channel writes during diagnostic.
- 2026-07-24 second LED-cued custom-driver test avoided all PCA9685 mode-register writes and only wrote channel `0`: blue Sense HAT countdown, green during `1500 µs`, white during `1600 µs`, red during channel-off cleanup, then LED clear. It read `PRESCALE=121`, estimated frequency `50.0288 Hz`, computed counts `307`/`328`, sent channel `0` neutral and `1600 µs`, confirmed off, cleared LEDs, and exited `0`. SKK reported a tentative very small twitch on attempt 2; treat physical actuation on channel `0` as observed but weak/tentative, not yet calibrated.
- 2026-07-24 LED-cued bidirectional channel `0` test ran with SKK watching: blue countdown, green `1500 µs` for `0.5 s`, white `1700 µs` for `1.0 s`, then intended yellow `1300 µs` for `1.0 s`. It used custom `smbus2`/Linux `I2C_RDWR`, no mode-register writes, and only channel `0`. Counts were `307`/`348`/`266`; green and white phases completed, but the yellow `1300 µs` write failed with `OSError: [Errno 121] Remote I/O error`. Cleanup confirmed channel `0` off and cleared Sense HAT LEDs. Follow-up no-motion diagnostic showed `0x40` present, `MODE1=0x20`, `MODE2=0x04`, `PRESCALE=0x79`, and channel `0` off registers `LED0_ON_L=0x00`, `LED0_ON_H=0x00`, `LED0_OFF_L=0x00`, `LED0_OFF_H=0x10`. SKK confirmed visible servo movement during this test; channel `0` physical actuation is confirmed, though the negative-offset leg of the test did not execute.
- 2026-07-24 SKK approved an easier-to-see LED-cued channels `0-3` test, approximately `45°`-class rather than endpoint motion: per channel, green `1500 µs` for `0.4 s`, white `1750 µs` for `0.9 s`, yellow `1250 µs` for `0.9 s`, red/off cleanup, using custom `smbus2`/Linux `I2C_RDWR`, no mode-register writes, and up to 3 retries per write. Counts were `307`/`359`/`256`. Channel `0` completed all three movement phases and off cleanup; SKK confirmed channel `0` visibly moved. Initial channel `1` off write failed 3/3, then channel `1` `1500 µs` write failed 3/3; channels `2-3` were not movement-tested because the script aborted at channel `1`. Cleanup confirmed channel `0`, `2`, and `3` off; channel `1` off write continued to fail and channel `1` registers could not be read afterward, though no successful channel `1` movement write occurred. A later off-recovery attempt wrote off successfully to channels `0`, `2`, and `3`; channel `1` off and readback still failed 5/5, and channel `3` readback also intermittently failed. Treat channel `0` as physically validated with visible movement; stop multi-channel movement until the exact proven Leva-prime driver/register sequence is integrated and channel `1` I2C failures are understood.

#### Required gates before execution

- SKK confirms hand is near the Adafruit 5V supply cutoff/unplug point.
- Channel map identifies which physical servo is on the selected PCA9685 channel.
- The selected servo is mechanically safe to twitch at neutral: no constrained linkage, no load, no pinch hazard.
- Command is limited to one channel and one neutral pulse window.
- Stop/deinit path is ready before the command runs.

#### Non-goals

- No multi-servo motion.
- No gait, standing, walking, or linkage-loaded motion.
- No repeated sweeps.
- No autonomous movement.

### DG-004 — Project-owned smbus2 PCA9685 servo backend

**Status:** Implemented / verified locally and target no-motion smoke passed
**Owner:** SKK / Leva coordination
**Source:** DG-003 channel `0` validation and ServoKit/Blinka/PureIO `Errno 121` investigation

#### Objective

Replace the Adafruit ServoKit/Blinka/PureIO runtime actuator path with a small project-owned PCA9685 register backend using `smbus2` and Linux `I2C_RDWR`, while preserving mock-first defaults and explicit servo-output safety gates.

#### Implementation notes

- Reworked `dinergate_robot.servo_backend` so hardware output uses `Smbus2Pca9685ServoBackend` and `Smbus2Pca9685Transport`; `Pca9685ServoBackend` remains a compatibility alias to the smbus2 backend.
- Hardware construction opens the transport only after both gates pass (`use_mock_hardware=false` and `enable_servo_output=true`) and does not write PCA9685 registers during construction.
- Runtime motion writes only configured channel LED registers (`LEDn_ON/OFF` payloads), avoiding ServoKit/Blinka/PureIO and avoiding unnecessary PCA9685 mode-register writes.
- Added `pulse_us_to_tick_count()` for 12-bit PCA9685 counts; tests lock the bench-observed values for `PRESCALE=121` / `50.0288 Hz`: `1500 µs -> 307`, `1600 µs -> 328`, `1750 µs -> 359`, `1250 µs -> 256`.
- Added per-write retry/backoff and `ServoWriteError` on retry exhaustion.
- Added `all_off()` / `off_channel()` cleanup paths and changed `deinit()` to attempt configured-channel off cleanup before closing transport.
- Added servo controller parameters for `i2c_bus`, `write_retries`, and `retry_delay_s`; config keeps defaults mock/disarmed.
- Added `smbus2` to Python package install requirements.

#### Local / target verification

- 2026-07-24 local verification after implementation:
  - `python3 -m compileall -q ros2_ws/src/dinergate_robot`
  - `python3 -m pytest ros2_ws/src/dinergate_robot/test -q`
  - Result: `17 passed in 0.03s`.
- 2026-07-24 target no-motion smoke copied the new `servo_backend.py` temporarily to `/tmp` on Dinergate and ran it in `~/dinergate-venv` without opening I2C transport or sending channel writes. Output confirmed `TARGET_SMBUS2_OK 0.6.1`, `TARGET_MOCK_BACKEND_OK (1500, 1500, 1500, 1500)`, `TARGET_CLOSED_GATE_REFUSED_OK`, `NO_I2C_TRANSPORT_CREATED`, and `NO_PCA9685_CHANNEL_WRITES_SENT`; temporary file removed afterward.

#### Safety notes

- Default config remains non-actuating: `use_mock_hardware: true`, `enable_servo_output: false`.
- Do not run further multi-channel motion from ad-hoc snippets; use the repo backend/test utility path after target no-motion smoke validates module import and safety gates.
- Channel `0` is physically validated with visible movement; channels `1-3` are not validated and channel `1` showed repeated I2C failures in ad-hoc tests.

### DG-005 — LED-cued repo-owned servo bench utility

**Status:** Implemented / first supervised motion run completed partially
**Owner:** SKK / Leva coordination
**Source:** DG-004 recommendation to replace haunted SSH snippets with an instrumented repo utility

#### Objective

Provide a repo-owned, operator-supervised test tool for channels `0-3` that uses the DG-004 smbus2 PCA9685 backend, Sense HAT timing cues, explicit motion acknowledgement, bounded pulse phases, and always-attempt cleanup.

#### Implementation notes

- Added `dinergate_robot.servo_bench_test` with CLI entry point `servo_bench_test`.
- The utility refuses to move unless `--enable-motion` is passed.
- Default test sequence per selected channel: blue countdown, green `1500 µs`, white `1750 µs`, yellow `1250 µs`, red/off cleanup, then LED clear.
- Uses the repo backend (`Smbus2Pca9685ServoBackend`) and does not write PCA9685 mode registers.
- Attempts cleanup/off writes for every requested channel even if one channel aborts.
- Added tests for channel parsing, phase construction, refusal without `--enable-motion`, per-channel sequencing, abort behavior, and cleanup attempts.
- Added console entry point in `setup.py`.

#### Verification

- Local verification after implementation:
  - `python3 -m compileall -q ros2_ws/src/dinergate_robot`
  - `python3 -m pytest ros2_ws/src/dinergate_robot/test -q`
  - Result: `23 passed in 0.05s`.
- Target no-motion refusal smoke copied the package files temporarily to `/tmp/dg_bench` on Dinergate, ran `python -m dinergate_robot.servo_bench_test --channels 0,1,2,3 --no-led` without `--enable-motion`, and confirmed `REFUSING_MOTION: pass --enable-motion after bench safety gates are satisfied`; temporary files removed afterward.

#### Motion run log

- 2026-07-24 SKK selected “I’m watching, cutoff ready — run channels 0–3 with LED cue now.” The committed utility was copied temporarily to `/tmp/dg_bench` on Dinergate and run with `--enable-motion --channels 0,1,2,3 --neutral-us 1500 --positive-us 1750 --negative-us 1250 --neutral-hold-s 0.4 --offset-hold-s 0.9 --write-retries 3 --retry-delay-s 0.05`.
- Channel `0` completed the full LED-cued sequence: blue countdown, green `1500 µs` (`tick_count=307`), white `1750 µs` (`tick_count=358`), yellow `1250 µs` (`tick_count=256`), and red/off cleanup with `CHANNEL_0_PWM_OFF_CONFIRMED`.
- Channel `1` began at green `1500 µs` but aborted with `ServoWriteError: PCA9685 write failed for channel 1 pulse 1500us after 3 attempt(s)`. Channels `2-3` were not movement-tested because the utility stopped at channel `1`.
- SKK reported only channel `0` visibly moved during this supervised run; no channel `1` movement was observed.
- Cleanup after abort reported `CHANNEL_0_CLEANUP_OFF_OK`, `CHANNEL_1_CLEANUP_OFF_FAIL ServoWriteError`, `CHANNEL_2_CLEANUP_OFF_OK`, `CHANNEL_3_CLEANUP_OFF_OK`, and `SENSE_HAT_LEDS_CLEARED`. The utility exited `1` with `completed_channels=1/4`.
- Post-abort no-motion diagnostic showed `MODE1=0x20`, `MODE2=0x04`, `PRESCALE=0x79`; channel `0` and `2` registers read as full-off (`off_h=0x10`), while channel `1` register read at `0x0a` and channel `3` register read at `0x14` failed with `OSError: [Errno 121] Remote I/O error`. No servo channel writes were sent during diagnostic.

#### Motion gate before running again

- SKK confirms he is watching and hand/cutoff access is ready.
- Command must include `--enable-motion`.
- Do not repeat channels `0-3` sweep until channel-specific I2C failure on channel `1` is understood; prefer targeted no-motion diagnostics or a channel `2`/`3` isolated test only if explicitly approved.
- 2026-07-24 after SKK reset and moved the four servo plugs from channels `0-3` to channels `4-7`, a channel `4` no-motion diagnostic read `MODE1=0x20`, `MODE2=0x04`, `PRESCALE=0x79`, but failed reading channel `4` register `0x16` with `OSError: [Errno 121] Remote I/O error`; no channel writes were sent in the pre-diagnostic.
- The first channel `4` motion attempt revealed a utility bug: arbitrary single-channel lists did not expand calibration arrays and aborted before any motion with `ServoConfigurationError: servo channel/calibration arrays must have equal length`. The utility was patched to generate matching min/max/direction arrays for the selected channel list and local verification passed with `24 passed in 0.05s`.
- After the fix, the LED-cued channel `4` motion test started, showed blue countdown and green `1500 µs`, then aborted before completing neutral with `ServoWriteError: PCA9685 write failed for channel 4 pulse 1500us after 3 attempt(s)`. Cleanup off for channel `4` also failed after 3 attempts, Sense HAT LEDs cleared, and the utility exited `1` with `completed_channels=0/1`. Post-run diagnostic again failed reading channel `4` register `0x16` with `OSError: [Errno 121]`; no servo channel writes were sent in that diagnostic.
- 2026-07-24 SKK requested one channel `4` retry because he did not remember the observation. The retry repeated the same pattern: blue countdown, green `1500 µs` cue, abort before a successful channel `4` neutral write with `ServoWriteError` after 3 attempts, cleanup off failed after 3 attempts, Sense HAT LEDs cleared, and post-retry diagnostic read `MODE1=0x20`, `MODE2=0x04`, `PRESCALE=0x79` but failed reading channel `4` register `0x16` with `OSError: [Errno 121]`. Utility exited `1` with `completed_channels=0/1`. SKK observed the Sense HAT lights flash but no servo movement on channel `4`.

### DG-006 — PCA9685 read-only register-map diagnostic

**Status:** Completed / points to deterministic channel-register access failures
**Owner:** SKK / Leva coordination
**Source:** Channel `1` and channel `4` motion attempts failed before successful PWM writes; SKK requested no-motion register map.

#### Scope and safety

- Ran on Dinergate against PCA9685 `0x40` on `/dev/i2c-1` using `smbus2`/Linux `I2C_RDWR`.
- Read-only register map over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*` registers.
- Four passes, no PWM/mode writes, no servo channel writes. The diagnostic only wrote register pointer bytes as part of normal I2C register reads.

#### Stable control registers

- `MODE1=0x20`: 4/4 reads OK.
- `MODE2=0x04`: 4/4 reads OK.
- `PRESCALE=0x79`: 4/4 reads OK.

#### Channel summary across four passes

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 4 | 12 | bad / mostly failing |
| `2` | 16 | 0 | clean |
| `3` | 8 | 8 | partial failure |
| `4` | 8 | 8 | partial failure; `0x16` failed 4/4 |
| `5` | 5 | 11 | bad / mostly failing |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 8 | 8 | partial failure |
| `9` | 0 | 16 | fully failing |
| `10` | 8 | 8 | partial failure |
| `11` | 8 | 8 | partial failure |
| `12` | 8 | 8 | partial failure |
| `13` | 4 | 12 | bad / mostly failing |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

#### Notable register failures

- Channel `4` register `0x16` (`CH04_ON_L`) failed 4/4, matching the channel `4` pre-test/post-test diagnostic failure.
- Channel `1` registers `0x0a`, `0x0b`, and `0x0d` failed 4/4; `0x0c` read OK 4/4.
- Channel `9` registers `0x2a-0x2d` all failed 4/4.
- `ALL_ON_L` `0xfa` and `ALL_ON_H` `0xfb` failed 4/4; `ALL_OFF_L` `0xfc` read OK 4/4; `ALL_OFF_H` `0xfd` was intermittent, OK 1/4 and failed 3/4.
- Most failures were deterministic per register across passes; only a few registers were intermittent. This is not behaving like a passive servo header solder fault.

#### Interpretation

- Servo output headers/solder are not the leading suspect because internal PCA9685 LED register reads fail even when no servo movement is commanded.
- The failure is not global I2C loss: `MODE1`, `MODE2`, and `PRESCALE` are stable, and several channel register blocks are fully clean.
- The pattern suggests PCA9685/register-access, bus timing/signal-integrity, HAT stacking, or board-level behavior. Next recommended no-motion isolation: repeat register map with servo rail off/unplugged, then with servos unplugged; if failures persist, test slower I2C baudrate or a replacement PCA9685 board/HAT.

### DG-007 — PCA9685 read-only register map with servo rail unpowered

**Status:** Completed / failure pattern persists with servo rail power removed
**Owner:** SKK / Leva coordination
**Source:** SKK turned off/unplugged external AC/DC servo rail power while leaving servos plugged into channels `4-7`, then requested a no-motion rerun.

#### Scope and safety

- Physical condition reported by SKK: external servo rail power off/unplugged, servos still plugged into channels `4-7`.
- Ran on Dinergate against PCA9685 `0x40` on `/dev/i2c-1` using `smbus2`/Linux `I2C_RDWR`.
- Read-only register map over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*` registers.
- Four passes, no PWM/mode writes, no servo channel writes. Only I2C register-pointer writes were sent as part of normal register reads.

#### Stable control registers

- `MODE1=0x20`: 4/4 reads OK.
- `MODE2=0x04`: 4/4 reads OK.
- `PRESCALE=0x79`: 4/4 reads OK.

#### Channel summary across four passes

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 4 | 12 | bad / mostly failing |
| `2` | 16 | 0 | clean |
| `3` | 8 | 8 | partial failure |
| `4` | 8 | 8 | partial failure; `0x16` failed 4/4 |
| `5` | 4 | 12 | bad / mostly failing |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 8 | 8 | partial failure |
| `9` | 0 | 16 | fully failing |
| `10` | 8 | 8 | partial failure |
| `11` | 8 | 8 | partial failure |
| `12` | 8 | 8 | partial failure |
| `13` | 4 | 12 | bad / mostly failing |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

#### Comparison to previous map

- The rail-off result is effectively the same deterministic pattern as DG-006.
- Clean channels remained clean: `0`, `2`, `6`, `7`, `14`, `15`.
- Persistently bad/partial channels remained bad/partial: `1`, `3`, `4`, `5`, `8`, `9`, `10`, `11`, `12`, `13`.
- Minor changes: channel `5` worsened from `5 OK / 11 fail` to `4 OK / 12 fail`; `ALL_OFF_H` changed from `1 OK / 3 fail` to `0 OK / 4 fail`.
- Removing external servo rail power did not improve channel-register read reliability. This argues against servo rail power/noise as the primary cause.

#### Interpretation

- Because the same internal register read failures persist with the external servo rail unpowered, the issue is unlikely to be caused primarily by powered servos or the AC/DC servo rail supply.
- Next safe isolation is to unplug the servos from channels `4-7` while keeping the servo rail unpowered, then rerun the same no-motion map. If the pattern persists with no servos connected, focus on PCA9685 board/HAT, GPIO stack seating, I2C signal integrity/baudrate, Sense HAT stacking, or board replacement.

### DG-008 — PCA9685 read-only register map with all servos unplugged

**Status:** Completed / failure pattern persists with no servos connected
**Owner:** SKK / Leva coordination
**Source:** SKK unplugged all servos and requested the no-motion register map rerun.

#### Scope and safety

- Physical condition reported by SKK: all servos unplugged; external servo rail still treated as unpowered from the prior isolation state.
- Ran on Dinergate against PCA9685 `0x40` on `/dev/i2c-1` using `smbus2`/Linux `I2C_RDWR`.
- Read-only register map over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*` registers.
- Four passes, no PWM/mode writes, no servo channel writes. Only I2C register-pointer writes were sent as part of normal register reads.

#### Stable control registers

- `MODE1=0x20`: 4/4 reads OK.
- `MODE2=0x04`: 4/4 reads OK.
- `PRESCALE=0x79`: 4/4 reads OK.

#### Channel summary across four passes

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 4 | 12 | bad / mostly failing |
| `2` | 16 | 0 | clean |
| `3` | 8 | 8 | partial failure |
| `4` | 8 | 8 | partial failure; `0x16` failed 4/4 |
| `5` | 4 | 12 | bad / mostly failing |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 8 | 8 | partial failure |
| `9` | 0 | 16 | fully failing |
| `10` | 8 | 8 | partial failure |
| `11` | 9 | 7 | partial failure |
| `12` | 8 | 8 | partial failure |
| `13` | 6 | 10 | bad / mostly failing |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

#### Comparison to servo-rail-off / servos-plugged map

- The all-unplugged result still preserves the same broad deterministic register-failure pattern.
- Clean channels stayed clean: `0`, `2`, `6`, `7`, `14`, `15`.
- Bad/partial channels stayed bad/partial: `1`, `3`, `4`, `5`, `8`, `9`, `10`, `11`, `12`, `13`.
- Channel `9` remained fully failing: `0 OK / 16 fail`.
- Channel `4` remained `8 OK / 8 fail`, with `CH04_ON_L` `0x16` still failing 4/4.
- Minor differences suggest ordinary intermittency, not a servo-loading fix: channel `11` improved from `8 OK / 8 fail` to `9 OK / 7 fail`; channel `13` improved from `4 OK / 12 fail` to `6 OK / 10 fail`; `ALL_ON_L` improved from `0 OK / 4 fail` to `1 OK / 3 fail`.

#### Interpretation

- Because the same internal PCA9685 register-read failures persist with no servos connected and servo rail power removed, servo load, servo wiring, and passive servo-header soldering are no longer leading suspects.
- The remaining likely fault domain is the PCA9685 board/HAT itself, GPIO/HAT stack seating, I2C bus signal integrity/timing, Sense HAT stacking interaction, or a board-level power/logic issue.
- Recommended next safe physical action: power down the Pi, reseat the Servo HAT/GPIO stack, optionally remove the Sense HAT from the stack if practical, then rerun the same no-motion map. If unchanged, test lower I2C baudrate or swap the PCA9685 board/HAT.

### DG-009 — PCA9685 read-only register map after Sense HAT removal

**Status:** Completed / register-map failures cleared after Sense HAT removal
**Owner:** SKK / Leva coordination
**Source:** SKK removed the Sense HAT and requested the no-motion register map rerun.

#### Scope and safety

- Physical condition reported by SKK: Sense HAT removed; all servos unplugged; external servo rail treated as unpowered from prior isolation state.
- Ran on Dinergate against PCA9685 `0x40` on `/dev/i2c-1` using `smbus2`/Linux `I2C_RDWR`.
- Read-only register map over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*` registers.
- Four passes, no PWM/mode writes, no servo channel writes. Only I2C register-pointer writes were sent as part of normal register reads.

#### Control registers after Sense HAT removal

- `MODE1=0x11`: 4/4 reads OK.
- `MODE2=0x04`: 4/4 reads OK.
- `PRESCALE=0x1e`: 4/4 reads OK.

#### Channel summary across four passes

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 16 | 0 | clean |
| `2` | 16 | 0 | clean |
| `3` | 16 | 0 | clean |
| `4` | 16 | 0 | clean |
| `5` | 16 | 0 | clean |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 16 | 0 | clean |
| `9` | 16 | 0 | clean |
| `10` | 16 | 0 | clean |
| `11` | 16 | 0 | clean |
| `12` | 16 | 0 | clean |
| `13` | 16 | 0 | clean |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

#### ALL_LED summary

- `ALL_ON_L`: 4/4 OK, value `0x00`.
- `ALL_ON_H`: 4/4 OK, value `0x00`.
- `ALL_OFF_L`: 4/4 OK, value `0x00`.
- `ALL_OFF_H`: 4/4 OK, value `0x00`.

#### Comparison to all-servos-unplugged / Sense HAT present map

- Previous all-unplugged map retained deterministic `Errno 121` failures on channels `1`, `3`, `4`, `5`, `8`, `9`, `10`, `11`, `12`, and `13`.
- After removing the Sense HAT, every channel register read succeeded across all four passes: `256 OK / 0 fail` for channel LED registers.
- `CH04_ON_L` `0x16`, previously 0/4 OK, is now 4/4 OK.
- Channel `9`, previously 0/16 OK, is now 16/16 OK.
- ALL_LED registers, previously partly failing, are now 16/16 OK across the four ALL_LED registers.

#### Interpretation

- Removing the Sense HAT cleared the PCA9685 internal register-read failures under the current no-servo/no-rail-power condition.
- The leading diagnosis shifts from PCA9685 board/header soldering to Sense HAT stacking / shared I2C interaction / GPIO stack seating / board-to-board mechanical contact.
- Do not resume motion immediately. Next safe step is a no-motion configuration sanity check that restores/verifies the PCA9685 50 Hz state using the repo backend, then another read-only map. After that, reintroduce hardware one variable at a time: servos unplugged + rail off, then servos plugged + rail off, then rail power on, then single-channel supervised motion.

### DG-010 — Repo-backend no-motion 50 Hz restore and sanity check

**Status:** Completed / 50 Hz restored and register map remains clean
**Owner:** SKK / Leva coordination
**Source:** SKK requested a no-motion 50 Hz restore/sanity check using the repo backend after Sense HAT removal cleared prior register-map failures.

#### Scope and safety

- Physical condition: Sense HAT removed; all servos unplugged; external servo rail treated as unpowered.
- Copied the current repo `servo_backend.py` to `/tmp/dg_no_motion/dinergate_robot/servo_backend.py` on Dinergate and used `Smbus2Pca9685Transport` from that module.
- No servo channel writes and no PWM channel writes were sent.
- Authorized no-motion configuration writes were limited to PCA9685 `MODE1`, `MODE2`, and `PRESCALE` for restoring 50 Hz.

#### Restore sequence

- Before restore:
  - `MODE1=0x11`
  - `MODE2=0x04`
  - `PRESCALE=0x1e`
  - estimated frequency: `196.88760080645162 Hz`
- Writes sent:
  - `MODE1_SLEEP_FOR_PRESCALE payload=0x00,0x10`
  - `PRESCALE_50HZ payload=0xfe,0x79`
  - `MODE2_TOTEM_POLE payload=0x01,0x04`
  - `MODE1_WAKE_AUTO_INCREMENT payload=0x00,0x20`
- After restore:
  - `MODE1=0x20`
  - `MODE2=0x04`
  - `PRESCALE=0x79`
  - estimated frequency: `50.028816598360656 Hz`
  - `RESTORE_MATCH mode1=True mode2=True prescale=True`

#### Post-restore read-only register map

- Four passes over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*`.
- Channel LED register summary: `256 OK / 0 fail`.
- ALL_LED summary: `16 OK / 0 fail`.
- Every channel `0-15`: `16 OK / 0 fail`.
- No `Errno 121` occurred.

#### Interpretation

- With the Sense HAT removed, the repo backend transport can restore the PCA9685 to the expected 50 Hz state and the full register map remains clean afterward.
- Current best diagnosis remains Sense HAT stack/shared-I2C/mechanical interaction rather than servo soldering or PCA9685 board failure in isolation.
- Next safe isolation: keep Sense HAT removed, plug servos into intended channels with servo rail still off, then rerun the no-motion register map. If clean, power the servo rail and rerun no-motion map before any supervised single-channel motion.

### DG-011 — PCA9685 read-only register map with servos plugged / servo rail unpowered

**Status:** Completed / register map remains clean with servos plugged and rail unpowered
**Owner:** SKK / Leva coordination
**Source:** SKK plugged the servos back in while keeping external servo-rail power off and requested the no-motion tests rerun.

#### Scope and safety

- Physical condition reported by SKK: Sense HAT removed; servos plugged back into the Servo HAT; external servo rail unpowered.
- Ran on Dinergate against PCA9685 `0x40` on `/dev/i2c-1` using `smbus2`/Linux `I2C_RDWR`.
- Read-only register map over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*` registers.
- Four passes, no PWM/mode writes, no servo channel writes. Only I2C register-pointer writes were sent as part of normal register reads.

#### Control registers

- `MODE1=0x20`: 4/4 reads OK.
- `MODE2=0x04`: 4/4 reads OK.
- `PRESCALE=0x79`: 4/4 reads OK.

#### Channel summary across four passes

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 16 | 0 | clean |
| `2` | 16 | 0 | clean |
| `3` | 16 | 0 | clean |
| `4` | 16 | 0 | clean |
| `5` | 16 | 0 | clean |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 16 | 0 | clean |
| `9` | 16 | 0 | clean |
| `10` | 16 | 0 | clean |
| `11` | 16 | 0 | clean |
| `12` | 16 | 0 | clean |
| `13` | 16 | 0 | clean |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

#### Aggregate summary

- Channel LED register reads: `256 OK / 0 fail`.
- ALL_LED register reads: `16 OK / 0 fail`.
- No `Errno 121` occurred.

#### Interpretation

- With Sense HAT removed, plugging the servos back in while the servo rail remains unpowered did not reintroduce I2C/register-map failures.
- This further clears passive servo-header soldering, servo plug loading, and unpowered servo wiring as primary causes.
- Next safe isolation: keep Sense HAT removed, power the external servo rail, and rerun the same no-motion register map before any supervised movement.

### DG-012 — PCA9685 read-only register map with servos plugged / servo rail powered

**Status:** Completed / register map remains clean with servo rail powered
**Owner:** SKK / Leva coordination
**Source:** SKK restored external servo-rail power and requested the no-motion tests rerun.

#### Scope and safety

- Physical condition reported by SKK: Sense HAT removed; servos plugged into the Servo HAT; external servo rail powered.
- Ran on Dinergate against PCA9685 `0x40` on `/dev/i2c-1` using `smbus2`/Linux `I2C_RDWR`.
- Read-only register map over `MODE1`, `MODE2`, `PRESCALE`, `LED0_ON/OFF` through `LED15_ON/OFF`, and `ALL_LED_*` registers.
- Four passes, no PWM/mode writes, no servo channel writes. Only I2C register-pointer writes were sent as part of normal register reads.

#### Control registers

- `MODE1=0x20`: 4/4 reads OK.
- `MODE2=0x04`: 4/4 reads OK.
- `PRESCALE=0x79`: 4/4 reads OK.

#### Channel summary across four passes

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 16 | 0 | clean |
| `2` | 16 | 0 | clean |
| `3` | 16 | 0 | clean |
| `4` | 16 | 0 | clean |
| `5` | 16 | 0 | clean |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 16 | 0 | clean |
| `9` | 16 | 0 | clean |
| `10` | 16 | 0 | clean |
| `11` | 16 | 0 | clean |
| `12` | 16 | 0 | clean |
| `13` | 16 | 0 | clean |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

#### Aggregate summary

- Channel LED register reads: `256 OK / 0 fail`.
- ALL_LED register reads: `16 OK / 0 fail`.
- No `Errno 121` occurred.

#### Interpretation

- With Sense HAT removed, powering the external servo rail while servos are plugged in did not reintroduce I2C/register-map failures.
- This clears servo rail power/noise as a current primary cause under the no-Sense-HAT configuration.
- Safe next step, if SKK is physically watching with cutoff access, is one supervised single-channel bench motion test using the repo-owned `servo_bench_test` utility, `--no-led`, and channel `4` first.

### DG-013 — Supervised channel 4 motion test, Sense HAT removed

**Status:** Completed / software sequence succeeded; SKK confirmed channel `4` moved
**Owner:** SKK / Leva coordination
**Source:** SKK requested `ch4` motion test after the powered-rail no-motion register map stayed clean.

#### Scope and safety

- Physical condition: Sense HAT removed; servos plugged; external servo rail powered.
- Copied current repo `servo_backend.py` and `servo_bench_test.py` to `/tmp/dg_ch4_motion/dinergate_robot/` on Dinergate.
- Ran repo-owned supervised bench utility with explicit `--enable-motion`, channel `4` only, and `--no-led` because Sense HAT is removed.
- No gait, standing, walking, linkage validation, multi-channel sweep, or endpoint sweep.
- Pulse sequence: `1500 us -> 1750 us -> 1250 us`; cleanup/off afterward.

#### Command behavior/result

- Utility start confirmed:
  - `DG_SERVO_BENCH_TEST_START`
  - `channels=4`
  - `TRANSPORT=smbus2_I2C_RDWR`
  - `NO_MODE_REGISTER_WRITES`
  - `frequency_hz=50`
- Phase counts:
  - `1500 us -> tick_count=307`, hold `0.4 s`
  - `1750 us -> tick_count=358`, hold `0.9 s`
  - `1250 us -> tick_count=256`, hold `0.9 s`
- Channel `4` completed all three pulse writes:
  - `CHANNEL_4_NEUTRAL_PULSE_ON pulse_us=1500 tick_count=307 duration_s=0.4`
  - `CHANNEL_4_POSITIVE_PULSE_ON pulse_us=1750 tick_count=358 duration_s=0.9`
  - `CHANNEL_4_NEGATIVE_PULSE_ON pulse_us=1250 tick_count=256 duration_s=0.9`
- Off/cleanup succeeded:
  - `CHANNEL_4_PWM_OFF_CONFIRMED`
  - `CHANNEL_4_CLEANUP_OFF_OK`
- Final utility status:
  - `DG_SERVO_BENCH_TEST_DONE completed_channels=1/1`

#### Post-motion no-motion diagnostic

- Ran focused no-motion diagnostic after the motion utility. No servo channel writes were sent in the post diagnostic.
- Results:
  - `MODE1=0x20`
  - `MODE2=0x04`
  - `PRESCALE=0x79`
  - `CH04_ON_L=0x00`
  - `CH04_ON_H=0x00`
  - `CH04_OFF_L=0x00`
  - `CH04_OFF_H=0x10`
- Interpretation: PCA9685 remained in expected 50 Hz state and channel `4` was left off after cleanup.

#### Interpretation

- This is the first successful channel `4` software motion sequence after Sense HAT removal: all requested writes completed and cleanup/off verified.
- SKK confirmed channel `4` visibly moved during the sequence.
- Channel `4` is validated under the no-Sense-HAT stack. Next safe expansion would be one channel at a time (`5`, then `6`, then `7`) with the same bounded utility and post-test diagnostics.

### DG-014 — Supervised channels 4-7 motion test, Sense HAT removed

**Status:** Completed / software sequence succeeded for all four channels; physical observations pending per channel
**Owner:** SKK / Leva coordination
**Source:** After confirming channel `4` moved, SKK asked whether to test all `4-7` next.

#### Scope and safety

- Physical condition: Sense HAT removed; servos plugged into `4-7`; external servo rail powered.
- Reused repo-owned supervised bench utility copied to `/tmp/dg_ch4_motion/dinergate_robot/` on Dinergate.
- Ran with explicit `--enable-motion`, `--no-led`, and channels `4,5,6,7`.
- No gait, standing, walking, linkage validation, or endpoint sweep.
- Pulse sequence for each channel: `1500 us -> 1750 us -> 1250 us`; cleanup/off afterward.

#### Command behavior/result

- Utility start confirmed:
  - `DG_SERVO_BENCH_TEST_START`
  - `channels=4,5,6,7`
  - `TRANSPORT=smbus2_I2C_RDWR`
  - `NO_MODE_REGISTER_WRITES`
  - `frequency_hz=50`
- All four channels completed all phases and off writes:
  - `CHANNEL_4_PWM_OFF_CONFIRMED`
  - `CHANNEL_5_PWM_OFF_CONFIRMED`
  - `CHANNEL_6_PWM_OFF_CONFIRMED`
  - `CHANNEL_7_PWM_OFF_CONFIRMED`
- Cleanup succeeded for all four channels:
  - `CHANNEL_4_CLEANUP_OFF_OK`
  - `CHANNEL_5_CLEANUP_OFF_OK`
  - `CHANNEL_6_CLEANUP_OFF_OK`
  - `CHANNEL_7_CLEANUP_OFF_OK`
- Final utility status:
  - `DG_SERVO_BENCH_TEST_DONE completed_channels=4/4`

#### Post-motion no-motion diagnostic

- Ran focused no-motion diagnostic after the `4-7` motion utility. No servo channel writes were sent in the post diagnostic.
- Control registers:
  - `MODE1=0x20`
  - `MODE2=0x04`
  - `PRESCALE=0x79`
- Channels `4-7` all read as off:
  - `ON_L=0x00`
  - `ON_H=0x00`
  - `OFF_L=0x00`
  - `OFF_H=0x10`
- `POST_DIAG_FAIL_COUNT=0`.

#### Interpretation

- Software/PCA9685 path successfully completed bounded motion writes and cleanup for channels `4-7` with the Sense HAT removed.
- SKK confirmed visible movement on all tested channels `4-7`; the `4-7` header bank is validated under the no-Sense-HAT stack.
- Next safe step is Sense HAT/IMU bring-up without destabilizing the now-clean PCA9685/servo path.

### DG-015 — Sense HAT / IMU bring-up preflight after servo validation

**Status:** Preflight completed / hardware currently removed, IMU not available to Python
**Owner:** SKK / Leva coordination
**Source:** After confirming channels `4-7` moved, SKK noted that Dinergate needs a working IMU before meaningful navigation.

#### Context

- Sense HAT removal cleared PCA9685 `Errno 121` register-map failures.
- With Sense HAT removed, PCA9685 register maps stayed clean through:
  - servos unplugged / rail unpowered,
  - servos plugged / rail unpowered,
  - servos plugged / rail powered,
  - supervised motion on channel `4`,
  - supervised motion on channels `4-7`.
- Current priority: restore IMU capability without reintroducing I2C instability on the Servo HAT.

#### Read-only target preflight

Physical condition recorded by Leva for the preflight: `sense_hat_currently_removed_servo_hat_present_servos_4_7_validated`.
No servo commands were sent.

Target facts:

- Host: `dinergate`.
- Kernel: `Linux dinergate 7.0.0-1014-raspi ... aarch64`.
- User groups include: `video`, `i2c`, `input`, `render`, `sudo`.
- Device nodes present:
  - `/dev/i2c-1`
  - `/dev/fb0`
  - `/dev/input/event*`

Installed packages:

- `python3-sense-hat 2.2.0-0ubuntu2`: installed.
- `sense-hat 1.3.1ubuntu2`: installed.
- `i2c-tools 4.4-2build3`: installed.
- `python3-rtimulib 7.2.1-0ubuntu8`: installed.
- `python3-pil`: installed.
- `python3-numpy`: installed.

Python import checks:

- `import sense_hat`: OK, version `2.2.0`.
- `import RTIMU`: OK.
- `import numpy`: OK, version `2.3.5`.
- `import PIL`: OK, version `12.1.1`.
- `from sense_hat import SenseHat`: OK.
- `SenseHat()`: OK.
- Sense HAT IMU access while the HAT is removed:
  - `get_orientation()`: `OSError: IMU Init Failed`.
  - `get_accelerometer_raw()`: `OSError: IMU Init Failed`.
  - `get_gyroscope_raw()`: `OSError: IMU Init Failed`.
  - `get_compass_raw()`: `OSError: IMU Init Failed`.

Overlay/module state:

- `dtoverlay -l`: `No overlays loaded` for current session.
- `/boot/firmware/config.txt` contains `dtoverlay=rpi-sense` at line 70.
- Overlay files present under `/boot/firmware/current/overlays/`:
  - `rpi-sense.dtbo`
  - `rpi-sense-v2.dtbo`
- Kernel modules loaded include:
  - `rpisense_fb`
  - `sensehat_joystick`
  - `st_pressure_i2c`
  - `st_magn_i2c`
  - related `st_sensors` / `industrialio` modules.

I2C scan while Sense HAT is removed:

- `0x40` visible for PCA9685.
- `0x46` appears as `UU`, likely kernel-bound by the Sense HAT overlay/module stack despite physical removal or stale/probed state.
- No IIO devices were listed under `/sys/bus/iio/devices/iio:device*` during this read-only preflight.

#### Interpretation

- Software/package prerequisites are mostly present.
- The immediate failure is not missing Python packages; it is hardware/overlay/device availability for IMU reads.
- Because Sense HAT removal fixed PCA9685 behavior, reintroducing the Sense HAT must be staged carefully, with no-motion PCA9685 maps after every physical/config change.
- The cleanest bring-up path is not to stack it back blindly and resume servo work. Treat the Sense HAT as an IMU subsystem that currently conflicts with the Servo HAT stack.

#### Proposed safe bring-up path

1. Keep the current no-Sense-HAT servo stack as the known-good baseline.
2. Power down before touching the HAT stack.
3. Reinstall the Sense HAT in the least mechanically stressful configuration practical.
4. Boot and run read-only checks only:
   - `i2cdetect -y 1`,
   - `SenseHat()` init,
   - orientation/accelerometer/gyro/compass reads,
   - `/sys/bus/iio/devices` inventory,
   - no-motion PCA9685 register map.
5. If IMU works but PCA9685 errors return, investigate physical stacking, GPIO pass-through contact, I2C pullups/bus loading, or moving IMU to a separate sensor board/bus rather than sharing this stack.
6. If IMU still fails, inspect overlay variant (`rpi-sense` vs `rpi-sense-v2`), current-session overlay load/reboot behavior, and kernel-bound IIO devices before changing code.
7. Only after both IMU reads and PCA9685 register maps are clean should supervised servo tests resume.

### DG-016 — Sense HAT reinstalled conflict check

**Status:** Completed / conflicts returned; no motion test run
**Owner:** SKK / Leva coordination
**Source:** SKK reinstalled the Sense HAT and requested rerunning the previous servo conflict tests.

#### Scope and safety

- Physical condition reported by SKK: Sense HAT reinstalled; Servo HAT present; servos on channels `4-7`; servo rail state assumed unchanged from previous powered state.
- Ran read-only Sense HAT/IMU checks, I2C scan, and PCA9685 register map.
- No servo channel writes were sent.
- No PWM/mode writes were sent.
- Because the PCA9685 register map was dirty, the supervised motion test was not run.

#### Sense HAT / IMU result

- `SenseHat()` initialized successfully.
- IMU reads succeeded:
  - orientation: OK, sample `roll=0.0063`, `pitch=359.2648`, `yaw=175.2704`.
  - accelerometer raw: OK, sample `x=0.0286`, `y=0.00024`, `z=2.3807`.
  - gyroscope raw: OK, sample all zero.
  - compass raw: OK, sample all zero.
- Temperature/humidity calls returned `0`; this may reflect kernel binding or Sense HAT library behavior and should not be treated as validated environmental sensing yet.
- `/sys/bus/iio/devices/iio:device*` still showed no IIO devices in the read-only inventory.

#### I2C scan

- `0x40`: PCA9685 visible.
- `0x46`: `UU`.
- Sense HAT-related addresses visible: `0x1c`, `0x5c`, `0x5f`, `0x6a`, `0x70`.

#### PCA9685 register-map result

Control registers were readable but PCA9685 state regressed from the no-Sense-HAT 50 Hz state:

- `MODE1=0x11` 4/4 reads OK.
- `MODE2=0x04` 4/4 reads OK.
- `PRESCALE=0x1e` 4/4 reads OK.
- `PRESCALE=0x1e` corresponds to approximately 196.9 Hz, not the restored servo-safe `0x79` / ~50 Hz state.

Channel read summary across four passes:

| Channel | OK reads | Failed reads | Classification |
|---:|---:|---:|---|
| `0` | 16 | 0 | clean |
| `1` | 4 | 12 | bad / mostly failing |
| `2` | 16 | 0 | clean |
| `3` | 8 | 8 | partial failure |
| `4` | 8 | 8 | partial failure |
| `5` | 4 | 12 | bad / mostly failing |
| `6` | 16 | 0 | clean |
| `7` | 16 | 0 | clean |
| `8` | 8 | 8 | partial failure |
| `9` | 0 | 16 | fully failing |
| `10` | 8 | 8 | partial failure |
| `11` | 8 | 8 | partial failure |
| `12` | 8 | 8 | partial failure |
| `13` | 4 | 12 | bad / mostly failing |
| `14` | 16 | 0 | clean |
| `15` | 16 | 0 | clean |

Aggregate:

- Channel LED register reads: `156 OK / 100 fail`.
- ALL_LED register reads: `4 OK / 12 fail`.
- Repeated failure signature: `OSError: [Errno 121] Remote I/O error`.

#### Interpretation

- The conflict came back immediately after reinstalling the Sense HAT.
- The IMU now works, but the PCA9685 register map returned to the same deterministic failure pattern seen before Sense HAT removal.
- The Servo HAT should not be used for motion in this stacked configuration.
- This strongly confirms a Sense-HAT-installed stack interaction: shared I2C/loading, mechanical GPIO stacking/contact, pullup interaction, overlay/kernel binding side effect, or combined electrical bus behavior.
- Next safe action is to power down and decide between stack remediation options before any servo motion:
  1. try a different physical stacking order / GPIO extender / ribbon cable,
  2. isolate the IMU on a separate I2C bus or use a different IMU board,
  3. test slower I2C baudrate,
  4. inspect pullup loading and board seating,
  5. restore PCA9685 50 Hz only after the stack is stable enough to produce a clean no-motion register map.

## In Progress

### DG-017 — Bring up replacement Raspberry Pi as the Dinergate Fast Brain

**Status:** In progress / 5 A supply verified; installed HAT stack fails no-motion PCA9685 map and Sense HAT sensor initialization
**Owner:** SKK / Leva coordination
**Source:** SKK reported a new Raspberry Pi and requested resuming Dinergate, 2026-08-06

#### Objective

Establish the replacement Raspberry Pi as a clean, reproducible Dinergate Fast Brain without importing assumptions from the previous Pi/HAT stack. Validate compute, storage, networking, repository, ROS 2, and mock-only software first. Hardware buses and actuator paths remain non-actuating until the installed HAT/sensor/power arrangement is explicitly recorded and passes fresh no-motion checks.

#### Read-only discovery completed

- `dinergate.local` currently resolves to `192.168.1.49`; the historical target was `192.168.1.48`.
- Key-based SSH as `leva@dinergate.local` succeeds.
- Target reports `Raspberry Pi 5 Model B Rev 1.1`, revision `c04171`, `aarch64`, 4 CPU cores, and approximately `3.9 GiB` RAM.
- Target OS is Ubuntu `26.04`; kernel is `7.0.0-1014-raspi`; Python is `3.14.4`.
- Root filesystem reports `116G` total and `106G` free.
- Target had approximately five minutes uptime during discovery.
- ROS environment is unset; `ros2` and `colcon` are absent.
- No Dinergate Git checkout was found at `~/dinergate` or `~/AI/projects/dinergate`.
- `/dev/i2c-1`, `/dev/i2c-13`, and `/dev/i2c-14` exist.
- No I2C scan, GPIO probe, package installation, PWM command, servo command, or power-state change was performed.
- Coordinator repository was clean on `main`, `21` commits ahead of `origin/main`.
- Local verification passed: robot package `24 passed`; simulation package `3 passed`; `compileall` and `git diff --check` passed.

#### Physical state confirmed by SKK

- The new Raspberry Pi is currently bare: no HATs or sensors are installed.
- No Sense HAT or Servo/PCA9685 HAT is installed.
- No servos are connected.
- No external servo power supply is connected to the Pi/HAT stack.
- Hardware-bus and actuator testing therefore remains out of scope until components are installed under a later staged card.

#### Repository synchronization completed

- Created and verified a complete Git bundle from the coordinator repository, transferred it directly over SSH, and cloned it to `/home/leva/dinergate` without pushing the coordinator-only commits to GitHub.
- Repaired the bundle clone's missing symbolic remote HEAD by explicitly creating local branch `main` from `origin/main`.
- Target checkout is clean at commit `aef2b3c`; 75 tracked files are present.
- Target-side `python3 -m compileall -q ros2_ws/src/dinergate_robot simulation` passed.
- Target-side tests were not run because `pytest` is not installed; no dependency was installed implicitly.
- Replaced the deleted temporary-bundle origin with the canonical repository URL: `git@github.com:sirrolfofspork/dinergate.git`. No GitHub authentication or push was attempted from the Pi.

#### ROS 2 installation and pre-reboot verification

- Official ROS documentation confirms ROS 2 Lyrical Luth deb packages support Ubuntu Resolute 26.04 on arm64 and recommends Lyrical as the current stable distribution for this platform.
- Selected the headless `ros-lyrical-ros-base` package plus `ros-dev-tools`; the desktop bundle is unnecessary for this Fast Brain target.
- SKK completed the operator-authenticated install of official `ros2-apt-source` `1.2.0`, `ros-lyrical-ros-base` `0.13.0-3resolute.20260607.071346`, and `ros-dev-tools` `1.0.1`.
- Sourcing `/opt/ros/lyrical/setup.sh` reports `ROS_DISTRO=lyrical`; the `ros2` CLI, `colcon`, `rosdep`, and `pytest 9.0.2` are present.
- Target tests passed: `27 passed in 0.11s` across the robot and simulation test suites.
- A clean `colcon build --symlink-install` completed: one package, `dinergate_robot`, succeeded; its installed prefix resolves under `~/dinergate/ros2_ws/install/dinergate_robot`.
- Target remains clean for tracked files at commit `600d167`; build/install/log outputs are generated workspace artifacts.
- `rosdep check` reports its normal first-use blocker: `sudo rosdep init` and user-level `rosdep update` have not yet been run.
- Running kernel remains `7.0.0-1014-raspi`; installed kernel meta package is `7.0.0-1016.16`, `/var/run/reboot-required` is present, and `/boot/firmware/new` contains staged boot assets.
- Pi login also warned that the connected supply is not capable of 5 A and peripheral power will be restricted. This is acceptable for current bare-Pi/mock-only work but not a final peripheral/actuator power baseline.

#### Post-reboot and mock-stack verification

- Pi booted successfully on kernel `7.0.0-1016-raspi`; `/var/run/reboot-required` is absent and `/boot/firmware/new` no longer contains staged boot assets.
- Post-boot temperature was `44.1 C`; the boot journal exposed no visible power/undervoltage/throttling warnings at warning priority.
- `pemmican-cli` still explicitly reports that the connected supply did not negotiate 5 A and peripheral power is restricted. Keep peripheral/HAT work blocked until the supply baseline is corrected.
- SKK powered down and replaced the original supply with a larger USB-C PD supply reported as 5 A capable, then booted again. The fresh boot still produced the same `pemmican-cli` no-5-A-negotiation warning; no boot-journal brownout/undervoltage match was visible. Treat the alternate brick/profile combination as not validated for the Pi 5 peripheral baseline.
- SKK then replaced the cable with a newer USB-C cable and confirmed the Pi was connected to the charger's top purple `USB-C1` port. The supply is a MEKIOJEO 12-port 380 W charging station, Amazon ASIN `B0FB94HQV3`; its listing advertises `USB-C1` as 65 W maximum, USB-C2 through C8 as 30 W maximum, and does not advertise a 5 V / 5 A output profile. The Pi remained stable at `41.9 C` with no matching boot-log power warnings, but `pemmican-cli` again reported no full 5 A negotiation. Treat this charger as unsuitable for the unrestricted Pi 5 peripheral baseline despite its higher-voltage 65 W laptop capability.
- Do not suppress `pemmican-cli`, force a firmware current override, or infer 5 V / 5 A support from a generic 5 A cable/brick rating. Verify the exact advertised output profile and cable, or use the official Raspberry Pi 27 W supply.
- SKK ordered a replacement supply optimized for Raspberry Pi 5 and explicitly rated at 5 V / 5.1 A. Keep HAT/peripheral staging blocked until it arrives, the Pi boots cleanly on it, and `pemmican-cli` no longer reports restricted peripheral power.
- SKK also tested another PD source with a live voltage/current display. It booted the Pi cleanly at `39.7 C` with no matching boot-log power warnings and showed approximately `0.6 A` idle draw, but its printed 5 V profile is limited to 3 A. `pemmican-cli` correctly retained the no-5-A warning; this source is unsuitable for clearing the peripheral gate.
- SKK installed the new Pi-compatible supply, continuity-tested and installed all HATs, and installed the camera. Servos remain unplugged and the servo-board `V+` rail remains unpowered. Exact supply model/cable are **TBD pending operator confirmation**.
- On the new supply, `pemmican-cli` produced no warning and exited `0`, clearing the restricted-peripheral-power gate. The current boot showed no journal matches for undervoltage, brownout, throttling, voltage, or power-supply warnings; CPU temperature was `44.6 C` at roughly 15 minutes uptime.
- The Pi is running kernel `7.0.0-1016-raspi`; `/var/run/reboot-required` requests kernel `7.0.0-1017-raspi` plus `linux-base`. No reboot was performed during this diagnostic pass.
- Read-only hardware inventory showed PCA9685 primary address `0x40` and all-call address `0x70`; Sense HAT-related devices at `0x1c`, kernel-owned `0x46`, kernel-owned `0x5c`, `0x5f`, and `0x6a`; framebuffer `/dev/fb0`; and the expected I2C/media device nodes.
- Non-root `rpicam-hello --list-cameras` enumerated camera `0` as `imx708_noir [4608x2592 10-bit RGGB]` with `1536x864`, `2304x1296`, and `4608x2592` modes. This validates enumeration only; no image or video was captured.
- Four-pass no-motion PCA9685 register-map testing used one-byte register-pointer transactions followed by one-byte reads. It sent no mode, prescale, PWM, or channel-data writes. Control reads were stable at `MODE1=0x11`, `MODE2=0x04`, and `PRESCALE=0x1e`, each `4/4` successful.
- The PCA9685 reproduced the exact historical stacked-Sense-HAT failure pattern despite the replacement Pi, validated supply, continuity-tested HATs, disconnected servos, and unpowered servo rail: channel registers `156 OK / 100 fail`; ALL_LED registers `4 OK / 12 fail`; repeated `Remote I/O error`. Channels `0`, `2`, `6`, `7`, `14`, and `15` were clean; channel `9` failed `16/16`; channels `1`, `5`, and `13` were mostly failing; channels `3`, `4`, `8`, `10`, `11`, and `12` partially failed. No servo motion test is permitted in this stack state.
- `SenseHat()` constructed through the framebuffer, but orientation, accelerometer, gyroscope, and compass reads failed with `IMU Init Failed`; temperature and humidity failed with `Humidity Init Failed`. Kernel IIO exposed working pressure (`lps25h`) and magnetometer (`lsm9ds1_magn`) samples, while `lsm9ds1-accel` existed at `1-006a` without a bound driver and no humidity IIO device was instantiated. Treat Sense HAT sensing as only partially initialized.
- Engineering interpretation: the exact PCA9685 failure reproduced across the old and replacement Pi under unloaded/unpowered actuator conditions, strongly reducing the likelihood of Pi hardware, servo load, servo wiring, or servo-rail power as causes. Remaining leading domains are stacked-HAT interaction, GPIO seating/stack geometry, I2C loading/pullups/signal integrity, Sense HAT driver/overlay behavior, or the PCA9685 HAT itself. The installed `1017` kernel should be tested after an operator-approved reboot before physical stack isolation.
- SKK performed the operator-authenticated reboot. The Pi returned on `7.0.0-1017-raspi`; the reboot-required marker cleared. `pemmican-cli` remained silent with exit `0`, no current-boot power-warning matches appeared, and the immediate post-boot CPU temperature was `50.1 C`.
- Kernel `1017` changed Sense HAT driver ownership: `0x1c`, `0x5c`, and `0x6a` were visible without kernel driver bindings. Direct `SenseHat()` IMU/orientation methods no longer raised initialization errors, but three spaced samples returned all-zero orientation, accelerometer, gyro, and compass values, including zero accelerometer Z. These are not physically credible sensor readings and do not validate the IMU. Temperature and humidity still failed with `Humidity Init Failed`.
- Camera enumeration remained healthy after reboot: `imx708_noir` and all three expected modes were present; no capture was performed.
- The post-reboot four-pass no-motion PCA9685 map was exactly unchanged from kernel `1016`: `MODE1=0x11`, `MODE2=0x04`, `PRESCALE=0x1e`; channel reads `156 OK / 100 fail`; ALL_LED reads `4 OK / 12 fail`; `112` total errors; identical per-channel classifications. Kernel `1017` therefore does not resolve the stacked-HAT/PCA9685 conflict. Keep PWM and servo-board power blocked and proceed to physical stack isolation.
- `rosdep` is initialized and updated. `rosdep check` reports system dependencies satisfied, then flags missing Resolute mapping data for `ament_python`; this did not block tests or build and remains a metadata follow-up rather than a runtime dependency failure.
- Post-reboot tests passed: `27 passed in 0.08s`.
- Post-reboot `colcon build --symlink-install` passed: one package finished successfully.
- Launched all nine nodes with `use_mock_hardware:=true`: `battery_monitor`, `camera_node`, `diagnostics`, `expression_controller`, `gait_controller`, `hermes_client`, `imu_node`, `navigation`, and `servo_controller`.
- Initial `ros2 node list` returned a stale partial graph; restarting the local ROS daemon exposed all nine live nodes. Process inventory independently confirmed all nine were running.
- Published one bounded `geometry_msgs/Twist` command with `linear.x=0.05` and `angular.z=0.0` to `/dinergate/cmd_vel_safe`.
- `/dinergate/leg_targets` published the four ordered joints: `front_left`, `front_right`, `rear_left`, and `rear_right`.
- `/dinergate/servo_state` reported `tracking_mock`.
- `/dinergate/system_state` reported `prototype_mock;imu=ok;battery=ok;servo=ok`.
- `/dinergate/imu` published the deterministic mock IMU sample with identity orientation and `9.80665 m/s^2` Z acceleration.
- Closed-gate probe with `use_mock_hardware=false` and `enable_servo_output=false` refused startup with the expected fatal message and `ServoSafetyError`; no real backend was opened.
- Terminating the coordinator-side SSH wrapper did not terminate the remote ROS children. Targeted remote cleanup was required; final verification reported `remaining_dinergate_processes=0`.

#### Next safe implementation sequence

1. **Completed:** confirm target identity and bare physical hardware/power state.
2. **Completed:** sync the repository to the Pi without overwriting coordinator-only work.
3. **Completed:** install ROS 2 Lyrical and build the workspace.
4. **Completed:** initialize/update rosdep, reboot, and verify kernel `7.0.0-1016-raspi` with clean staged-boot state.
5. **Completed:** run the complete mock stack and verify the real actuator gate refuses unsafe configuration.
6. **Completed for bare-Pi baseline:** run read-only OS/network/thermal/power checks; replace or validate a proper 5 A supply before peripherals.
7. Only after physical-state confirmation, inventory I2C devices without changing PCA9685 mode, frequency, or channel registers.
8. Treat the replacement Pi as a fresh experiment: do not assume the old Sense-HAT/PCA9685 conflict is fixed or reproduced until measured.

#### Safety gates / non-goals

- No servo PWM, gait, standing, walking, linkage-loaded motion, or autonomous movement.
- No ServoKit/Blinka/PureIO actuator path; retain the project-owned `smbus2`/Linux `I2C_RDWR` backend and closed-by-default gates.
- No Sense HAT and Servo HAT co-use until a fresh no-motion PCA9685 register map is clean.
- No package installs, boot-overlay changes, I2C configuration writes, or reboot without an explicit scoped step and rollback note.
- No push to GitHub until the local-ahead history is reviewed intentionally.

### DG-018 — Software-only stacked-HAT EEPROM isolation

**Status:** Completed / Case D; no servo or PCA9685 data writes
**Owner:** SKK / Leva coordination
**Source:** Controlled cold-boot test requested 2026-08-23 after the same stacked-HAT failure reproduced on two Pi 5 units and kernels `1016`/`1017`.

#### Test configuration

- Both HATs remained physically stacked. SKK later corrected the original physical-state report: servos and external Servo HAT power were still connected during the first run.
- Preserved the exact pre-test evidence under `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/`.
- SKK read the physical PCB marking as `Sense Hat version 2`; selected `rpi-sense-v2` rather than guessing.
- Created target rollback backup `/boot/firmware/config.txt.pre-stacked-hat-eeprom-test-20260823T141219Z`; its SHA-256 matches the preserved pre-test config.
- Applied only the diagnostic boot delta: `force_eeprom_read=0`, empty `dtoverlay=`, retained `dtparam=i2c_arm=on`, and manually loaded `dtoverlay=rpi-sense-v2`.
- Halted the Pi; SKK performed the requested full power-off/on cold cycle. The off interval was operator-executed rather than software-timed.
- Firmware log loaded only the intended manual `rpi-sense-v2` HAT overlay; `/proc/device-tree/hat` was absent; GPIO0/1 ID pins showed no active function while GPIO2/3 remained SDA1/SCL1.

#### Corrected PCA9685 diagnostic

- Added a repo-owned 67-register, combined-`I2C_RDWR`, read-only diagnostic with per-attempt JSONL and tests.
- Excludes `ALL_LED_*` readback from pass/fail criteria.
- Correct defined reset values are `MODE1=0x11`, `MODE2=0x04`, `PRE_SCALE=0x1e`, and channel LED registers `0x00`.
- Local targeted tests passed: `10 passed`.
- Pre-change: `43` registers succeeded, `24` exhausted retries, `72` `errno 121` attempts.
- Post-cold-boot: `42` registers succeeded, `25` exhausted retries, `76` `errno 121` attempts, and `9` successfully read channel registers mismatched reset state.
- All `24` pre-change failed registers failed again; `LED1_ON_H` became one additional post-boot failure.

#### Sense HAT result

- Boot-time pressure and magnetometer probes logged `lost arbitration`, `SDA stuck at low`, and `-121` Who-Am-I failures.
- Only the `0x46` Sense HAT MFD bound; `0x1c`, `0x5c`, and `0x6a` remained unbound and no IIO sensor devices exposed raw/scaled samples.
- `SenseHat()` constructed, but five samples returned all-zero acceleration/gyro/magnetometer/orientation; acceleration norm was `0.0 g`, physically invalid.
- Humidity and humidity-derived temperature failed initialization; pressure and pressure-derived temperature returned invalid zero values.

#### Corrected physical-state repeat

- SKK powered down, disconnected external Servo HAT power, unplugged all servos, and rebooted with both HATs still physically stacked.
- Verified the same `force_eeprom_read=0`, empty `dtoverlay=`, `dtparam=i2c_arm=on`, and manual `rpi-sense-v2` configuration after a fresh boot at `2026-08-23 14:43:36 UTC`.
- The corrected run reproduced the **exact same 25 failed PCA9685 registers**, `42` successful final reads, `25` exhausted reads, `9` reset mismatches, and reset-state control values `MODE1=0x11`, `MODE2=0x04`, `PRE_SCALE=0x1e`.
- Kernel boot logs again showed `lost arbitration`, `SDA stuck at low`, and `-121` magnetometer/pressure Who-Am-I probe failures.
- Sense HAT IMU remained all-zero with `0.0 g` acceleration norm; humidity still failed. Pressure was intermittent (`0` or approximately `995.6 mbar`) and pressure-derived temperature was implausible/intermittent, so sensing remained invalid.
- This repeat eliminates connected servos, servo wiring/load, and the powered Servo HAT `V+` rail as sufficient causes of the failure.
- Full repeat evidence: `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/repeat-no-actuators-20260823T144430Z/README.md`.

#### Classification and next action

- **Case D:** PCA9685 corrupt, Sense HAT invalid.
- EEPROM suppression and manual overlay selection did not resolve the stack; the actuator-disconnected repeat also reproduced identically. Firmware HAT auto-detection and the connected actuator subsystem are therefore both weakened as primary causes.
- Keep servo output blocked. Unpowered measurements found matched 2.0 kΩ pull-ups from SDA and SCL to 3.3 V, ruling out a gross static short/mismatch. A cold boot with live bus-1 `clock-frequency=50000` reproduced the exact same 25 failed PCA9685 registers, 9 reset mismatches, `SDA stuck at low`, and invalid Sense data; nominal 100 kHz timing is not a sufficient cause. The baud override was then rolled back byte-for-byte and a second cold cycle verified live bus 1 back at `100000` Hz.
- Powered probing was skipped because SKK lacked safe probe hardware. Next isolation is a GPIO interposer/extender or alternate I2C bus; capture waveforms only when safe test access exists.
- Electrical measurements: `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/electrical-measurements.md`.
- 50 kHz test evidence: `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/i2c-50khz-test/20260823T160328Z/README.md`.
- SKK then physically removed the Sense HAT while the manual overlay remained configured. The Servo HAT-only PCA9685 map became fully clean: initial `67/67` successful reads and ten additional byte-identical maps totaling `670` reads with zero errors. All 25 formerly failing positions recovered, and boot logs no longer contained `lost arbitration` or `SDA stuck at low`.
- All sixteen PCA channels currently have `FULL_OFF` set (`LEDn_OFF_H=0x10`), a safe pre-existing output-disabled state; `PRE_SCALE=0x1e` remains non-servo-safe. No writes or motion were issued.
- Servo HAT-only evidence: `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/servo-hat-only/20260823T172645Z/README.md`.
- The stale manual Sense overlay was removed under `/boot/firmware/config.txt.pre-remove-sense-overlay-20260823T173338Z`; a cold boot removed all ghost Sense nodes/probe errors and preserved a `67/67` clean PCA map.
- The established repo-transport no-motion sequence wrote only MODE1/MODE2/PRESCALE and restored `MODE1=0x20`, `MODE2=0x04`, `PRE_SCALE=0x79` (`50.0288 Hz`). All 64 channel bytes remained unchanged, all 16 channels remained FULL_OFF, and an independent post-restore map was `67/67` clean with zero errors.
- Cleanup/50 Hz evidence: `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/servo-hat-only/20260823T172645Z/post-overlay-cleanup/20260823T173338Z/README.md`.
- Physical motion remains blocked. Next gate: connect intended servos with rail off and rerun the map; then rail on with channels FULL_OFF and rerun before any supervised single-channel motion.
- **Hardware reintroduction passed:** SKK connected servos to channels `0–3` with external rail off; map remained `67/67` clean. Cold-boot-reset PCA state was restored to `MODE1=0x20`, `MODE2=0x04`, `PRE_SCALE=0x79` using zero channel writes, and the post-map remained clean.
- SKK then energized external Servo HAT power with cutoff access and reported no unexpected movement. The rail-on map remained `67/67` clean, all channels FULL_OFF, and byte-for-byte identical to the rail-off post-50-Hz map.
- Hardware reintroduction evidence: `diagnostics/hardware-reintroduction/20260823T174603Z/README.md`.
- SKK explicitly approved one unloaded/restrained channel-0 test while watching with immediate cutoff access: `1500 µs` for `0.5 s`, then immediate FULL_OFF. Both writes succeeded on attempt 1; cleanup readback passed; controls stayed at `0x20/0x04/0x79`; post-motion map was `67/67` clean. SKK observed channel 0 moved normally and stopped, then de-energized external Servo HAT power.
- No sweep, gait, multi-channel command, or repeat motion was issued.
- Full evidence and rollback details: `diagnostics/stacked-hat-eeprom-test/20260823T141219Z/README.md`.

### DG-019 — Fail-closed PCA9685 frequency preparation

**Status:** Done

**Purpose:** Prevent servo pulse calculations from assuming 50 Hz when the PCA9685 has cold-reset to another prescale.

**Scope:**

- Keep backend construction non-writing.
- Add an explicit preparation lifecycle that reads PCA control/channel state, safely programs and verifies the requested frequency, and records effective frequency.
- Refuse `write_pulse_us` and `write_angles` until preparation succeeds.
- Keep cleanup (`off_channel`, `all_off`, `deinit`) available while unprepared.
- Update the ROS controller and supervised bench utility to prepare explicitly.
- Add fake-transport regression coverage for reset state, already-ready state, unsafe active channels, write/readback failures, idempotence, and effective-frequency pulse conversion.

**Non-goals:**

- No ServoKit/Blinka/PureIO migration.
- No gait, sweep, multi-channel motion, or autonomous movement.
- No hardware writes until local tests pass; hardware validation begins rail-off and requires a fresh gate before motion.

**Acceptance checks:**

- [x] Constructor remains zero-write.
- [x] Motion before preparation fails with zero channel writes.
- [x] Cold-reset controls are changed only by the proven MODE1/PRE_SCALE/MODE2/MODE1 sequence.
- [x] Already-correct controls require no control writes.
- [x] Preparation refuses active PWM state and verification mismatch.
- [x] Effective frequency derives from verified prescale and drives pulse conversion.
- [x] Robot and simulation test suites pass (`63` and `3`).
- [x] Rail-off cold-reset hardware validation passes with clean `67/67` before/after maps and byte-identical channel state.
- [x] Two separately approved bounded channel-0 canaries cleaned up FULL_OFF; repeat had no visible displacement and was not escalated.

**Evidence:** `diagnostics/frequency-preparation/20260823T190346Z/README.md`.

**Result:** Cold-reset `0x11/0x04/0x1e` was transformed by the new backend to verified `0x20/0x04/0x79` using exactly four control writes, zero channel writes, and an idempotent second preparation. Final map remained `67/67` clean; external servo rail was turned off afterward.

### DG-020 — ROS hardware timeout and runtime disarm

**Status:** Done

**Purpose:** Close pre-existing runtime safety gaps before normal ROS hardware tracking.

**Scope:**

- Make watchdog timeout perform latched, bounded `all_off()` rather than publishing state only.
- Handle callback-time `ServoSafetyError`/`ServoWriteError` with deterministic disarm and observable fault state.
- Verify that successful target batches do not trigger redundant off writes and that timeout cleanup is not repeated every timer tick.
- Add fake-backend controller tests before any ROS hardware launch.

**Non-goals:** No gait, autonomous movement, or integrated walking test.

**Acceptance checks:**

- [x] Timeout calls `all_off()` once and publishes `timeout_disarmed` once.
- [x] Repeated watchdog ticks produce no backend writes or duplicate state publications.
- [x] A valid post-timeout target writes first and clears the timeout latch only on success.
- [x] Invalid targets never clear timeout or fault latches.
- [x] Callback-time `ServoSafetyError`/`ServoWriteError` enters terminal fault disarm and attempts bounded cleanup.
- [x] Cleanup failure is logged separately and does not cause retry loops.
- [x] Later valid/invalid targets and watchdog ticks make zero hardware calls after fault.
- [x] Robot and simulation suites pass (`73` and `3`).
- [x] Rail-off real-PCA method harness produces exactly one four-channel FULL_OFF pass across three watchdog calls.
- [x] Real rclpy executor publishes exactly one `timeout_disarmed` state with zero targets and zero motion writes.
- [x] Final PCA9685 map is `67/67` clean at `0x20/0x04/0x79`, with 16/16 channels FULL_OFF.

**Evidence:** `diagnostics/runtime-disarm/20260823T193007Z/README.md`.

**Result:** Timeout now performs a latched hardware disarm rather than status-only publication. Callback write failures enter observable terminal fault disarm. Both method-level and real-rclpy rail-off tests passed with no targets or motion writes; external servo rail remained off.

### DG-021 — Supervised per-channel servo calibration

**Status:** Done — standalone response characterized; mechanical mapping deferred until body assembly

**Purpose:** Establish the physical channel map, neutral response, direction, and conservative pulse observations for PCA9685 channels 0–3 before any coordinated stance.

**Scope:**

- Add or adapt a checked-in utility for exactly one selected channel and one selected pulse per invocation.
- Require an explicit motion flag and reject ambiguous/multi-channel calibration requests.
- Prepare and verify the PCA9685 through the DG-019 backend before output.
- Hold each authorized pulse for at most 0.5 seconds, then immediately command FULL_OFF in `finally` and verify readback.
- Capture software evidence separately from SKK's observed servo, direction, displacement, sound, and power behavior.
- Begin at 1500 µs neutral; consider only separately authorized ±100 µs samples after neutral observation.
- Record results without changing production calibration until the mapping is physically established.

**Non-goals:** No sweeps, endpoint discovery, simultaneous servos, linkage-loaded movement, stance, gait, or walking.

**Acceptance checks:**

- [x] Closed gate opens no hardware transport and issues no writes.
- [x] Tests prove one channel/one pulse, duration bound, preparation requirement, and cleanup on success/failure.
- [x] Rail-off preflight is 67/67 clean at 50 Hz with all channels FULL_OFF.
- [x] Each completed powered sample has separate SKK confirmation of restraint/unloaded state, observed component, and cutoff access.
- [x] Each completed sample ends FULL_OFF with a clean independent register map.
- [x] Standalone PCA channel/servo identity and raw observed directions are documented for channels 0–3; mechanical leg/joint mapping is explicitly deferred until body assembly.
- [x] Production `robot.yaml` remains unchanged; no assembled-robot calibration values are claimed.

**Result:** All four standalone servos responded within 1400–1600 µs across 12 separately authorized, 0.5-second single-channel samples. Every sample completed with verified FULL_OFF and a clean 67/67 map. External `V+` is off. Body-dependent mapping, horn neutral, ROS direction, and mechanical limits remain deferred.

**Evidence root:** `diagnostics/servo-calibration/20260823T194457Z/`.

**Current authorization:** All channel 0–3 samples are complete. External `V+` is off. No further powered servo work is authorized before body assembly and a new mechanical-calibration gate.

**Progress:** Standalone channels 0–3 respond within the conservative range; raw directions and uncertainty are documented. The robot body is not yet printed, so leg mapping, horn neutral, mechanical limits, and ROS-axis direction are deferred. Production `robot.yaml` is unchanged.

### DG-022 — IMX708 NoIR pre-body camera validation

**Status:** Done — hardware capture path healthy; ROS backend remains unimplemented

**Purpose:** Verify the installed camera beyond enumeration before body fabrication.

**Scope:**

- Confirm non-root IMX708 NoIR enumeration and RP1 CFE/PiSP media topology.
- Capture one bounded 2304×1296 still with metadata.
- Capture and fully decode one bounded 10-second 1536×864 H.264 stream.
- Inspect actual frames for exposure, focus, obstruction, corruption, and obvious CSI/ribbon faults.
- Preserve kernel camera evidence and distinguish hardware health from ROS integration status.

**Acceptance checks:**

- [x] `rpicam-hello` enumerates `imx708_noir [4608x2592 10-bit RGGB]` without sudo.
- [x] Still capture produces a valid 2304×1296 JPEG with matching remote/local SHA-256.
- [x] Metadata reports completed autofocus and plausible exposure/sensor values.
- [x] Ten-second H.264 capture produces 289 decodable 1536×864 frames with matching hashes.
- [x] Full-stream FFmpeg decode returns zero with no decode errors.
- [x] Visual inspection finds a coherent scene and no tearing, band corruption, dead region, or obvious ribbon fault.
- [x] Kernel camera log shows sensor binding and capture link activity with zero critical camera-error matches.
- [x] Servo `V+` remains off and no actuator output occurs.

**Evidence:** `diagnostics/camera-validation/20260823T201714Z/README.md`.

**Result:** Camera hardware, non-root access, CSI/RP1/PiSP pipeline, autofocus, still capture, and bounded streaming are healthy. The loose camera is rotated and mostly obstructed by nearby fabric; low indoor light causes high gain and softness. `camera_node.py` remains a placeholder and does not publish frames, so ROS integration is a separate future card.

## Review

_None._

## Done

_None._
