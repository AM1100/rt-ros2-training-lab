import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image

from .trace import Trace, image_qos, stamp_ns


class VideoSource(Node):
    def __init__(self):
        super().__init__("video_source")
        path = self.declare_parameter("video", "").value
        fps = self.declare_parameter("fps", 30.0).value
        self.declare_parameter("paused", False)
        self.loop = self.declare_parameter("loop", True).value
        self.publish_images = self.declare_parameter("publish_images", True).value
        trace_dir = self.declare_parameter("trace_dir", "").value
        self.video = cv2.VideoCapture(path)
        if not self.video.isOpened() or fps <= 0:
            raise ValueError("Provide a readable video path and a positive fps.")
        self.trace = Trace(trace_dir, "source", ["frame", "stamp_ns"])
        self.bridge = CvBridge()
        if self.publish_images:
            self.publisher = self.create_publisher(Image, "/camera/image_raw", image_qos(10))
        self.frame = 0
        self.frame_interval = max(1, round(fps))
        self.timer = self.create_timer(1 / fps, self.read_frame)
        self.get_logger().info(f"Source started at {fps:g} fps")

    def read_frame(self):
        if self.get_parameter("paused").value:
            return
        ok, image = self.video.read()
        if not ok and self.loop:
            self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, image = self.video.read()
        if not ok:
            self.timer.cancel()
            self.get_logger().info(f"END_OF_INPUT frames={self.frame}")
            return
        self.frame += 1
        if self.publish_images:
            msg = self.bridge.cv2_to_imgmsg(image, encoding="bgr8")
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = "camera_optical_frame"
            self.publisher.publish(msg)
            self.trace.write(self.frame - 1, stamp_ns(msg.header))
        if self.frame % self.frame_interval == 0:
            self.get_logger().info(f"Frame {self.frame}")

    def close(self):
        self.trace.close()
        self.video.release()


def main():
    rclpy.init()
    node = VideoSource()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()
