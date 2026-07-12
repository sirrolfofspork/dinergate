# Prototype assembly plan

Assembly is staged so each subsystem is independently testable and failures are easy to isolate.

## Phase 0 — paper design

1. Select a candidate leg mechanism and calculate expected per-leg static/dynamic load.
2. Select one servo candidate from torque and speed requirements; obtain its real current data.
3. Complete the power budget and connector/wire/fuse selection.
4. Model real component envelopes, connectors, cable bend radii, cooling, and leg sweep.
5. Review the hazard log and acceptance tests.

## Phase 1 — power board on the bench

1. Do not connect the Pi, HATs, or servos.
2. Build fused battery input, disconnect, Pi regulator, servo regulator, common ground, and test points.
3. Use a current-limited bench supply in place of the LiPo for first energization.
4. Verify polarity and no-load voltage at every connector.
5. Load-test each rail independently and record voltage sag, ripple, and temperature.
6. Prove the servo cutoff removes servo power while leaving the Pi rail alive.

## Phase 2 — compute and sensors

1. Install the Pi 5 active cooler and storage.
2. Power only the Pi rail; boot and confirm undervoltage is absent under stress.
3. Connect PCA9685 logic with servo `V+` still disabled.
4. Connect the Sense HAT, scan I²C, and record addresses.
5. Connect the camera and test sustained streaming.
6. Run a closed-volume thermal test approximating the planned shell.

## Phase 3 — one servo and one leg

1. Secure the servo to a test fixture with no horn installed.
2. Determine neutral and safe pulse limits at low current.
3. Install horn/linkage with the servo rail disabled.
4. Exercise slowly inside conservative limits and inspect for binding.
5. Add representative load; measure peak/average current and case temperature.
6. Iterate geometry until the [single-leg criteria](mechanical.md#single-leg-test-rig-acceptance-criteria) pass.

## Phase 4 — open quadruped frame

1. Build a rigid open frame with accessible electronics; do not install cosmetic shell panels.
2. Install four identical leg cartridges and label channels FL/FR/RL/RR.
3. Confirm direction and limits one servo at a time while the body is suspended.
4. Calibrate neutral contact position and phase offsets.
5. Test standing on a tether/gantry, then low-speed gait on a clear floor.
6. Validate command timeout, E-stop, low battery, sensor failure, and reboot behavior.

## Phase 5 — enclosure and identity

1. Freeze mounting datums from the working open frame.
2. Add the front camera cassette and verify the eye aperture does not vignette.
3. Add top Sense HAT diffuser/window and confirm status readability.
4. Install non-structural matte-charcoal panels, deep-crimson accents, and the small white butterfly emblem.
5. Repeat RF, camera, IMU vibration, thermal, E-stop, and walking tests with all panels fitted.

## Service rules

- Disconnect the battery before changing wiring or linkage.
- Treat a connected LiPo as live even when software says outputs are disabled.
- Record the installed part/revision and calibration after every replacement.
- Never troubleshoot inside the leg sweep with servo power enabled.
