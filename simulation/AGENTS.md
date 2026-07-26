# AGENTS.md — Dinergate Coding Instructions

## Mission

Build a reproducible digital twin for Dinergate V0 that shares control contracts with the physical Raspberry Pi 5 fast brain.

## Authority boundary

- Raspberry Pi 5 = **fast brain**.
- Hermes = **slow brain**.
- Hermes supplies bounded goals and plans.
- The Pi owns gait timing, actuator output, state estimation, local perception, watchdogs, command expiry, collision response, tilt limits, and emergency behavior.
- Hermes never commands raw PWM or bypasses local safety.
- GrowBot is inspiration only.
- `sirrolfofspork/dinergate` is authoritative.

## Engineering rules

1. Keep simulation and hardware behind adapters.
2. Use the same gait controller to produce desired joint states for both adapters.
3. Store dimensions, masses, limits, and gait parameters in configuration files.
4. Use SI units internally and `+X` forward, `+Y` left, `+Z` up.
5. Begin with simple collision geometry, not cosmetic meshes.
6. Never claim physical validity without measurements or bench tests.
7. Do not add or enable real actuator output during simulation work.
8. Add tests with every behavior change.
9. Emit CSV or JSON telemetry for experiments.
10. Surface uncertain engineering decisions instead of silently inventing them.

## Sprint 0 definition of done

- Configuration validates.
- A four-joint URDF blockout is generated.
- Four gait patterns generate bounded trajectories.
- Telemetry includes time, joint, phase, target position, and target velocity.
- Tests pass without ROS or Gazebo installed.
- Gazebo and ROS are adapters layered on top of the dependency-light core.
