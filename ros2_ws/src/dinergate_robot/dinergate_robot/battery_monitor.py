"""Publish a mock battery reading until a real protected sensor is selected."""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import BatteryState
from std_msgs.msg import String


class BatteryMonitor(Node):
    def __init__(self):
        super().__init__("battery_monitor")
        self.declare_parameter("use_mock_hardware", True)
        self.declare_parameter("mock_voltage", 7.6)
        self.declare_parameter("warning_voltage", 7.2)
        self.declare_parameter("critical_voltage", 6.8)
        self.publisher = self.create_publisher(BatteryState, "/dinergate/battery", 10)
        self.alert = self.create_publisher(String, "/dinergate/battery_alert", 10)
        if not self.get_parameter("use_mock_hardware").value:
            raise RuntimeError("A real battery-monitor backend has not been implemented")
        self.create_timer(1.0, self.publish_mock)

    def publish_mock(self):
        voltage = float(self.get_parameter("mock_voltage").value)
        message = BatteryState()
        message.header.stamp = self.get_clock().now().to_msg()
        message.voltage = voltage
        message.present = True
        message.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_DISCHARGING
        self.publisher.publish(message)
        level = "critical" if voltage <= float(self.get_parameter("critical_voltage").value) else "warning" if voltage <= float(self.get_parameter("warning_voltage").value) else "normal"
        alert = String()
        alert.data = "mock_" + level
        self.alert.publish(alert)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(BatteryMonitor())
    rclpy.shutdown()
