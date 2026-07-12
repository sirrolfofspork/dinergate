"""Small hardware-independent contract tests."""

import ast
from pathlib import Path


def test_all_python_files_parse():
    package_root = Path(__file__).parents[1]
    for path in package_root.rglob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_robot_config_exists():
    assert (Path(__file__).parents[1] / "config" / "robot.yaml").is_file()
