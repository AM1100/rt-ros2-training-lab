from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from pathlib import Path


def arg(name, value_type):
    return ParameterValue(LaunchConfiguration(name), value_type=value_type)


def generate_launch_description():
    default_config = str(Path(get_package_share_directory("ball_vision")) / "config/debug.yaml")
    args = {
        "video": "", "config": default_config,
        "paused": "false", "loop": "true", "fps": "30.0", "trace_dir": "",
        "subscription_depth": "10", "pending_policy": "inline", "simulated_delay_ms": "0",
        "valid_age_ms": "100.0", "snapshot_input": "false", "review": "false",
    }
    trace_dir = arg("trace_dir", str)
    return LaunchDescription([
        *[DeclareLaunchArgument(key, default_value=value) for key, value in args.items()],
        Node(package="ball_vision", executable="video_source", output="screen",
             parameters=[{"video": arg("video", str), "fps": arg("fps", float),
                          "paused": arg("paused", bool), "loop": arg("loop", bool),
                          "trace_dir": trace_dir}]),
        Node(package="ball_vision", executable="detector", output="screen",
             parameters=[LaunchConfiguration("config"), {
                 "subscription_depth": arg("subscription_depth", int),
                 "pending_policy": arg("pending_policy", str),
                 "simulated_delay_ms": arg("simulated_delay_ms", int),
                 "trace_dir": trace_dir,
             }]),
        Node(package="ball_vision", executable="preview", output="screen",
             parameters=[{"valid_age_ms": arg("valid_age_ms", float), "trace_dir": trace_dir,
                          "snapshot_input": arg("snapshot_input", bool)}]),
        Node(package="ball_vision", executable="review", output="screen",
             condition=IfCondition(LaunchConfiguration("review"))),
    ])
