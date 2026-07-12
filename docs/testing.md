# Verification plan

Every requirement should eventually have a repeatable test record with hardware revision, software commit, calibration ID, operator, date, measurements, and pass/fail result.

## Software tests

- Python syntax and style checks run without robot hardware.
- Nodes launch in `use_mock_hardware:=true` mode.
- Invalid leg arrays, NaN values, stale timestamps, and out-of-range angles are rejected.
- Servo output stays disabled until explicitly armed.
- Command lease expiry generates a controlled stop.
- Hermes reconnect uses bounded exponential backoff.
- Diagnostics reports missing/stale IMU, battery, camera, and actuator data.

## Electrical tests

- Polarity/continuity inspection before power.
- Pi and servo rails meet voltage/ripple limits at no load and worst measured load.
- No Pi undervoltage/reset during synchronized servo transients.
- Main fuse and servo cutoff behavior are verified safely.
- Harness and regulators remain within temperature/current ratings.
- Battery warning/inhibit/shutdown thresholds behave under realistic sag.

## Mechanical tests

- Leg range has clearance plus margin through all commanded poses.
- Static proof load passes at 2× expected per-leg static load.
- Fasteners and inserts survive repeated service cycles.
- Fifteen-minute gait test shows no progressive loosening or unsafe heating.
- Shell installation does not obstruct cooling, radio, camera, or E-stop.

## Failure injection matrix

| Injection | Expected response |
|---|---|
| Hermes network cable/Wi-Fi removed | Finish bounded step, stop safely, reconnect attempts |
| Motion messages stop | Command timeout, controlled stop |
| IMU becomes stale | Reduce/inhibit motion; report degraded state |
| Camera fails | Walking safety unchanged; report fault |
| Battery crosses warning | Warn and restrict discretionary behavior |
| Battery crosses critical | Stop motion and perform controlled Pi shutdown if safe |
| One servo feedback/current anomaly (future sensing) | Stop gait; remove servo power if needed |
| ROS node crashes | Supervisor detects loss and enters safe state |
| Pi reboots | Servo rail remains off through boot |
| E-stop pressed | Servo power removed independently of software |

## V1 release criteria

- Demonstrates repeatable stable standing and walking on the target surface.
- Completes at least 30 minutes of representative operation without brownout or unsafe heat (runtime target to be revised from measurements).
- Streams camera while control stack remains responsive.
- Passes every applicable failure-injection test.
- Network loss cannot create indefinite motion.
- Assembly, wiring, calibration, and recovery are reproducible by another builder.
