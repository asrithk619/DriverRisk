"""Generate independent proxy event labels from the publisher's RepOne CSV."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

# Three manually associated vehicle centres in the resized frame at t=10.01 s.
# Map coordinates are approximate because the supplier did not calibrate the camera.
TIES = {5: [545, 275], 6: [395, 238], 7: [783, 395]}


def make_labels(path, duration=32):
    csv.field_size_limit(10**7)
    tracks = {}
    with open(path, encoding="latin1") as f:
        rows = csv.reader(f)
        next(rows)
        for row in rows:
            if "Vehicle" not in row[1] and row[1].strip() != "Car":
                continue
            tracks[int(row[0])] = np.array(
                [float(v) for v in row[8:] if v.strip()]
            ).reshape(-1, 7)

    def position(a, stamp):
        return np.array([np.interp(stamp, a[:, 5], a[:, dim]) for dim in (0, 1)])

    world = np.array([position(tracks[k], 10.01) for k in TIES])
    origin = world.mean(axis=0)
    transform = np.linalg.solve(np.c_[world - origin, np.ones(3)], list(TIES.values()))
    events = []
    for track, a in tracks.items():
        start = None
        emitted = False
        for stamp in np.arange(max(1.2, a[0, 5] + 1.2), min(duration, a[-1, 5]), 0.125):
            xy = np.r_[position(a, stamp) - origin, 1] @ transform
            v0, v1 = np.interp([stamp - 0.9, stamp - 0.3], a[:, 5], a[:, 2]) / 3.6
            deceleration = (v0 - v1) / 0.6
            if (
                v0 < 3
                or deceleration < 3
                or not np.all((xy > [20, 12]) & (xy < [940, 525]))
            ):
                start = None
                if deceleration < 1:
                    emitted = False
                continue
            if start is None:
                start = stamp
            if stamp - start >= 0.25 and not emitted:
                events.append(
                    dict(
                        reference_track=track,
                        time=round(stamp, 3),
                        center=xy.round(1).tolist(),
                    )
                )
                emitted = True
    return events


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    args = parser.parse_args()
    output = Path(__file__).resolve().parents[1] / "samples/reference-events.json"
    output.write_text(json.dumps(make_labels(args.csv), indent=2) + "\n")
