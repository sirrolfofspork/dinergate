# Dinergate ROS 2 workspace

This workspace is a hardware-safe skeleton: it defines node boundaries, configuration, launch wiring, timeouts, and mock behavior. It does **not** drive a PCA9685 yet. Real actuator output stays intentionally unimplemented until servo limits and the hardware cutoff have been bench-validated.

## Prerequisites

- A supported ROS 2 installation with Python tooling
- `colcon-common-extensions`
- ROS packages used in `package.xml`

Choose and pin the ROS 2 distribution when the Raspberry Pi OS/Ubuntu image is selected. Avoid mixing system Python packages with ad-hoc `pip` installs on the robot.

## Build

```bash
cd ros2_ws
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

## Safe mock launch

```bash
ros2 launch dinergate_robot robot.launch.py use_mock_hardware:=true
```

Then publish a low-speed local command:

```bash
ros2 topic pub --once /dinergate/cmd_vel_safe geometry_msgs/msg/Twist \
  "{linear: {x: 0.05}, angular: {z: 0.0}}"
```

The gait node publishes four `JointState` targets. The servo node validates and logs them but never touches hardware in mock mode.

## Before real hardware support

1. Add a dedicated safety-supervisor node and explicit arm/disarm service.
2. Implement a PCA9685 backend with output-enable control and startup-safe behavior.
3. Move custom commands/status into a `dinergate_interfaces` package.
4. Add unit/integration tests and a hardware-in-loop test profile.
5. Implement a real battery sensor and Pi shutdown coordinator.
6. Select an authenticated Hermes transport; the current client is only a local state-machine stub.
