from pathlib import Path
import numpy as np
from .proposals import patch


class Detector:
    def __init__(self, path=None):
        import tensorflow as tf

        path = path or Path(__file__).resolve().parents[1] / "models/vehicle.keras"
        self.model = tf.keras.models.load_model(path, compile=False)

    def scores(self, patches):
        return (
            self.model([np.asarray(patches)], training=False)
            .numpy()
            .reshape(-1)
            .tolist()
        )


def classify(detector, batch, threshold=0.50):
    crops = [patch(frame, box) for _, frame, boxes in batch for box in boxes]
    scores = iter(detector.scores(crops) if crops else [])
    for stamp, _, boxes in batch:
        detections = []
        for box in boxes:
            score = next(scores)
            if score >= threshold:
                detections.append((box, score))
        yield stamp, detections
