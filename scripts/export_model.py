"""Package the trained CNN for a SageMaker TensorFlow Serving image."""

import argparse
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import tensorflow as tf

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
args = parser.parse_args()
model = tf.keras.models.load_model(
    Path(__file__).resolve().parents[1] / "models/vehicle.keras", compile=False
)


class Serving(tf.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    @tf.function(
        input_signature=[tf.TensorSpec([None, 64, 64, 3], tf.uint8, name="pixels")]
    )
    def predict(self, pixels):
        return {"scores": self.model([pixels], training=False)}


serving = Serving(model)
with TemporaryDirectory() as tmp:
    version = Path(tmp) / "1"
    tf.saved_model.save(
        serving, str(version), signatures={"serving_default": serving.predict}
    )
    check = tf.saved_model.load(str(version)).signatures["serving_default"]
    tf.debugging.assert_near(
        check(pixels=tf.zeros([1, 64, 64, 3], tf.uint8))["scores"],
        serving.predict(tf.zeros([1, 64, 64, 3], tf.uint8))["scores"],
    )
    with tarfile.open(args.output, "w:gz") as archive:
        archive.add(version, arcname="1")
