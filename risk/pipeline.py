"""Run frame batches through the detector in order and timestamp each observation."""

import time
import numpy as np
from .video import frames
from .proposals import Motion
from .tracking import Tracker
from .detector import classify


def analyze(path, scale, detector, batch_size=4, progress=None):
    started = time.perf_counter()
    motion, tracker = Motion(), Tracker(scale)
    history, alerts, inference_ms, processing_ms, batch = [], [], [], [], []
    batch_start = started

    def flush():
        before = time.perf_counter()
        detected = list(classify(detector, batch))
        after = time.perf_counter()
        if any(boxes for _, _, boxes in batch):
            inference_ms.append((after - before) * 1000)
        for stamp, objects in detected:
            visible, events = tracker.update(stamp, objects)
            history.append(dict(time=round(stamp, 3), objects=visible))
            alerts.extend(events)
        processing_ms.append(1000 * (time.perf_counter() - batch_start))
        if progress:
            progress()
        batch.clear()

    for stamp, frame in frames(path):
        if not batch:
            batch_start = time.perf_counter()
        batch.append((stamp, frame, motion.boxes(frame)))
        if len(batch) == batch_size:
            flush()
    if batch:
        flush()

    def latency(values):
        return {
            f"p{p}": round(float(np.percentile(values, p)), 2) if values else None
            for p in [50, 95]
        }

    return dict(
        frames=history,
        events=alerts,
        width=960,
        height=frame.shape[0],
        meters_per_pixel=scale,
        seconds=history[-1]["time"],
        metrics=dict(
            frames=len(history),
            batch_size=batch_size,
            elapsed_s=round(time.perf_counter() - started, 3),
            nonempty_batches=len(inference_ms),
            inference_ms=latency(inference_ms),
            batch_processing_ms=latency(processing_ms),
        ),
    )
