"""Small command-line client used to demonstrate requesting cancellation."""
import argparse
from time import monotonic

import rclpy
from action_msgs.msg import GoalStatus
from rclpy.action import ActionClient
from rclpy.node import Node

from ball_review_interfaces.action import ReviewBag


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bag_uri")
    parser.add_argument("--start-frame", type=int, default=0)
    parser.add_argument("--frame-count", type=int, default=100)
    parser.add_argument("--cancel-after", type=float)
    args = parser.parse_args()
    rclpy.init()
    node = Node("review_client")
    client = ActionClient(node, ReviewBag, "/ball/review")
    try:
        if not client.wait_for_server(timeout_sec=5):
            raise SystemExit("Review action unavailable")
        goal = ReviewBag.Goal(
            bag_uri=args.bag_uri, start_frame=args.start_frame, frame_count=args.frame_count,
        )
        sent = client.send_goal_async(
            goal, feedback_callback=lambda m: print(
                f"Feedback: {m.feedback.frames_processed} frames, "
                f"{m.feedback.detections_found} detections", flush=True
            ),
        )
        rclpy.spin_until_future_complete(node, sent, timeout_sec=5)
        handle = sent.result()
        if handle is None or not handle.accepted:
            raise SystemExit("Goal rejected or timed out")
        print("Goal accepted", flush=True)
        result = handle.get_result_async()
        stop_at = monotonic() + 20
        deadline = monotonic() + args.cancel_after if args.cancel_after is not None else None
        while not result.done():
            if monotonic() >= stop_at:
                raise SystemExit("Timed out waiting for the final action result")
            rclpy.spin_once(node, timeout_sec=0.05)
            if deadline is not None and monotonic() >= deadline and not result.done():
                canceled = handle.cancel_goal_async()
                rclpy.spin_until_future_complete(node, canceled, timeout_sec=5)
                reply = canceled.result()
                if reply is None or not reply.goals_canceling:
                    raise SystemExit("Cancellation was not accepted")
                print("Cancellation acknowledged", flush=True)
                deadline = None
        final = result.result()
        statuses = {GoalStatus.STATUS_SUCCEEDED: "SUCCEEDED",
                    GoalStatus.STATUS_CANCELED: "CANCELED",
                    GoalStatus.STATUS_ABORTED: "ABORTED"}
        print(f"Status: {statuses.get(final.status, str(final.status))}")
        print(f"Result: {final.result.message}; "
              f"frames={final.result.frames_processed}; detections={final.result.detections_found}")
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
