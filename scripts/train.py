"""Fit the moving-vehicle proposal classifier on manually reviewed RepTwo crops."""

from pathlib import Path
import json
import cv2
import numpy as np
import tensorflow as tf
from risk.video import frames
from risk.proposals import patch

ROOT = Path(__file__).resolve().parents[1]


def main():
    tf.keras.utils.set_random_seed(902)
    rng = np.random.default_rng(902)
    labels = json.loads((ROOT / "samples/train-labels.json").read_text())
    inputs, targets = [], []
    for index, (_, frame) in enumerate(frames(ROOT / "samples/training.mp4")):
        for item in labels:
            if item["frame"] != index:
                continue
            for _ in range(12):
                box = np.array(item["box"]) + rng.integers(-2, 3, size=4)
                rgb = patch(frame, box)
                rgb = np.rot90(rgb, rng.integers(4))
                if rng.random() < 0.5:
                    rgb = np.fliplr(rgb)
                inputs.append(
                    np.clip(rgb * rng.uniform(0.8, 1.18), 0, 255).astype("uint8")
                )
                targets.append(item["vehicle"])
    x, y = np.array(inputs), np.asarray(targets, dtype="float32")
    encoder = tf.keras.applications.MobileNetV2(
        input_shape=(64, 64, 3),
        alpha=0.35,
        include_top=False,
        weights="imagenet",
        pooling="avg",
    )
    encoder.trainable = False
    rgb = tf.keras.Input((64, 64, 3), dtype="uint8")
    features = encoder(
        tf.keras.layers.Rescaling(1 / 127.5, offset=-1)(rgb), training=False
    )
    output = tf.keras.layers.Dense(1, activation="sigmoid")(features)
    model = tf.keras.Model(rgb, output)
    model.compile(optimizer=tf.keras.optimizers.Adam(0.001), loss="binary_crossentropy")
    for epoch in range(8):
        if epoch == 5:
            encoder.trainable = True
            for layer in encoder.layers[:-10]:
                layer.trainable = False
            model.compile(
                optimizer=tf.keras.optimizers.Adam(0.00003), loss="binary_crossentropy"
            )
        order = rng.permutation(len(y))
        for batch in np.array_split(order, 12):
            model.train_on_batch(x[batch], y[batch])
    model.save(ROOT / "models/vehicle.keras")
    print(f"Fitted {len(labels)} annotated crops, {len(y)} augmented examples.")


if __name__ == "__main__":
    main()
