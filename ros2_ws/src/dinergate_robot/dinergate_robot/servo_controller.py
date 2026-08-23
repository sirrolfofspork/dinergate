"""Validate leg targets and route servo output through explicit safety gates."""

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String

from . import LEG_NAMES
from .servo_backend import (
    PreparationState,
    ServoBackendConfig,
    ServoSafetyError,
    ServoWriteError,
    build_servo_backend,
)


class ServoController(Node):
    def __init__(self):
        super().__init__("servo_controller")
        self.declare_parameter("use_mock_hardware", True)
        self.declare_parameter("enable_servo_output", False)
        self.declare_parameter("update_timeout_s", 0.25)
        self.declare_parameter("channels", [0, 1, 2, 3])
        self.declare_parameter("neutral_pulse_us", [1500, 1500, 1500, 1500])
        self.declare_parameter("min_angle_rad", [-0.25] * 4)
        self.declare_parameter("max_angle_rad", [0.25] * 4)
        self.declare_parameter("direction", [1, -1, 1, -1])
        self.declare_parameter("pca9685_address", 0x40)
        self.declare_parameter("pwm_frequency_hz", 50)
        self.declare_parameter("i2c_bus", 1)
        self.declare_parameter("write_retries", 3)
        self.declare_parameter("retry_delay_s", 0.05)
        self.last_target = self.get_clock().now()
        self._timeout_disarmed = False
        self._fault_disarmed = False
        self.state = self.create_publisher(String, "/dinergate/servo_state", 10)
        self.backend = self._build_backend()
        self.create_subscription(JointState, "/dinergate/leg_targets", self.on_targets, 10)
        self.create_timer(0.1, self.watchdog)
        self.publish_state("armed_hardware" if self.hardware_output_enabled else "disarmed_mock")

    @property
    def hardware_output_enabled(self):
        return (not self.get_parameter("use_mock_hardware").value) and bool(
            self.get_parameter("enable_servo_output").value
        )

    def _log_preparation_state(self, preparation: PreparationState) -> None:
        self.get_logger().info(
            "PCA9685 prepared "
            f"requested_frequency_hz={preparation.requested_frequency_hz} "
            f"prescale=0x{preparation.prescale:02x} "
            f"effective_frequency_hz={preparation.effective_frequency_hz:.6f} "
            f"controls_written={preparation.controls_written} "
            f"already_ready={preparation.already_ready}"
        )

    def _deinit_backend_after_preparation_failure(self, backend) -> None:
        try:
            backend.deinit()
        except Exception as cleanup_exc:
            self.get_logger().error(
                "Backend cleanup after preparation failure also failed: "
                f"{type(cleanup_exc).__name__}: {cleanup_exc}"
            )

    def _build_backend(self):
        config = ServoBackendConfig(
            use_mock_hardware=bool(self.get_parameter("use_mock_hardware").value),
            enable_servo_output=bool(self.get_parameter("enable_servo_output").value),
            channels=list(self.get_parameter("channels").value),
            neutral_pulse_us=list(self.get_parameter("neutral_pulse_us").value),
            min_angle_rad=list(self.get_parameter("min_angle_rad").value),
            max_angle_rad=list(self.get_parameter("max_angle_rad").value),
            direction=list(self.get_parameter("direction").value),
            pca9685_address=int(self.get_parameter("pca9685_address").value),
            pwm_frequency_hz=int(self.get_parameter("pwm_frequency_hz").value),
            i2c_bus=int(self.get_parameter("i2c_bus").value),
            write_retries=int(self.get_parameter("write_retries").value),
            retry_delay_s=float(self.get_parameter("retry_delay_s").value),
        )
        try:
            backend = build_servo_backend(config)
        except ServoSafetyError:
            self.get_logger().fatal(
                "Refusing real servo output: set use_mock_hardware=true or explicitly set "
                "enable_servo_output=true after completing the bench safety checklist"
            )
            raise
        if self.hardware_output_enabled:
            try:
                preparation = backend.prepare_for_output()
            except ServoSafetyError as exc:
                self.get_logger().error(f"PCA9685 preparation refused: {exc}")
                self._deinit_backend_after_preparation_failure(backend)
                raise
            except ServoWriteError as exc:
                self.get_logger().error(f"PCA9685 preparation I/O failed: {exc}")
                self._deinit_backend_after_preparation_failure(backend)
                raise
            except Exception as exc:
                self.get_logger().error(
                    "PCA9685 preparation failed unexpectedly: "
                    f"{type(exc).__name__}: {exc}"
                )
                self._deinit_backend_after_preparation_failure(backend)
                raise
            self._log_preparation_state(preparation)
        return backend

    def publish_state(self, value):
        message = String()
        message.data = value
        self.state.publish(message)

    def _target_is_valid(self, message) -> bool:
        if tuple(message.name) != LEG_NAMES or len(message.position) != 4:
            self.get_logger().error("Rejected target: expected four ordered Dinergate leg joints")
            return False
        minimum = self.get_parameter("min_angle_rad").value
        maximum = self.get_parameter("max_angle_rad").value
        if any(not math.isfinite(value) for value in message.position):
            self.get_logger().error("Rejected non-finite target")
            return False
        if any(value < low or value > high for value, low, high in zip(message.position, minimum, maximum)):
            self.get_logger().error("Rejected out-of-range target")
            return False
        return True

    def _publish_tracking_state(self) -> None:
        self.publish_state("tracking_hardware" if self.hardware_output_enabled else "tracking_mock")

    def _enter_fault_disarmed(self, reason: Exception, *, context: str) -> None:
        if self._fault_disarmed:
            return
        self._fault_disarmed = True
        self.get_logger().error(f"{context}: {type(reason).__name__}: {reason}")
        try:
            self.backend.all_off()
        except Exception as cleanup_exc:
            self.get_logger().error(
                "Fault cleanup failed: "
                f"{type(cleanup_exc).__name__}: {cleanup_exc}"
            )
        self.publish_state("fault_disarmed")

    def on_targets(self, message):
        if self._fault_disarmed:
            if self._target_is_valid(message):
                self.get_logger().error("Rejected target: controller fault-disarmed")
            return
        if not self._target_is_valid(message):
            return
        try:
            self.backend.write_angles(message.position)
        except (ServoSafetyError, ServoWriteError) as exc:
            self._enter_fault_disarmed(exc, context="Servo write failed")
            return
        if self._timeout_disarmed:
            self._timeout_disarmed = False
        self.last_target = self.get_clock().now()
        self._publish_tracking_state()

    def watchdog(self):
        if self._fault_disarmed or self._timeout_disarmed:
            return
        age = (self.get_clock().now() - self.last_target).nanoseconds / 1e9
        if age <= float(self.get_parameter("update_timeout_s").value):
            return
        self._timeout_disarmed = True
        try:
            self.backend.all_off()
        except Exception as exc:
            self.get_logger().error(
                "Watchdog cleanup failed: "
                f"{type(exc).__name__}: {exc}"
            )
            self._fault_disarmed = True
            self.publish_state("fault_disarmed")
            return
        self.publish_state("timeout_disarmed")


def main(args=None):
    rclpy.init(args=args)
    node = ServoController()
    try:
        rclpy.spin(node)
    finally:
        node.backend.deinit()
        node.destroy_node()
        rclpy.shutdown()
