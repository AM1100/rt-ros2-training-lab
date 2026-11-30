from pathlib import Path
from time import sleep

import rclpy
from cv_bridge import CvBridge
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.serialization import deserialize_message
from rosbag2_py import ConverterOptions, SequentialReader, StorageOptions
from sensor_msgs.msg import Image

from ball_review_interfaces.action import ReviewBag

from .detection import detect_ball


class Review(Node):
    def __init__(self):
        super().__init__("review")
        self.bridge = CvBridge()
        self.delay = self.declare_parameter("frame_pause_s", 0.02).value
        self.action = ActionServer(
            self, ReviewBag, "/ball/review", self.execute,
            goal_callback=self.accept, cancel_callback=lambda _: CancelResponse.ACCEPT,
            callback_group=ReentrantCallbackGroup(),
        )

    def accept(self, goal):
        if goal.start_frame < 0 or goal.frame_count <= 0 or not Path(goal.bag_uri).exists():
            return GoalResponse.REJECT
        return GoalResponse.ACCEPT

    def execute(self, handle):
        goal = handle.request
        result = ReviewBag.Result()
        try:
            reader = SequentialReader()
            reader.open(StorageOptions(uri=goal.bag_uri, storage_id="mcap"), ConverterOptions("", ""))
            image_index = 0
            while reader.has_next() and result.frames_processed < goal.frame_count:
                if handle.is_cancel_requested:
                    result.message = "Canceled; these counts are partial"
                    handle.canceled()
                    return result
                topic, data, _ = reader.read_next()
                if topic != "/camera/image_raw":
                    continue
                image_index += 1
                if image_index <= goal.start_frame:
                    continue
                frame = self.bridge.imgmsg_to_cv2(deserialize_message(data, Image), desired_encoding="bgr8")
                ball = detect_ball(frame)
                result.frames_processed += 1
                result.detections_found += int(ball is not None)
                if result.frames_processed % 10 == 0:
                    handle.publish_feedback(ReviewBag.Feedback(
                        frames_processed=result.frames_processed, detections_found=result.detections_found
                    ))
                sleep(self.delay)
            if result.frames_processed < goal.frame_count:
                result.message = "The requested frame range exceeds the recording"
                handle.abort()
            else:
                result.message = "Completed requested segment"
                handle.succeed()
        except (OSError, RuntimeError, ValueError) as error:
            result.message = str(error)
            handle.abort()
        return result


def main():
    rclpy.init()
    node = Review()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        executor.shutdown()
        node.action.destroy()
        node.destroy_node()
        rclpy.try_shutdown()
