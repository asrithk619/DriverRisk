"""Score the complete pipeline on the separate RepOne recording."""

import argparse
import json
import platform
from pathlib import Path

import numpy as np
from risk.detector import Detector, classify
from risk.video import frames
from risk.proposals import Motion
from risk.pipeline import analyze

ROOT = Path(__file__).resolve().parents[1]


def overlap(a, b):
    x, y, w, h = a
    u, v, p, q = b
    common = max(0, min(x + w, u + p) - max(x, u)) * max(
        0, min(y + h, v + q) - max(y, v)
    )
    return common / (w * h + p * q - common)


def detection_ap(video, detector, labels):
    motion = Motion()
    predictions = []
    for index, (stamp, frame) in enumerate(frames(video)):
        boxes = motion.boxes(frame)
        key = str(index)
        if key in labels:
            _, proposals = next(
                classify(detector, [(stamp, frame, boxes)], threshold=0.0)
            )
            predictions.extend((score, key, box) for box, score in proposals)
    predictions.sort(key=lambda item: -item[0])
    used = set()
    hits = []
    for _, i, box in predictions:
        candidates = [
            (overlap(box, b), j) for j, b in enumerate(labels[i]) if (i, j) not in used
        ]
        best, j = max(candidates, default=(0, -1))
        hits.append(best >= 0.50)
        if best >= 0.50:
            used.add((i, j))
    total = sum(map(len, labels.values()))
    tp = np.cumsum(hits)
    recall = tp / total
    precision = tp / np.arange(1, len(hits) + 1)
    ap = np.mean(
        [max(precision[recall >= r], default=0.0) for r in np.linspace(0, 1, 101)]
    )
    return dict(
        ap50=round(float(ap), 4),
        frames=len(labels),
        labeled_vehicles=total,
        predicted_boxes=len(hits),
        matched=len(used),
    )


def event_score(events, reference):
    # One-to-one association across the source and detector ID namespaces.
    candidates = []
    for i, e in enumerate(events):
        x, y, w, h = e["box"]
        for j, ref in enumerate(reference):
            gap = abs(e["time"] - ref["time"])
            dist = np.linalg.norm(np.array([x + w / 2, y + h / 2]) - ref["center"])
            if gap <= 1 and dist <= 70:
                candidates.append((gap + dist / 70, i, j))
    predicted, expected = set(), set()
    for _, i, j in sorted(candidates):
        if i not in predicted and j not in expected:
            predicted.add(i)
            expected.add(j)
    tp = len(predicted)
    return dict(
        alerts=len(events),
        reference_events=len(reference),
        matched=tp,
        precision=tp / len(events) if events else None,
        recall=tp / len(reference) if reference else None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paced-log", type=Path)
    args = parser.parse_args()
    samples = ROOT / "samples"
    detector = Detector()
    result = analyze(samples / "dresden.mp4", 0.11, detector)
    report = dict(
        platform=platform.machine(),
        recording="ListDB RepOne, first 32 seconds",
        detection=detection_ap(
            samples / "dresden.mp4",
            detector,
            json.loads((samples / "eval-boxes.json").read_text()),
        ),
        braking=event_score(
            result["events"],
            json.loads((samples / "reference-events.json").read_text()),
        ),
        local_batch=result["metrics"],
    )
    if args.paced_log:
        rows = [json.loads(line) for line in args.paced_log.read_text().splitlines()]
        if len(rows) != len(result["frames"]):
            raise ValueError("Incomplete paced replay log")
        report["paced_batch_size"] = rows[0]["batch_size"]
        for key, subset in [
            ("frame_to_result_ms", rows),
            ("frame_to_alert_ms", [r for r in rows if r["events"]]),
        ]:
            values = [r["frame_to_result_ms"] for r in subset]
            report[key] = {
                f"p{p}": round(float(np.percentile(values, p)), 2) if values else None
                for p in (50, 95)
            }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
