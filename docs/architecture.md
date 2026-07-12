# System architecture

## Responsibility boundary

The most important interface in Dinergate is not a network protocol; it is the ownership boundary between cognition and safety.

| Capability | Long Brain: Hermes | Fast Brain: robot |
|---|---:|---:|
| Identity, personality, long-term memory | Owner | No |
| Conversation and task planning | Owner | Executes bounded commands |
| Gait timing and servo output | No | Owner |
| Balance, collision response, watchdogs | No | Owner |
| Camera capture | Consumes | Owner |
| Network reconnect | Responds | Owner |
| Emergency stop and power protection | Cannot override | Owner |

Hermes sends goals, never raw servo positions. The robot validates every goal against local state, speed limits, battery state, command expiry, and safety policy.

## ROS 2 node map

```mermaid
flowchart LR
    H["Hermes server"] <-->|"authenticated, versioned protocol"| HC["hermes_client"]
    HC -->|"bounded motion goals"| NAV["navigation"]
    NAV --> GAIT["gait_controller"]
    GAIT -->|"desired leg phase/angle"| SERVO["servo_controller"]
    SERVO --> HW["PCA9685 + servos"]
    CAM["camera_node"] --> HC
    IMU["imu_node"] --> GAIT
    IMU --> NAV
    BATT["battery_monitor"] --> SAFETY["local safety supervisor"]
    IMU --> SAFETY
    HC --> SAFETY
    SAFETY -->|"stop / sit / inhibit"| GAIT
    DIAG["diagnostics"] --> HC
    EXPR["expression_controller"] --> LED["Sense HAT LEDs"]
```

The initial code skeleton combines the safety-supervisor behavior with the gait and Hermes-client stubs until their contracts stabilize. It must become a dedicated node before powered walking.

## Topic contract (initial)

| Topic | Type | Publisher | Consumer | Meaning |
|---|---|---|---|---|
| `/dinergate/cmd_vel_safe` | `geometry_msgs/Twist` | navigation | gait | Locally approved velocity |
| `/dinergate/leg_targets` | `sensor_msgs/JointState` | gait | servo | Four commanded leg angles |
| `/dinergate/imu` | `sensor_msgs/Imu` | imu | gait/navigation | Body motion estimate |
| `/dinergate/battery` | `sensor_msgs/BatteryState` | battery | safety/diagnostics | Pack state |
| `/dinergate/hermes/connected` | `std_msgs/Bool` | Hermes client | local nodes | Link health only |
| `/dinergate/system_state` | `std_msgs/String` | diagnostics | Hermes/UI | Human-readable prototype status |
| `/dinergate/expression` | `std_msgs/String` | Hermes/local | expression | Whitelisted expression name |

Interfaces should later move to a separate `dinergate_interfaces` package with typed actions for motion goals and docking.

## Operating states

`BOOT -> SELF_TEST -> SAFE_IDLE -> STANDING -> WALKING`

Any active state may transition to `DEGRADED`, `LOW_BATTERY`, or `ESTOP`. Recovery from `ESTOP` requires a local, deliberate reset. Network loss transitions Hermes control to `DEGRADED`; it does not disable local control.

## Network-loss policy

The original aspiration to “continue walking” is bounded for safety:

1. Finish only the currently committed gait step or short motion segment.
2. Decelerate to a stable stop when the command lease expires.
3. Maintain balance/stance and obstacle avoidance locally.
4. Return to dock only if localization and docking are independently trustworthy.
5. Otherwise enter safe idle and retry the connection with backoff.

This prevents a stale remote command from driving the robot indefinitely.

## Hermes protocol requirements

- Mutual authentication and encrypted transport.
- Protocol version in every session.
- Monotonic command ID, timestamp, expiry, and acknowledgement.
- Idempotent goals where possible.
- Heartbeat independent of task traffic.
- Robot publishes capability and health descriptions on connection.
- Hermes cannot disable current, temperature, tilt, collision, or E-stop limits.

The transport (ROS bridge, MQTT, WebSocket, or gRPC) remains an architectural decision. Do not expose the local ROS domain directly to the internet.
