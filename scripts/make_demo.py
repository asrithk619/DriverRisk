import json
from pathlib import Path
from risk.detector import Detector
from risk.pipeline import analyze

root = Path(__file__).resolve().parents[1]
detector = Detector()
for name in ("dresden", "crossing"):
    result = analyze(root / f"samples/{name}.mp4", 0.11, detector)
    (root / f"samples/{name}-results.json").write_text(
        json.dumps(result, separators=(",", ":")) + "\n"
    )
    print(name, result["metrics"], result["events"])
