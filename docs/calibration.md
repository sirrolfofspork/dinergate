# Bring-up and calibration

Calibration data lives in `ros2_ws/src/dinergate_robot/config/robot.yaml`. Production code should eventually store unit-specific calibration outside the source tree and attach a serial number and schema version.

## Servo calibration

Calibrate with the robot suspended and the servo regulator current-limited.

For each channel:

1. Remove the linkage; command the conservative neutral pulse.
2. Attach the horn at the documented mechanical neutral.
3. Move in small increments to find non-binding mechanical limits.
4. Set software minimum/maximum comfortably inside hard limits.
5. Verify direction so a positive joint command matches the ROS frame convention.
6. Reattach the leg and repeat under light load.
7. Record neutral pulse, range, direction, channel, and leg-module serial/revision.

Never discover endpoints by driving until stall.

## IMU calibration

1. Rigidly mount the Sense HAT and document its orientation relative to `base_link`.
2. With the robot stationary and level, estimate gyro bias over at least 30 seconds.
3. Perform the vendor-recommended magnetometer calibration away from high-current wiring.
4. Repeat with servo power active; quantify magnetic and vibration interference.
5. Validate axis signs by tilting one body axis at a time.
6. Store the transform and calibration metadata.

The Sense HAT IMU is useful for attitude and motion cues, but mounting vibration and internal magnetic fields can dominate measurements. Do not claim absolute heading until tested.

## Camera calibration

1. Confirm the eye bezel does not occlude the full selected field of view.
2. Lock focus behavior appropriate to the use case (autofocus or fixed position).
3. Calibrate intrinsics with a standard checkerboard at several poses.
4. Measure the camera transform relative to `base_link`.
5. Recalibrate after changing the camera cassette, bezel, or lens.

## Battery calibration

1. Compare monitor voltage against a trusted meter at full, mid, and low pack states.
2. Characterize voltage sag during worst-case leg motion.
3. Define warning, movement-inhibit, and shutdown thresholds from per-cell limits and measured sag.
4. Validate current integration against a known load if state-of-charge is estimated by coulomb counting.

## Gait calibration

Start at low voltage/current limits and with the chassis restrained.

1. Verify channel mapping and direction.
2. Establish a static support pose.
3. Tune one diagonal or sequential phase relationship at minimum speed.
4. Measure slip, body pitch/roll, current peaks, and foot clearance.
5. Increase speed/load only after temperatures stabilize.
6. Save a known-safe profile separately from experimental profiles.
