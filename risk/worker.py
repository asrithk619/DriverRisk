import argparse
import logging
import os
import time
from .detector import Detector
from .pipeline import analyze
from .store import Store


def process_one(store, detector):
    job = store.claim()
    if not job:
        return False
    try:
        result = analyze(
            store.video(job["id"]),
            job["scale"],
            detector,
            progress=lambda: store.renew(job),
        )
    except Exception as exc:
        logging.exception("Analysis failed for %s", job["id"])
        store.finish(job, error=str(exc))
    else:
        store.finish(job, result=result)
    return True


def main():
    parser = argparse.ArgumentParser(description="Process uploaded recordings")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if os.getenv("RISK_BUCKET"):
        from .cloud import CloudStore, EndpointDetector

        store = CloudStore()
        detector = (
            EndpointDetector(os.environ["RISK_ENDPOINT"])
            if os.getenv("RISK_ENDPOINT")
            else Detector()
        )
        while True:
            try:
                store.work(detector)
            except Exception:
                logging.exception("Cloud job failed")
                if args.once:
                    raise
                time.sleep(2)
            if args.once:
                return
    store, detector = Store(), Detector()
    while True:
        worked = process_one(store, detector)
        if args.once:
            break
        if not worked:
            time.sleep(0.5)


if __name__ == "__main__":
    main()
