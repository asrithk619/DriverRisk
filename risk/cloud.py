"""S3 stores recordings/results; SQS carries only identifiers and scale."""

import json
import os
import tempfile
import time
import uuid
from pathlib import Path
import boto3
from botocore.exceptions import ClientError
from .pipeline import analyze


class EndpointDetector:
    def __init__(self, endpoint):
        self.runtime = boto3.client("sagemaker-runtime")
        self.endpoint = endpoint

    def scores(self, patches):
        import numpy as np

        scores = []
        # Keep TF Serving JSON comfortably under the realtime endpoint payload limit.
        for offset in range(0, len(patches), 16):
            batch = np.asarray(patches[offset : offset + 16])
            body = json.dumps({"instances": batch.tolist()}, separators=(",", ":"))
            reply = self.runtime.invoke_endpoint(
                EndpointName=self.endpoint,
                ContentType="application/json",
                Body=body.encode(),
            )
            scores.extend(
                np.array(json.load(reply["Body"])["predictions"]).reshape(-1).tolist()
            )
        if len(scores) != len(patches):
            raise ValueError("Endpoint returned the wrong number of scores")
        return scores


class CloudStore:
    def __init__(self):
        self.s3 = boto3.client("s3")
        self.sqs = boto3.client("sqs")
        self.bucket = os.environ["RISK_BUCKET"]
        self.queue = os.environ["RISK_QUEUE_URL"]
        self.root = Path(tempfile.gettempdir())

    def read(self, key):
        try:
            return json.load(self.s3.get_object(Bucket=self.bucket, Key=key)["Body"])
        except ClientError as e:
            if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise

    def write(self, key, value, **conditions):
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            ContentType="application/json",
            Body=json.dumps(value, separators=(",", ":")).encode(),
            **conditions,
        )

    def submit(self, key, name, scale, path):
        prefix = f"jobs/{key}"
        self.s3.upload_file(
            str(path),
            self.bucket,
            prefix + "/video.mp4",
            ExtraArgs={"ContentType": "video/mp4"},
        )
        self.write(prefix + "/meta.json", dict(id=str(key), name=name, scale=scale))
        self.sqs.send_message(
            QueueUrl=self.queue, MessageBody=json.dumps({"id": str(key)})
        )

    def video_url(self, key):
        return self.s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": f"jobs/{key}/video.mp4"},
            ExpiresIn=3600,
        )

    def get(self, key, with_result=False):
        prefix = f"jobs/{key}"
        meta = self.read(prefix + "/meta.json")
        if meta is None:
            return None
        try:
            self.s3.head_object(Bucket=self.bucket, Key=prefix + "/result.json")
        except ClientError as e:
            if e.response["Error"]["Code"] not in ("404", "NoSuchKey"):
                raise
            state = self.read(prefix + "/state.json") or {
                "status": "queued",
                "error": None,
            }
            return {**meta, **state}
        return {
            **meta,
            "status": "complete",
            "error": None,
            "result": (
                json.dumps(self.read(prefix + "/result.json")) if with_result else None
            ),
        }

    def work(self, detector):
        response = self.sqs.receive_message(
            QueueUrl=self.queue,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=10,
            VisibilityTimeout=120,
            AttributeNames=["ApproximateReceiveCount"],
        )
        for message in response.get("Messages", []):
            receipt = message["ReceiptHandle"]
            key = uuid.UUID(json.loads(message["Body"])["id"])
            prefix = f"jobs/{key}"
            job = self.get(key)
            if job["status"] != "complete":
                self.write(prefix + "/state.json", {"status": "running", "error": None})
                last_renewal = time.monotonic()

                def renew():
                    nonlocal last_renewal
                    if time.monotonic() - last_renewal > 30:
                        self.sqs.change_message_visibility(
                            QueueUrl=self.queue,
                            ReceiptHandle=receipt,
                            VisibilityTimeout=120,
                        )
                        last_renewal = time.monotonic()

                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        path = Path(tmp) / "video.mp4"
                        self.s3.download_file(
                            self.bucket, prefix + "/video.mp4", str(path)
                        )
                        result = analyze(path, job["scale"], detector, progress=renew)
                    try:
                        self.write(prefix + "/result.json", result, IfNoneMatch="*")
                    except ClientError as e:
                        if e.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                            raise
                except Exception as e:
                    attempts = int(message["Attributes"]["ApproximateReceiveCount"])
                    self.write(
                        prefix + "/state.json",
                        dict(
                            status="failed" if attempts >= 3 else "queued", error=str(e)
                        ),
                    )
                    raise
            self.sqs.delete_message(QueueUrl=self.queue, ReceiptHandle=receipt)
        return bool(response.get("Messages"))
