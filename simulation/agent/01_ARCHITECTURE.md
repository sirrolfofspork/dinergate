# Digital Twin Architecture

```text
Hermes slow brain
  goals, plans, conversation, long-term reasoning
                 |
                 v
Pi 5 fast-brain software
  validation, state machine, gait, local safety, sensing
                 |
          desired joint states
                 |
        +--------+--------+
        |                 |
        v                 v
simulation adapter   PCA9685 adapter
virtual joints       physical servos
```

Hermes sends semantic or bounded motion goals. Local software accepts, rejects, clips, expires, or stops them based on robot state.

Preserve these existing ROS-facing concepts:

- `/dinergate/cmd_vel_safe`
- `/dinergate/leg_targets`
- `/dinergate/imu`
- `/dinergate/battery`
- `/dinergate/hermes/connected`
- `/dinergate/system_state`
- `/dinergate/expression`

Sprint 0 can generate equivalent data and telemetry without ROS. A later adapter should connect the core to the existing workspace.
