"""Convert safe velocity commands into a conservative four-leg phase pattern."""

import math

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import JointState

from . import LEG_NAMES


class GaitController(Node):
    def __init__(self):
        super().__init__("gait_controller")
        self.declare_parameter("update_rate_hz", 25.0)
        self.declare_parameter("command_timeout_s", 0.5)
        self.declare_parameter("max_linear_speed_mps", 0.10)
        self.declare_parameter("max_yaw_rate_rps", 0.50)
        self.declare_parameter("stride_amplitude_rad", 0.25)
        self.declare_parameter("gait_frequency_hz", 0.75)
        self.command = Twist()
        self.command_time = self.get_clock().now()
        self.phase = 0.0
        self.targets = self.create_publisher(JointState, "/dinergate/leg_targets", 10)
        self.create_subscription(Twist, "/dinergate/cmd_vel_safe", self.on_command, 10)
        rate = float(self.get_parameter("update_rate_hz").value)
        self.create_timer(1.0 / max(rate, 1.0), self.update)

    def on_command(self, message):
        self.command = message
        self.command_time = self.get_clock().now()

    def update(self):
        now = self.get_clock().now()
        age = (now - self.command_time).nanoseconds / 1e9
        timeout = float(self.get_parameter("command_timeout_s").value)
        linear_limit = float(self.get_parameter("max_linear_speed_mps").value)
        yaw_limit = float(self.get_parameter("max_yaw_rate_rps").value)
        linear = 0.0 if age > timeout else max(-linear_limit, min(linear_limit, self.command.linear.x))
        yaw = 0.0 if age > timeout else max(-yaw_limit, min(yaw_limit, self.command.angular.z))
        effort = max(abs(linear) / linear_limit, abs(yaw) / yaw_limit) if linear_limit and yaw_limit else 0.0
        frequency = float(self.get_parameter("gait_frequency_hz").value)
        rate = float(self.get_parameter("update_rate_hz").value)
        if effort > 0.01:
            self.phase = (self.phase + 2.0 * math.pi * frequency / rate) % (2.0 * math.pi)
        amplitude = float(self.get_parameter("stride_amplitude_rad").value) * effort
        # Diagonal phase pairing is only a test waveform, not a validated gait.
        phases = (0.0, math.pi, math.pi, 0.0)
        steering = max(-1.0, min(1.0, yaw / yaw_limit)) if yaw_limit else 0.0
        side_scale = (1.0 - steering, 1.0 + steering, 1.0 - steering, 1.0 + steering)
        message = JointState()
        message.header.stamp = now.to_msg()
        message.name = list(LEG_NAMES)
        message.position = [amplitude * scale * math.sin(self.phase + offset) for scale, offset in zip(side_scale, phases)]
        self.targets.publish(message)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(GaitController())
    rclpy.shutdown()
