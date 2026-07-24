"""Publish IMU samples from a mock backend or Dinergate's Sense HAT."""

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Imu

from dinergate_robot.sensor_backend import G_TO_MPS2, make_sensor_backend


def _euler_degrees_to_quaternion(roll_deg, pitch_deg, yaw_deg):
    """Convert roll/pitch/yaw degrees to a ROS-compatible quaternion."""

    roll = math.radians(roll_deg)
    pitch = math.radians(pitch_deg)
    yaw = math.radians(yaw_deg)

    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)

    return {
        "w": cr * cp * cy + sr * sp * sy,
        "x": sr * cp * cy - cr * sp * sy,
        "y": cr * sp * cy + sr * cp * sy,
        "z": cr * cp * sy - sr * sp * cy,
    }


class ImuNode(Node):
    def __init__(self):
        super().__init__("imu_node")
        self.declare_parameter("use_mock_hardware", True)
        self.declare_parameter("imu_publish_rate_hz", 50.0)

        use_mock_hardware = bool(self.get_parameter("use_mock_hardware").value)
        publish_rate_hz = float(self.get_parameter("imu_publish_rate_hz").value)
        if publish_rate_hz <= 0.0:
            raise ValueError("imu_publish_rate_hz must be positive")

        self.backend = make_sensor_backend(use_mock_hardware)
        self.publisher = self.create_publisher(Imu, "/dinergate/imu", 10)
        self.create_timer(1.0 / publish_rate_hz, self.publish_sample)
        mode = "mock" if use_mock_hardware else "sense_hat"
        self.get_logger().info(f"IMU backend selected: {mode}")

    def publish_sample(self):
        sample = self.backend.read()
        orientation = _euler_degrees_to_quaternion(
            sample.orientation_deg.roll,
            sample.orientation_deg.pitch,
            sample.orientation_deg.yaw,
        )

        message = Imu()
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = "imu_link"
        message.orientation.w = orientation["w"]
        message.orientation.x = orientation["x"]
        message.orientation.y = orientation["y"]
        message.orientation.z = orientation["z"]
        message.angular_velocity.x = sample.gyroscope_rad_s.x
        message.angular_velocity.y = sample.gyroscope_rad_s.y
        message.angular_velocity.z = sample.gyroscope_rad_s.z
        message.linear_acceleration.x = sample.accelerometer_g.x * G_TO_MPS2
        message.linear_acceleration.y = sample.accelerometer_g.y * G_TO_MPS2
        message.linear_acceleration.z = sample.accelerometer_g.z * G_TO_MPS2

        # -1 marks covariance unknown; consumers must not treat this as calibrated data.
        message.orientation_covariance[0] = -1.0
        message.angular_velocity_covariance[0] = -1.0
        message.linear_acceleration_covariance[0] = -1.0
        self.publisher.publish(message)

    def publish_mock(self):
        """Backward-compatible wrapper for older tests/docs."""

        self.publish_sample()


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(ImuNode())
    rclpy.shutdown()
