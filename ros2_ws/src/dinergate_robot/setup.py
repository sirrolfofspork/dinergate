from glob import glob
from setuptools import find_packages, setup


package_name = "dinergate_robot"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools", "smbus2"],
    zip_safe=True,
    maintainer="Dinergate maintainers",
    maintainer_email="maintainer@example.invalid",
    description="Hardware-safe ROS 2 foundation for Dinergate V1.",
    license="LicenseRef-Proprietary",
    entry_points={
        "console_scripts": [
            "battery_monitor = dinergate_robot.battery_monitor:main",
            "camera_node = dinergate_robot.camera_node:main",
            "diagnostics = dinergate_robot.diagnostics:main",
            "expression_controller = dinergate_robot.expression_controller:main",
            "gait_controller = dinergate_robot.gait_controller:main",
            "hermes_client = dinergate_robot.hermes_client:main",
            "imu_node = dinergate_robot.imu_node:main",
            "navigation = dinergate_robot.navigation:main",
            "servo_controller = dinergate_robot.servo_controller:main",
            "servo_bench_test = dinergate_robot.servo_bench_test:main",
        ]
    },
)
