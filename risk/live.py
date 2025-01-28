"""Read an operator-supplied live camera or replay a clip at source speed."""

import argparse
import json
from pathlib import Path
import time
import cv2

from .video import frames
from .detector import Detector, classify
from .proposals import Motion
from .tracking import Tracker


def source_frames(source, replay):
    start = time.monotonic()
    if replay:
        for stamp, frame in frames(Path(source)):
            arrived = start + stamp
            time.sleep(max(0, arrived - time.monotonic()))
            yield stamp, arrived, frame
        return
    cap = cv2.VideoCapture(int(source) if source.isdecimal() else source)
    try:
        if not cap.isOpened():
            raise ValueError("Camera could not be opened")
        due = 0.0
        while True:
            ok, frame = cap.read()
            arrived = time.monotonic()
            if not ok:
                raise OSError("Camera stopped delivering frames")
            stamp = arrived - start
            if stamp >= due:
                h, w = frame.shape[:2]
                yield stamp, arrived, cv2.resize(frame, (960, round(h * 960 / w)))
                due = stamp + 0.125
    finally:
        cap.release()


def run(stream, detector, scale, emit, batch_size=2):
    motion, tracker = Motion(), Tracker(scale)
    batch, arrivals = [], []

    def flush():
        for (stamp, objects), arrived in zip(classify(detector, batch), arrivals):
            _, events = tracker.update(stamp, objects)
            emit(
                dict(
                    time=round(stamp, 3),
                    batch_size=batch_size,
                    frame_to_result_ms=round((time.monotonic() - arrived) * 1000, 2),
                    events=events,
                )
            )
        batch.clear()
        arrivals.clear()

    for stamp, arrived, frame in stream:
        batch.append((stamp, frame, motion.boxes(frame)))
        arrivals.append(arrived)
        if len(batch) == batch_size:
            flush()
    if batch:
        flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Camera index, RTSP URL, or file with --replay")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--meters-per-pixel", type=float, required=True)
    parser.add_argument("--batch-size", type=int, choices=range(1, 17), default=2)
    args = parser.parse_args()
    if not 0 < args.meters_per_pixel <= 10:
        parser.error("Provide a positive scale up to 10 m/px at 960px frame width")
    run(
        source_frames(args.source, args.replay),
        Detector(),
        args.meters_per_pixel,
        lambda row: print(json.dumps(row), flush=True),
        batch_size=args.batch_size,
    )
