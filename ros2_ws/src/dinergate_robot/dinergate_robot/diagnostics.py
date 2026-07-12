"""Minimal liveness summary for early integration."""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import BatteryState, Imu
from std_msgs.msg import String


class Diagnostics(Node):
    def __init__(self):
        super().__init__("diagnostics")
        self.last_seen = {}
        self.output = self.create_publisher(String, "/dinergate/system_state", 10)
        self.create_subscription(Imu, "/dinergate/imu", lambda _: self.mark("imu"), 10)
        self.create_subscription(BatteryState, "/dinergate/battery", lambda _: self.mark("battery"), 10)
        self.create_subscription(String, "/dinergate/servo_state", lambda _: self.mark("servo"), 10)
        self.create_timer(1.0, self.report)

    def mark(self, name):
        self.last_seen[name] = self.get_clock().now()

    def report(self):
        now = self.get_clock().now()
        states = []
        for name in ("imu", "battery", "servo"):
            age = None if name not in self.last_seen else (now - self.last_seen[name]).nanoseconds / 1e9
            states.append(name + "=" + ("missing" if age is None else "ok" if age < 2.0 else "stale"))
        message = String()
        message.data = "prototype_mock;" + ";".join(states)
        self.output.publish(message)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(Diagnostics())
    rclpy.shutdown()
