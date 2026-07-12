# Roadmap

## Milestone 0 — requirements and feasibility

- Freeze initial operating surface, payload, speed, runtime, and size targets.
- Prove the one-servo leg or approve a degrees-of-freedom change.
- Complete measured power and mass budgets.

## Milestone 1 — electronics bench

- Pi 5, cooling, camera, Sense HAT, PCA9685 logic, battery monitor.
- Protected dual power rails and hardware servo cutoff.
- Hardware-mocked ROS 2 stack.

## Milestone 2 — leg module

- Parametric linkage CAD and replaceable foot.
- Torque, current, endurance, and thermal data.
- Calibration fixture and procedure.

## Milestone 3 — open-frame quadruped

- Stable stand and tethered gait.
- Local command watchdog, tilt limits, E-stop, diagnostics.
- Performance and failure-injection test records.

## Milestone 4 — enclosed V1

- Dinergate-inspired, IP-conscious industrial shell.
- Eye camera, top Sense HAT window, cooling and service access.
- Camera streaming and authenticated Hermes goal interface.

## Milestone 5 — autonomy and docking preparation

- Local obstacle sensing appropriate to operating environment.
- Localization confidence and safe return policy.
- Dock fiducial/mechanical alignment experiments; charging remains gated by electrical safety design.

## V2 candidates

Evaluate only after V1 evidence identifies a need: two or more DOF per leg, smart servos/CAN, stereo/depth camera, LiDAR, microphone/speaker, AI accelerator, charging dock, wireless charging, and replaceable compute module.

## Architectural decisions still open

- Leg mechanism and actuator count
- Exact servo and rail voltage
- Battery capacity and runtime target
- Battery/current monitor
- Hermes transport and authentication
- Obstacle sensor needed for safe local navigation
- Dock localization and charging method
- ROS 2 distribution and base OS image
