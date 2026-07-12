"""Allowlist expressions before a future Sense HAT renderer is added."""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class ExpressionController(Node):
    def __init__(self):
        super().__init__("expression_controller")
        self.declare_parameter("use_mock_hardware", True)
        self.declare_parameter("brightness", 0.20)
        self.declare_parameter("allowed_expressions", ["boot", "idle", "thinking", "alert", "offline"])
        self.state = self.create_publisher(String, "/dinergate/expression_state", 10)
        self.create_subscription(String, "/dinergate/expression", self.on_expression, 10)

    def on_expression(self, message):
        allowed = self.get_parameter("allowed_expressions").value
        state = String()
        if message.data not in allowed:
            self.get_logger().warning("Rejected expression outside allowlist: %s" % message.data)
            state.data = "rejected"
        else:
            state.data = "mock:" + message.data
        self.state.publish(state)


def main(args=None):
    rclpy.init(args=args)
    rclpy.spin(ExpressionController())
    rclpy.shutdown()
