"""Measure an already deployed endpoint and record capacity and queue depth."""

import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import csv
import json
import os
from pathlib import Path
import time

import boto3
import numpy as np
from risk.cloud import EndpointDetector
from risk.proposals import patch
from risk.video import frames


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, required=True)
    parser.add_argument("--concurrency", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.seconds <= 0 or not 1 <= args.concurrency <= 64:
        parser.error("Supply positive seconds and concurrency between 1 and 64")
    model = EndpointDetector(os.environ["RISK_ENDPOINT"])
    api = boto3.client("sagemaker")
    sqs = boto3.client("sqs")
    frame = next(frames(Path(__file__).resolve().parents[1] / "samples/dresden.mp4"))[1]
    crops = [patch(frame, [435, 75, 48, 27])] * 4

    def invoke():
        start = time.perf_counter()
        model.scores(crops)
        return (time.perf_counter() - start) * 1000

    args.output.mkdir(parents=True, exist_ok=True)
    latencies = []
    failures = 0
    start = time.monotonic()
    next_sample = start
    with (args.output / "capacity.csv").open("w", newline="") as f, ThreadPoolExecutor(
        args.concurrency
    ) as pool:
        writer = csv.writer(f)
        writer.writerow(
            [
                "elapsed_seconds",
                "current_instances",
                "desired_instances",
                "visible_messages",
            ]
        )
        pending = set()
        while time.monotonic() - start < args.seconds or pending:
            while (
                time.monotonic() - start < args.seconds
                and len(pending) < args.concurrency
            ):
                pending.add(pool.submit(invoke))
            if time.monotonic() >= next_sample:
                variant = api.describe_endpoint(EndpointName=model.endpoint)[
                    "ProductionVariants"
                ][0]
                depth = sqs.get_queue_attributes(
                    QueueUrl=os.environ["RISK_QUEUE_URL"],
                    AttributeNames=["ApproximateNumberOfMessages"],
                )["Attributes"]
                writer.writerow(
                    [
                        round(time.monotonic() - start, 2),
                        variant["CurrentInstanceCount"],
                        variant["DesiredInstanceCount"],
                        depth["ApproximateNumberOfMessages"],
                    ]
                )
                f.flush()
                next_sample = time.monotonic() + 10
            if pending:
                done, pending = wait(pending, timeout=1, return_when=FIRST_COMPLETED)
                for task in done:
                    if task.exception() is None:
                        latencies.append(task.result())
                    else:
                        failures += 1
    summary = dict(
        requests=len(latencies),
        failures=failures,
        batch_crops=4,
        latency_ms={
            f"p{p}": float(np.percentile(latencies, p)) if latencies else None
            for p in (50, 95)
        },
    )
    (args.output / "requests.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
