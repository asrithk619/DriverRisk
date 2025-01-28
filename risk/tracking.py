"""Assign detections to tracks and score a sustained decrease in speed."""

from collections import deque
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment


@dataclass
class Track:
    history: deque = field(default_factory=lambda: deque(maxlen=24))
    braking_since: float = None
    alerted: bool = False

    def predict(self, now):
        t, xy = self.history[-1]
        if len(self.history) < 2:
            return xy
        earlier, prev = self.history[max(0, len(self.history) - 4)]
        return xy + (xy - prev) * min(1.5, (now - t) / (t - earlier))

    def observe(self, now, xy, scale):
        self.history.append((now, xy))
        times = np.array([t for t, _ in self.history])
        centers = np.array([c for _, c in self.history])
        # Compare adjacent half-second velocity fits, using the actual elapsed time.
        windows = [(times >= now - 1.25) & (times < now - 0.625), times >= now - 0.625]
        speeds, midpoints = [], []
        for mask in windows:
            t = times[mask]
            if len(t) < 3 or t[-1] - t[0] < 0.35:
                self.braking_since = None
                return
            dt = t - t.mean()
            velocity = dt @ centers[mask] / (dt @ dt)
            speeds.append(float(np.linalg.norm(velocity)) * scale)
            midpoints.append(t.mean())
        acc = (speeds[1] - speeds[0]) / (midpoints[1] - midpoints[0])
        if acc > -1:
            self.alerted = False
        if acc > -3 or speeds[0] < 3:
            self.braking_since = None
            return
        if self.braking_since is None:
            self.braking_since = now
        if now - self.braking_since >= 0.25 and not self.alerted:
            self.alerted = True
            return dict(
                time=round(now, 3),
                acceleration=round(acc, 2),
                speed_before=round(speeds[0] * 3.6, 1),
                speed_after=round(speeds[1] * 3.6, 1),
                severity="high" if acc <= -5 else "moderate",
            )


class Tracker:
    def __init__(self, meters_per_pixel):
        self.scale = meters_per_pixel
        self.tracks = {}
        self.next_id = 1

    def update(self, now, detections):
        self.tracks = {
            i: t for i, t in self.tracks.items() if now - t.history[-1][0] <= 0.55
        }
        ids = list(self.tracks)
        centers = np.array([[x + w / 2, y + h / 2] for (x, y, w, h), _ in detections])
        matches = {}
        if ids and len(centers):
            predicted = np.array([self.tracks[i].predict(now) for i in ids])
            distances = np.linalg.norm(
                predicted[:, None, :] - centers[None, :, :], axis=2
            )
            costs = np.where(distances <= 40, distances, 1e6)
            rows, cols = linear_sum_assignment(costs)
            matches = {c: ids[r] for r, c in zip(rows, cols) if costs[r, c] < 1e6}
        visible, events = [], []
        for j, (box, score) in enumerate(detections):
            key = matches.get(j)
            if key is None:
                key = self.next_id
                self.next_id += 1
                self.tracks[key] = Track()
            event = self.tracks[key].observe(now, centers[j], self.scale)
            visible.append(dict(track=key, box=box, confidence=round(score, 3)))
            if event:
                events.append(dict(track=key, box=box, kind="hard_braking", **event))
        return visible, events
