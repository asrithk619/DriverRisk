"""Sample source frames by presentation time, retaining their original cadence."""

from pathlib import Path
import cv2
import numpy as np


def frames(path: Path, hz=8, width=960):
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            raise ValueError("Video could not be opened")
        due, previous = 0.0, -1.0
        while cap.grab():
            time = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if not np.isfinite(time) or time <= previous:
                raise ValueError("Video has missing or non-monotonic timestamps")
            previous = time
            if time + 1e-6 < due:
                continue
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError("Frame could not be decoded")
            height = round(frame.shape[0] * width / frame.shape[1])
            yield time, cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
            due = (int(time * hz + 1e-6) + 1) / hz
        if previous < 0:
            raise ValueError("Video contains no frames")
    finally:
        cap.release()
