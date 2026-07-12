"""Validate leg targets; hardware output is intentionally not implemented yet."""

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String

from . import LEG_NAMES


class ServoController(Node):
    def __init__(self):
        super().__init__("servo_controller")
        self.declare_parameter("use_mock_hardware", True)
        self.declare_parameter("update_timeout_s", 0.25)
        self.declare_parameter("channels", [0, 1, 2, 3])
        self.declare_parameter("neutral_pulse_us", [1500, 1500, 1500, 1500])
        self.declare_parameter("min_angle_rad", [-0.25] * 4)
        self.declare_parameter("max_angle_rad", [0.25] * 4)
        self.declare_parameter("direction", [1, -1, 1, -1])
        self.last_target = self.get_clock().now()
        self.state = self.create_publisher(String, "/dinergate/servo_state", 10)
        self.create_subscription(JointState, "/dinergate/leg_targets", self.on_targets, 10)
        self.create_timer(0.1, self.watchdog)
        if not self.get_parameter("use_mock_hardware").value:
            raise RuntimeError("Real PCA9685 output is not implemented; keep use_mock_hardware=true")
        self.publish_state("disarmed_mock")

    def publish_state(self, value):
        message = String()
        message.data = value
        self.state.publish(message)

    def on_targets(self, message):
        if tuple(message.name) != LEG_NAMES or len(message.position) != 4:
            self.get_logger().error("Rejected target: expected four ordered Dinergate leg joints")
            return
        minimum = self.get_parameter("min_angle_rad").value
        maximum = self.get_parameter("max_angle_rad").value
        if any(not math.isfinite(value) for value in message.position):
            self.get_logger().error("Rejected non-finite target")
            return
        if any(value < low or value > high for value, low, high in zip(message.position, minimum, maximum)):
            self.get_logger().error("Rejected out-of-range target")
            return
        self.last_target = self.get_clock().now()
        self.publish_state("tracking_mock")

    def watchdog(self):
        age = (self.get_clock().now() - self.last_target).nanoseconds / 1e9
        if age > float(self.get_parameter("update_timeout_s").value):
            self.publish_state("timeout_disarmed")


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(ServoController())
    rclpy.shutdown()
