# Driver Risk Alert System

Review overhead traffic footage and jump to possible hard-braking events. The local demo opens on a 24-second recording of a Dresden crossing. Select **Vehicle 1** to replay a grey car slowing as it approaches the intersection. Use the recording selector for a second site or upload an MP4 for the worker to analyze.

## Run locally

Use Python 3.9–3.11 and Node 22. From the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
./scripts/serve.sh
```

Open **http://127.0.0.1:18082**. The bundled weights and recordings support a fresh installation without downloading the source dataset or training a model. Set `PORT` to choose another port. The service keeps local uploads and queue state in `runtime/`.

## From footage to alert

1. OpenCV samples by video presentation timestamp at 8 Hz and resizes frames to 960 pixels wide. A fixed-view background model proposes moving regions. Camera movement, shadows and occlusion can disrupt this step.
2. A TensorFlow MobileNetV2 CNN scores each proposed crop. The classifier head and final encoder layers were trained using 48 manually reviewed vehicle/background crops from the RepTwo recording, with rotation, reflection and brightness augmentation.
3. A tracker associates detections across frames using predicted position and one-to-one assignment. It estimates velocity in adjacent time windows, flags deceleration of at least 3 m/s² sustained for 0.25 seconds, and suppresses repeat alerts until recovery.
4. FastAPI returns a job ID immediately after accepting a valid upload. A separate worker processes four sampled frames per batch and flushes the last partial batch. Local workers claim SQLite leases. Cloud mode uses private S3 objects, an SQS queue, visibility renewal and idempotent result publication.
5. React displays track IDs, event times, estimated speed changes and replay controls. Speed depends on the supplied metres per pixel **after resizing to 960px width**. The examples assume 0.11 m/px based on typical car length. For a new site, measure a road reference in that view. A fixed scalar only approximates scale on a near-nadir, locally planar road.

## REST and live input

| Endpoint | Purpose |
|---|---|
| `POST /api/jobs` | Upload multipart fields `video` and `meters_per_pixel`. Returns HTTP 202 and a job ID. |
| `GET /api/jobs/{id}` | Poll queued, running, complete or failed status. |
| `GET /api/jobs/{id}/events` | Read the finished tracks, candidate events and batch timings. |
| `GET /api/jobs/{id}/video` | Play the uploaded video, or obtain a temporary S3 redirect in cloud mode. |

For streaming, run `python -m risk.live CAMERA_OR_RTSP_URL --meters-per-pixel 0.11` against a stationary source. Each JSON line gives a frame timestamp, time from frame receipt to result, and any candidate alerts. The source-paced replay below exercises the same streaming path. A physical camera/RTSP source has not been tested.

## Reproduce the measurements

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
mkdir -p runtime
python -m risk.live samples/dresden.mp4 --replay --meters-per-pixel .11 > runtime/paced.jsonl
PYTHONPATH=. python scripts/benchmark.py --paced-log runtime/paced.jsonl
```

The evaluation recording is RepOne, a different intersection from the training footage. Six annotated frames contain 18 moving vehicles. Across all proposal confidence scores, 11 of the 18 labeled vehicles match a prediction at IoU ≥ 0.50. The one-class, 101-point interpolated **AP50 is 55.6%**. The tracker uses a 0.50 confidence cutoff at runtime. This small sample provides an initial check on moving-vehicle detection.

The 32-second evaluation produced two braking candidates. Neither matched the single reference event derived independently from the publisher's speed series, giving event precision and recall of **0/2** and **0/1**. Reference positions use three manually paired points at 10.01 s and an approximate affine transform. Event matching allows one second and 70 pixels. Occlusions and unstable bounding-box centers can trigger spurious acceleration. The crossing clip was selected separately to illustrate a visible slowdown; its severity is unverified.

The recorded local ARM64 run measured p95 **46 ms** for crop preparation and classifier inference on nonempty frame batches. With two frames per live batch, paced p95 time from a frame becoming available to its result was **190 ms**, including batch fill. The camera/decoder transport before frame availability is outside this measurement. These are local measurements. [Machine-readable results](samples/benchmark.json).

To retrain on the included footage, run `PYTHONPATH=. python scripts/train.py` (first run downloads ImageNet weights), then `PYTHONPATH=. python scripts/make_demo.py` and rebuild the React bundle. To regenerate reference events from the original RepOne sample, run `python scripts/reference_events.py path/to/ann.csv`. See [data attribution and clip selection](samples/SOURCE.md).

## AWS status

The [deployment template and instructions](infra/README.md) provision S3, SQS, a SageMaker TensorFlow endpoint and target tracking between one and three instances. The SavedModel export was reloaded and checked for prediction parity locally. CloudFormation passed schema validation, and local AWS emulation tested S3/SQS duplicate delivery. Actual endpoint deployment, network latency and scaling under load still require an AWS account, serving image and execution role.

## Project history

The eight author dates correspond to the November 2024–January 2025 roadmap. Committer dates record this implementation in November 2026.
