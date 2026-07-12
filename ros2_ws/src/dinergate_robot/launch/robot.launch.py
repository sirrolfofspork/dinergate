from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    config = os.path.join(
        get_package_share_directory("dinergate_robot"), "config", "robot.yaml"
    )
    mock = LaunchConfiguration("use_mock_hardware")
    node_names = (
        "battery_monitor",
        "camera_node",
        "diagnostics",
        "expression_controller",
        "gait_controller",
        "hermes_client",
        "imu_node",
        "navigation",
        "servo_controller",
    )
    nodes = [
        Node(
            package="dinergate_robot",
            executable=name,
            name=name,
            output="screen",
            parameters=[config, {"use_mock_hardware": mock}],
        )
        for name in node_names
    ]
    return LaunchDescription(
        [DeclareLaunchArgument("use_mock_hardware", default_value="true"), *nodes]
    )
