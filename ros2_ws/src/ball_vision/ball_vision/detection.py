from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class Ball:
    x: int
    y: int
    radius: int


def detect_ball(
    frame: np.ndarray,
    *,
    hsv_low=(0, 65, 45),
    hsv_high=(16, 255, 255),
    minimum_fill=0.58,
    minimum_radius=7,
    maximum_radius_fraction=0.13,
) -> Ball | None:
    """Return the center and radius of the largest plausible orange region."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, tuple(hsv_low), tuple(hsv_high))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    ball = None
    best_area = 0.0
    for contour in contours:
        area = cv2.contourArea(contour)
        if area <= best_area:
            continue

        (x, y), radius = cv2.minEnclosingCircle(contour)
        circular_fill = area / (np.pi * radius**2)
        if (minimum_radius <= radius <= min(frame.shape[:2]) * maximum_radius_fraction
                and circular_fill >= minimum_fill):
            ball = Ball(round(x), round(y), round(radius))
            best_area = area

    return ball
