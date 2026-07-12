"""Local command lease and velocity limiting boundary."""

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


class Navigation(Node):
    def __init__(self):
        super().__init__("navigation")
        self.declare_parameter("max_linear_speed_mps", 0.10)
        self.declare_parameter("max_yaw_rate_rps", 0.50)
        self.declare_parameter("request_timeout_s", 0.5)
        self.output = self.create_publisher(Twist, "/dinergate/cmd_vel_safe", 10)
        self.create_subscription(Twist, "/dinergate/cmd_vel_request", self.on_request, 10)
        self.last_request = self.get_clock().now()
        self.create_timer(0.1, self.watchdog)

    def on_request(self, message):
        safe = Twist()
        linear = float(self.get_parameter("max_linear_speed_mps").value)
        yaw = float(self.get_parameter("max_yaw_rate_rps").value)
        safe.linear.x = max(-linear, min(linear, message.linear.x))
        safe.angular.z = max(-yaw, min(yaw, message.angular.z))
        self.last_request = self.get_clock().now()
        self.output.publish(safe)

    def watchdog(self):
        age = (self.get_clock().now() - self.last_request).nanoseconds / 1e9
        if age > float(self.get_parameter("request_timeout_s").value):
            self.output.publish(Twist())


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(Navigation())
    rclpy.shutdown()
