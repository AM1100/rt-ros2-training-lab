import math
from pathlib import Path

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
import yaml


def arg(name, value_type):
    return ParameterValue(LaunchConfiguration(name), value_type=value_type)


def detector_config(mode, filename):
    if mode not in ("debug", "competition"):
        raise ValueError("mode must be debug or competition")
    if not filename:
        if mode == "competition":
            raise ValueError("competition requires a config with explicit detector.minimum_fill")
        return []
    path = Path(filename).resolve(strict=True)
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError(f"{path}: expected a ROS parameter mapping")
    node_keys = [key for key in ("detector", "/detector") if key in document]
    if len(node_keys) != 1:
        raise ValueError(f"{path}: expected exactly one detector node section; found {list(document)}")
    section = document[node_keys[0]]
    parameters = section.get("ros__parameters") if isinstance(section, dict) else None
    if not isinstance(parameters, dict):
        raise ValueError(f"{path}: detector.ros__parameters must be a mapping")
    if "minimum_fill" in parameters:
        fill = parameters["minimum_fill"]
        if type(fill) is not float:
            raise ValueError(f"{path}: detector.minimum_fill must be a float, got {type(fill).__name__}")
        if not math.isfinite(fill) or not 0 <= fill <= 1:
            raise ValueError(f"{path}: detector.minimum_fill must be in [0, 1]")
    elif mode == "competition":
        raise ValueError(f"{path}: competition requires explicit detector.minimum_fill")
    return [str(path)]


def pipeline(context):
    def value(name):
        return LaunchConfiguration(name).perform(context)

    configs = detector_config(value("mode"), value("config"))
    kind = value("input")
    if kind not in ("video", "bag"):
        raise ValueError("input must be video or bag")
    filename = value(kind)
    if not filename:
        raise ValueError(f"provide {kind}:=PATH for input:={kind}")
    source = Path(filename).resolve(strict=True)
    is_video = kind == "video"
    trace_dir = arg("trace_dir", str)
    nodes = [
        Node(package="ball_vision", executable="detector", output="screen",
             parameters=[*configs, {
                 "subscription_depth": arg("subscription_depth", int),
                 "pending_policy": arg("pending_policy", str),
                 "simulated_delay_ms": arg("simulated_delay_ms", int),
                 "trace_dir": trace_dir,
             }]),
        Node(package="ball_vision", executable="preview", output="screen",
             parameters=[{"valid_age_ms": arg("valid_age_ms", float), "trace_dir": trace_dir,
                          "snapshot_input": arg("snapshot_input", bool),
                          "snapshot_dir": arg("snapshot_dir", str), "use_live_age": is_video}]),
        Node(package="ball_vision", executable="review", output="screen",
             condition=IfCondition(LaunchConfiguration("review"))),
    ]
    if is_video:
        nodes.append(Node(package="ball_vision", executable="video_source", output="screen",
                          parameters=[{"video": str(source), "fps": arg("fps", float),
                                       "paused": arg("paused", bool), "loop": arg("loop", bool),
                                       "trace_dir": trace_dir}]))
    else:
        command = ["ros2", "bag", "play", str(source), "--topics", "/camera/image_raw",
                   "--rate", value("bag_rate"), "--delay", "2.0"]
        nodes.append(ExecuteProcess(cmd=command, output="screen"))
    return nodes


def generate_launch_description():
    args = {
        "input": "video", "video": "", "bag": "", "bag_rate": "1.0",
        "mode": "debug", "config": "",
        "paused": "false", "loop": "true", "fps": "30.0", "trace_dir": "",
        "subscription_depth": "10", "pending_policy": "inline", "simulated_delay_ms": "0",
        "valid_age_ms": "100.0", "snapshot_input": "false",
        "snapshot_dir": "runs/snapshots", "review": "false",
    }
    return LaunchDescription([
        *[DeclareLaunchArgument(key, default_value=value) for key, value in args.items()],
        OpaqueFunction(function=pipeline),
    ])
