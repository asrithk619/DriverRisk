import json
from pathlib import Path
from risk.detector import Detector
from risk.pipeline import analyze

root = Path(__file__).resolve().parents[1]
result = analyze(root/'samples/dresden.mp4', .11, Detector())
(root/'samples/dresden-results.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
print(result['metrics'], result['events'])
