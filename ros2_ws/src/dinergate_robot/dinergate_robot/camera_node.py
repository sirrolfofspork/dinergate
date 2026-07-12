"""Camera lifecycle placeholder; use the ROS-supported Pi camera stack later."""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class CameraNode(Node):
    def __init__(self):
        super().__init__("camera_node")
        self.declare_parameter("use_mock_hardware", True)
        self.status = self.create_publisher(String, "/dinergate/camera/status", 10)
        self.create_timer(1.0, self.publish_status)

    def publish_status(self):
        message = String()
        message.data = "mock_no_frames" if self.get_parameter("use_mock_hardware").value else "backend_not_configured"
        self.status.publish(message)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(CameraNode())
    rclpy.shutdown()
