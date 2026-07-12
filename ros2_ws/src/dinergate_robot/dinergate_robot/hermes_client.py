"""Offline-by-default placeholder for the authenticated Hermes gateway."""

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String


class HermesClient(Node):
    def __init__(self):
        super().__init__("hermes_client")
        self.declare_parameter("endpoint", "wss://hermes.invalid/dinergate/v1")
        self.declare_parameter("heartbeat_timeout_s", 2.0)
        self.declare_parameter("reconnect_min_s", 1.0)
        self.declare_parameter("reconnect_max_s", 30.0)
        self.connected = self.create_publisher(Bool, "/dinergate/hermes/connected", 10)
        self.status = self.create_publisher(String, "/dinergate/hermes/status", 10)
        self.create_timer(1.0, self.publish_offline)
        self.get_logger().warning("Hermes transport is a stub; no network connection will be made")

    def publish_offline(self):
        connected = Bool()
        connected.data = False
        status = String()
        status.data = "offline_transport_not_configured"
        self.connected.publish(connected)
        self.status.publish(status)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(HermesClient())
    rclpy.shutdown()
