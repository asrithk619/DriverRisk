from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from risk import api
from risk.store import Store

ROOT = Path(__file__).resolve().parents[1]


def test_upload_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "store", Store(tmp_path))
    client = TestClient(api.app)
    assert client.get("/api/demo/video").status_code == 200
    assert (
        client.post(
            "/api/jobs",
            data={"meters_per_pixel": 0.11},
            files={"video": ("bad.mp4", b"not an mp4")},
        ).status_code
        == 422
    )
    response = client.post(
        "/api/jobs",
        data={"meters_per_pixel": 0.11},
        files={"video": ("demo.mp4", (ROOT / "samples/dresden.mp4").read_bytes())},
    )
    assert response.status_code == 202
    url = "/api/jobs/" + response.json()["id"]
    assert client.get(url + "/events").status_code == 409
    job = api.store.claim()
    api.store.finish(job, {"events": []})
    assert client.get(url).json()["status"] == "complete"
    assert client.get(url + "/events").json() == {"events": []}
    assert (
        client.get(url + "/video").content
        == (ROOT / "samples/dresden.mp4").read_bytes()
    )


def test_cloud_retries_reuse_result(tmp_path, monkeypatch):
    import boto3
    from moto import mock_aws
    from risk import cloud
    import uuid

    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket="risk-media-test")
        sqs = boto3.client("sqs")
        url = sqs.create_queue(QueueName="jobs")["QueueUrl"]
        monkeypatch.setenv("RISK_BUCKET", "risk-media-test")
        monkeypatch.setenv("RISK_QUEUE_URL", url)
        store = cloud.CloudStore()
        key = uuid.uuid4()
        store.submit(key, "demo.mp4", 0.11, ROOT / "samples/dresden.mp4")
        assert store.get(key)["status"] == "queued"
        calls = []

        def stub_analysis(*args, **kwargs):
            calls.append(1)
            return {"events": [{"track": 4}]}

        monkeypatch.setattr(cloud, "analyze", stub_analysis)
        assert store.work(None)
        sqs.send_message(QueueUrl=url, MessageBody='{"id":"' + str(key) + '"}')
        assert store.work(None)
        assert calls == [1] and store.get(key)["status"] == "complete"


def test_endpoint_adapter_batches_and_preserves_order(monkeypatch):
    import io
    import numpy as np
    from botocore.response import StreamingBody
    from risk.cloud import EndpointDetector
    import json

    class Runtime:
        def invoke_endpoint(self, EndpointName, ContentType, Body):
            batch = json.loads(Body)["instances"]
            assert len(batch) <= 16 and EndpointName == "risk-test"
            scores = [[patch[0][0][0] / 255] for patch in batch]
            payload = json.dumps({"predictions": scores}).encode()
            return {"Body": StreamingBody(io.BytesIO(payload), len(payload))}

    monkeypatch.setattr("risk.cloud.boto3.client", lambda _: Runtime())
    patches = [np.full((64, 64, 3), i, np.uint8) for i in range(20)]
    assert np.allclose(
        EndpointDetector("risk-test").scores(patches), np.arange(20) / 255
    )
