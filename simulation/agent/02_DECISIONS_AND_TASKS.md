# Decisions and Sprint 0 Tasks

## Locked decisions

- Pi 5 = fast brain; Hermes = slow brain.
- Dinergate repository = source of truth.
- GrowBot = reference only.
- Coordinate frame: `+X` forward, `+Y` left, `+Z` up.
- SI units in code and robot descriptions.
- Stable joints:
  - `front_left_hip_joint`
  - `front_right_hip_joint`
  - `rear_left_hip_joint`
  - `rear_right_hip_joint`
- Cosmetic meshes and physical actuator output are out of scope.

## Workstreams

1. Validate dimensions, joint limits, masses, and gait configuration.
2. Generate a torso, four rigid legs, four revolute joints, camera frame, and IMU frame.
3. Generate deterministic trajectories for diagonal pairs, alternating sides, front/rear pairs, and four-phase crawl.
4. Log telemetry and enforce joint limits.
5. Add Gazebo only after the dependency-light model and tests work.
6. Later add parameter sweeps for amplitude, frequency, friction, mass, and phase.

## Questions to surface

- Exact Pi/HAT stack and cooler envelope
- MG90S shaft and mounting-tab geometry
- Battery dimensions and mass
- Hip-axis orientation and neutral horn positions
- Physical leg geometry
- Selected ROS 2 and Gazebo pairing
