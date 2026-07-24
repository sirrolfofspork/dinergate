# Dinergate Kanban

## Backlog

- [ ] Select ROS 2 distribution and Raspberry Pi OS image after target baseline check.
- [ ] Create electronics power-bench card for dual-rail power, servo cutoff, and measurement records.
- [ ] Create single-leg linkage feasibility card after compute baseline and power bench are documented.

## Ready

### DG-001 — Validate Pi 5 compute baseline and mock ROS 2 stack on target hardware

**Status:** Ready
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

**Status:** Ready
**Owner:** SKK / Leva coordination
**Source:** Sense HAT/camera bring-up completed, 2026-07-24
**Target:** Dinergate Raspberry Pi 5 with servo HAT(s) physically installed, actuator rail treated as disconnected/off unless explicitly verified otherwise.

#### Objective

Prepare the servo subsystem for a later single-servo motion test by validating only the non-actuating control-plane prerequisites: power boundary, I2C identity, driver import/scaffold, and rollback procedure. This card must not move a servo.

#### Scope

- Photograph or verbally confirm current servo power wiring state before any software probe.
- SKK reported four servos are physically plugged into the servo HAT and confirmed connector orientation is correct: each servo's signal/V+/ground alignment matches the HAT header. Servo rail power state and PWM output remain gated until explicitly verified.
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

## In Progress

_None._

## Review

_None._

## Done

_None._
