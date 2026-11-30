import csv
from pathlib import Path

from rclpy.qos import QoSProfile, ReliabilityPolicy


def image_qos(depth):
    return QoSProfile(depth=depth, reliability=ReliabilityPolicy.BEST_EFFORT)


def stamp_ns(header):
    return header.stamp.sec * 1_000_000_000 + header.stamp.nanosec


class Trace:
    def __init__(self, directory, name, columns):
        self.file = None
        self.writer = None
        if directory:
            path = Path(directory)
            path.mkdir(parents=True, exist_ok=True)
            self.file = (path / f"{name}.csv").open("w", newline="")
            self.writer = csv.writer(self.file)
            self.writer.writerow(columns)

    def write(self, *row):
        if self.writer is not None:
            self.writer.writerow(row)
            self.file.flush()

    def close(self):
        if self.file is not None:
            self.file.close()
