"""Durable local job state. A lease token prevents stale workers overwriting retries."""

import json
import os
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path


class Store:
    def __init__(self, root=None):
        self.root = Path(root or os.getenv("RISK_DATA", "runtime"))
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "jobs.sqlite"
        with closing(self.connect()) as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, name TEXT, scale REAL, status TEXT,
                lease TEXT, expires REAL, result TEXT, error TEXT)"""
            )

    def connect(self):
        c = sqlite3.connect(self.db, timeout=15, isolation_level=None)
        c.row_factory = sqlite3.Row
        return c

    def video(self, key):
        return self.root / (str(key) + ".mp4")

    def submit(self, key, name, scale, path):
        os.replace(path, self.video(key))
        try:
            with closing(self.connect()) as c:
                c.execute(
                    "INSERT INTO jobs(id,name,scale,status) VALUES(?,?,?,'queued')",
                    (str(key), name, scale),
                )
        except Exception:
            self.video(key).unlink(missing_ok=True)
            raise

    def get(self, key, with_result=False):
        with closing(self.connect()) as c:
            columns = "*" if with_result else "id,name,scale,status,lease,expires,error"
            row = c.execute(
                f"SELECT {columns} FROM jobs WHERE id=?", (str(key),)
            ).fetchone()
        return dict(row) if row else None

    def claim(self):
        with closing(self.connect()) as c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute(
                """SELECT id,scale FROM jobs WHERE status='queued' OR
                (status='running' AND expires<?) ORDER BY rowid LIMIT 1""",
                (time.time(),),
            ).fetchone()
            if not row:
                c.commit()
                return
            key, token = row["id"], uuid.uuid4().hex
            c.execute(
                "UPDATE jobs SET status='running',lease=?,expires=? WHERE id=?",
                (token, time.time() + 120, key),
            )
            c.commit()
        return {"id": key, "scale": row["scale"], "lease": token}

    def renew(self, job):
        with closing(self.connect()) as c:
            if not c.execute(
                "UPDATE jobs SET expires=? WHERE id=? AND lease=?",
                (time.time() + 120, job["id"], job["lease"]),
            ).rowcount:
                raise RuntimeError("Job lease expired")

    def finish(self, job, result=None, error=None):
        with closing(self.connect()) as c:
            c.execute(
                """UPDATE jobs SET status=?,result=?,error=?,lease=NULL,expires=NULL
                       WHERE id=? AND lease=?""",
                (
                    "failed" if error else "complete",
                    json.dumps(result),
                    error,
                    job["id"],
                    job["lease"],
                ),
            )
