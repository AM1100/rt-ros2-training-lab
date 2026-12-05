"""Check the effect of a transform-time offset in a synthetic ROS 2 tf2 buffer."""
from geometry_msgs.msg import TransformStamped
from rclpy.time import Time
from tf2_ros import Buffer, ExtrapolationException


def transform(parent, child, when, x):
    msg = TransformStamped()
    msg.header.frame_id = parent
    msg.child_frame_id = child
    msg.header.stamp = when.to_msg()
    msg.transform.translation.x = x
    msg.transform.rotation.w = 1.0
    return msg


buffer = Buffer()
capture = Time(nanoseconds=10_000_000_000)
buffer.set_transform_static(transform("base_link", "camera_frame", capture, .20), "demo")
for ns, x in [(10_000_000_000, 0.), (10_200_000_000, .30)]:
    buffer.set_transform(transform("odom", "base_link", Time(nanoseconds=ns), x), "demo")

point_x = 2.
aligned = buffer.lookup_transform("odom", "camera_frame", capture).transform.translation.x + point_x
print("offset_ms,point_odom_x_m,abs_error_m")
for offset_ms in (0, 40, 80, 120, 240):
    try:
        query = Time(nanoseconds=capture.nanoseconds + offset_ms * 1_000_000)
        x = buffer.lookup_transform("odom", "camera_frame", query).transform.translation.x + point_x
        print(f"{offset_ms},{x:.3f},{abs(x-aligned):.3f}")
    except ExtrapolationException:
        print(f"{offset_ms},INVALID,")
latest = buffer.lookup_transform("odom", "camera_frame", Time()).transform.translation.x + point_x
print(f"latest,{latest:.3f},{abs(latest-aligned):.3f}")
