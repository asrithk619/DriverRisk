"""Extract moving-object boxes in the coordinate system of the input frames."""

import cv2
import numpy as np


class Motion:
    def __init__(self):
        self.background = cv2.createBackgroundSubtractorMOG2(
            history=140, varThreshold=28, detectShadows=True
        )
        self.count = 0

    def boxes(self, frame):
        mask = self.background.apply(frame, learningRate=0.06)
        self.count += 1
        if self.count < 5:
            return []
        mask = (mask > 0).astype("uint8")
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if (
                14 <= max(w, h) <= 145
                and min(w, h) >= 8
                and cv2.contourArea(contour) > 70
            ):
                boxes.append([x, y, w, h])
        return sorted(boxes)


def patch(frame, box):
    x, y, w, h = box
    roi = frame[max(0, y - 2) : y + h + 2, max(0, x - 2) : x + w + 2]
    return cv2.cvtColor(cv2.resize(roi, (64, 64)), cv2.COLOR_BGR2RGB)
