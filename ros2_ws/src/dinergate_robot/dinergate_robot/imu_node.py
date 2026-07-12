"""Publish a clearly marked stationary mock IMU sample."""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu


class ImuNode(Node):
    def __init__(self):
        super().__init__("imu_node")
        self.declare_parameter("use_mock_hardware", True)
        if not self.get_parameter("use_mock_hardware").value:
            raise RuntimeError("The Sense HAT IMU backend has not been implemented")
        self.publisher = self.create_publisher(Imu, "/dinergate/imu", 10)
        self.create_timer(0.02, self.publish_mock)

    def publish_mock(self):
        message = Imu()
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = "imu_link"
        message.orientation.w = 1.0
        message.linear_acceleration.z = 9.80665
        # -1 marks covariance unknown; consumers must not treat this as calibrated data.
        message.orientation_covariance[0] = -1.0
        message.angular_velocity_covariance[0] = -1.0
        message.linear_acceleration_covariance[0] = -1.0
        self.publisher.publish(message)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(ImuNode())
    rclpy.shutdown()
