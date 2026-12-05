"""Run the first three exercises and the pause check against the installed ROS graph."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
from time import monotonic, sleep

import cv2
from cv_bridge import CvBridge
import rclpy
from rclpy.parameter import Parameter
from rclpy.parameter_client import AsyncParameterClient
from rclpy.serialization import deserialize_message
from rosbag2_py import ConverterOptions, SequentialReader, StorageFilter, StorageOptions
from sensor_msgs.msg import Image
from std_srvs.srv import Trigger
from vision_msgs.msg import Detection2DArray

from benchmark import rows, run_logged, wait_for
from compare_replay import detections

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
SUB = ROOT / "submission"
VIDEO = ASSETS / "clip_a.mp4"
BAG = ASSETS / "reference_bag"
PIPELINE = ["ros2", "launch", "ball_vision", "ball_pipeline.launch.py"]


def launch_video(directory, *args):
    return run_logged([*PIPELINE, f"video:={VIDEO}", f"trace_dir:={directory}", *args],
                      directory / "launch.log")


def run(out, *command, allow_failure=False):
    result = subprocess.run(command, capture_output=True, text=True, timeout=35)
    out.write_text("$ " + " ".join(map(str, command)) + "\n" +
                   result.stdout + result.stderr + f"\nexit={result.returncode}\n")
    if not allow_failure:
        result.check_returncode()
    return result


def topic_graph(out):
    run(out, "ros2", "topic", "info", "/camera/image_raw", "--verbose",
        "--no-daemon", "--spin-time", "0.4")
    graph = out.read_text()
    if "Publisher count: 1" not in graph:
        raise RuntimeError(f"Check image publishers in {out}")
    return graph


def wait_until(check, seconds, message):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        result = check()
        if result:
            return result
        sleep(.025)
    raise RuntimeError(message)


def data(path):
    return rows(path) if path.exists() else []


def task01(directory, out):
    video_trace = directory / "video"
    video_trace.mkdir()
    with launch_video(video_trace, "loop:=false") as live:
        wait_for("Source started", video_trace/"launch.log", live)
        topic_graph(out/"video-graph.txt")
        wait_for("END_OF_INPUT", video_trace/"launch.log", live)
        sleep(.25)
    assert len(data(video_trace/"source.csv")) == 116

    with run_logged(["ros2", "bag", "record", "-s", "mcap", "-o", str(directory/"replay_results"),
                     "--topics", "/ball/detection"], directory/"record.log") as recorder:
        with run_logged([*PIPELINE, "input:=bag", f"bag:={BAG}", "bag_rate:=0.5",
                         f"trace_dir:={directory}"], directory/"replay.log") as replay:
            wait_for("Subscribed to topic '/ball/detection'", directory/"record.log", recorder)
            topic_graph(out/"bag-graph.txt")
            wait_until(lambda: len(data(directory/"preview.csv")) >= 116, 15, "Short replay")
    run(out/"replay-compare.txt", "python3", str(ROOT/"ros2_ws/scripts/compare_replay.py"),
        str(BAG), str(directory/"replay_results"))
    recomputed = detections(directory/"replay_results")
    original = detections(BAG)
    reference = {int(row["stamp_ns"]): int(row["frame"]) for row in rows(ASSETS/"reference_frames.csv")
                 if int(row["frame"]) in (80, 94, 104)}
    reader = SequentialReader()
    reader.open(StorageOptions(uri=str(BAG), storage_id="mcap"), ConverterOptions("", ""))
    reader.set_filter(StorageFilter(topics=["/camera/image_raw"]))
    evidence, panels = [], []
    bridge = CvBridge()
    while reader.has_next():
        _, payload, _ = reader.read_next()
        image = deserialize_message(payload, Image)
        stamp = image.header.stamp.sec * 10**9 + image.header.stamp.nanosec
        if stamp not in reference:
            continue
        frame_id, boxes = reference[stamp], recomputed[stamp]
        frame = bridge.imgmsg_to_cv2(image, desired_encoding="bgr8").copy()
        for x, y, width, _ in boxes:
            cv2.circle(frame, (round(x), round(y)), round(width/2), (30, 255, 40), 3)
        panel = cv2.copyMakeBorder(frame, 40, 0, 0, 0, cv2.BORDER_CONSTANT)
        cv2.putText(panel, f"Frame {frame_id} | detections: {len(boxes)}", (6, 17), 0, .48, (255,255,255), 1)
        cv2.putText(panel, f"stamp {stamp}", (6, 33), 0, .42, (255,255,255), 1)
        panels.append(panel)
        evidence.append(dict(frame=frame_id, stamp_ns=stamp, frame_id=image.header.frame_id,
                             original_boxes=original[stamp], recomputed_boxes=boxes))
    assert [bool(r["recomputed_boxes"]) for r in evidence] == [True, False, True]
    cv2.imwrite(str(out/"replay-frames.png"), cv2.hconcat(panels))
    (out/"replay-frames.json").write_text(json.dumps(evidence, indent=2) + "\n")


def task02(directory, out):
    for name, reason in [("wrong_node", "expected exactly one detector"),
                         ("wrong_type", "must be a float")]:
        path = ROOT/f"cases/params/{name}.yaml"
        result = run(out/f"{name}.txt", *PIPELINE, f"video:={VIDEO}", "mode:=competition",
                     f"config:={path}", allow_failure=True)
        log = result.stdout + result.stderr
        assert result.returncode != 0 and reason in log and "process started" not in log
    result = run(out/"missing.txt", *PIPELINE, f"video:={VIDEO}",
                 "mode:=competition", allow_failure=True)
    assert result.returncode != 0 and "requires a config" in result.stderr + result.stdout
    explicit = directory/"explicit"
    explicit.mkdir()
    path = ROOT/"ros2_ws/src/ball_vision/config/competition.yaml"
    with launch_video(explicit, "mode:=competition", f"config:={path}", "paused:=true") as comp:
        wait_for("Effective minimum_fill=0.58", explicit/"launch.log", comp)
        wait_for("Source started", explicit/"launch.log", comp)
        run(out/"competition-effective.txt", "ros2", "param", "get", "/detector", "minimum_fill")
    with launch_video(directory, "fps:=24.0") as debug:
        wait_for("Effective minimum_fill=0.58", directory/"launch.log", debug)
        run(out/"debug-default.txt", "ros2", "param", "get", "/detector", "minimum_fill")
        before = frame_result(directory, 80)
        run(out/"debug-set.txt", "ros2", "param", "set", "/detector", "minimum_fill", "1.0")
        after = frame_result(directory, 196)
    assert int(before["detections"]) == 1 and int(after["detections"]) == 0
    (out/"frame80-before-after.json").write_text(json.dumps([
        {"threshold": .58, "clip_frame": 80, "trace_frame": 80, **before},
        {"threshold": 1.0, "clip_frame": 80, "trace_frame": 196, **after}], indent=2) + "\n")


def frame_result(directory, absolute_frame):
    def find():
        row = next((r for r in data(directory/"source.csv") if int(r["frame"]) == absolute_frame), None)
        if row:
            return next((r for r in data(directory/"preview.csv") if r["stamp_ns"] == row["stamp_ns"]), None)
    return wait_until(find, 15, f"Missing frame {absolute_frame}")


def spin_for(node, seconds, check):
    end = monotonic() + seconds
    while not check() and monotonic() < end:
        rclpy.spin_once(node, timeout_sec=.025)
    if not check():
        raise RuntimeError("ROS verification timed out")


def task03(directory, out):
    with launch_video(directory, "paused:=true", "snapshot_input:=true",
                      f"snapshot_dir:={ROOT/'runs/snapshots'}", "review:=true", "fps:=8.0") as pipeline:
        wait_for("Source started", directory/"launch.log", pipeline)
        rclpy.init()
        probe = rclpy.create_node("exercise_snapshot_probe")
        try:
            target = probe.create_client(Trigger, "/preview/save_snapshot")
            assert target.wait_for_service(timeout_sec=8)
            empty = target.call_async(Trigger.Request())
            spin_for(probe, 4, empty.done)
            first = empty.result()
            assert not first.success
            log = f"request before unpause: success={first.success}\nmessage={first.message}\n"
            source = AsyncParameterClient(probe, "/video_source")
            assert source.wait_for_services(timeout_sec=8)
            seen = []
            sub = probe.create_subscription(Detection2DArray, "/ball/detection",
                                            lambda msg: seen.append(msg) if msg.detections else None, 10)
            request = source.set_parameters([Parameter("paused", value=False)])
            spin_for(probe, 4, request.done)
            assert all(p.successful for p in request.result().results)
            spin_for(probe, 20, lambda: bool(seen))
            saved = target.call_async(Trigger.Request())
            spin_for(probe, 4, saved.done)
            second = saved.result()
            assert second.success
            image = cv2.imread(second.message)
            assert image is not None
            b, g, r = cv2.split(image)
            assert ((g == 255) & (b == 40) & (r == 40)).sum() > 20, "Missing detector ring"
            cv2.imwrite(str(out/"saved-snapshot.png"), image)
            log += f"request with detection: success={second.success}\nmessage={second.message}\n"
            (out/"snapshot-service.txt").write_text(log)
            probe.destroy_subscription(sub)
        finally:
            probe.destroy_node()
            rclpy.try_shutdown()
        normal = run(out/"review-success.txt", "ros2", "run", "ball_vision", "review_client",
                     str(BAG), "--start-frame", "75", "--frame-count", "30")
        canceled = run(out/"review-canceled.txt", "ros2", "run", "ball_vision", "review_client",
                       str(BAG), "--start-frame", "15", "--frame-count", "90", "--cancel-after", "0.5")
        assert "Status: SUCCEEDED" in normal.stdout and "frames=30" in normal.stdout
        assert "Status: CANCELED" in canceled.stdout and "partial" in canceled.stdout


def task04(directory, out):
    with launch_video(directory, "subscription_depth:=1", "simulated_delay_ms:=50",
                      "pending_policy:=latest", "valid_age_ms:=100.0") as pipeline:
        wait_for("STATE NO_DETECTION", directory/"launch.log", pipeline)
        rclpy.init()
        probe = rclpy.create_node("exercise_pause_probe")
        try:
            source = AsyncParameterClient(probe, "/video_source")
            assert source.wait_for_services(timeout_sec=8)
            pause = source.set_parameters([Parameter("paused", value=True)])
            spin_for(probe, 4, pause.done)
            assert all(p.successful for p in pause.result().results)
            start = monotonic()
            sleep(2)
            resume = source.set_parameters([Parameter("paused", value=False)])
            spin_for(probe, 4, resume.done)
            assert all(p.successful for p in resume.result().results)
            duration = monotonic() - start
            wait_until(lambda: len(data(directory/"preview.csv")) >= 12, 5, "No new preview")
            sleep(.35)
        finally:
            probe.destroy_node()
            rclpy.try_shutdown()
    log = (directory/"launch.log").read_text()
    states = [line for line in log.splitlines() if "STATE " in line]
    lost = next(i for i, line in enumerate(states) if "STREAM_LOST" in line)
    assert any("STALE" in line for line in states[:lost])
    assert any("NO_DETECTION" in line or "DETECTED" in line for line in states[lost+1:])
    (out/"pause-and-recover.txt").write_text(f"Paused supply: {duration:.3f} wall-clock seconds\n"+
                                            "\n".join(states)+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task", type=int, choices=(1, 2, 3, 4))
    cli.add_argument("run_dir", type=Path)
    options = cli.parse_args()
    directory = options.run_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    out = SUB / f"task{options.task:02}"
    out.mkdir(parents=True, exist_ok=True)
    (task01, task02, task03, task04)[options.task-1](directory, out)
