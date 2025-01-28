from risk.store import Store
from contextlib import closing
import json


def test_retry_does_not_replace_finished_result(tmp_path):
    store = Store(tmp_path)
    path = tmp_path / "upload"
    path.write_bytes(b"fixture")
    store.submit("abc", "clip", 0.1, path)
    first = store.claim()
    assert store.claim() is None
    with closing(store.connect()) as db:
        db.execute("UPDATE jobs SET expires=0")
    retry = store.claim()
    store.finish(retry, result={"events": [1]})
    store.finish(first, error="stale")
    assert json.loads(store.get("abc", True)["result"]) == {"events": [1]}
