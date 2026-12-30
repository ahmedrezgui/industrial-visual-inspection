"""SQLite inspection metadata. Images, filenames and spatial maps are never persisted."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from industrial_inspection.inference import Prediction


class Event(BaseModel):
    id: int
    inspected_at: str
    category: str
    method: str
    artifact_sha256: str
    score: float
    threshold: float
    anomalous: bool
    flagged_pixels: int


class Summary(BaseModel):
    total: int
    alarms: int
    distribution: list[int]
    events: list[Event]
    detectors: list[str]


class History:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS inspections(
            id INTEGER PRIMARY KEY, inspected_at TEXT NOT NULL,
            category TEXT NOT NULL, method TEXT NOT NULL, artifact_sha256 TEXT NOT NULL,
            score REAL NOT NULL, threshold REAL NOT NULL,
            anomalous INTEGER NOT NULL, flagged_pixels INTEGER NOT NULL)""")

    def add(self, result: Prediction) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """INSERT INTO inspections
            (inspected_at,category,method,artifact_sha256,score,threshold,anomalous,flagged_pixels)
            VALUES (?,?,?,?,?,?,?,?)""",
                (
                    datetime.now(UTC).isoformat(),
                    result.category,
                    result.method,
                    result.artifact_sha256,
                    result.score,
                    result.thresholds.image,
                    result.anomalous,
                    result.flagged_pixels,
                ),
            )

    def read(
        self, model: str = "", alarm: bool | None = None, offset: int = 0, limit: int = 20
    ) -> Summary:
        identity = "category || '/' || method || '@' || artifact_sha256"
        where = f"WHERE (?='' OR {identity}=?) AND (? IS NULL OR anomalous=?)"
        params = (model, model, alarm, alarm)
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            detectors = [
                row[0]
                for row in db.execute(f"SELECT DISTINCT {identity} FROM inspections ORDER BY 1")
            ]
            # Relative bins permit comparing operating margins across different score units.
            totals = db.execute(
                f"""SELECT count(*),total(anomalous),
              total(score <= threshold*0.5),total(score > threshold*0.5 AND score <= threshold),
              total(score > threshold AND score <= threshold*1.5),total(score > threshold*1.5)
              FROM inspections {where}""",
                params,
            ).fetchone()
            rows = db.execute(
                f"SELECT * FROM inspections {where} ORDER BY id DESC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            )
            return Summary(
                total=totals[0],
                alarms=int(totals[1]),
                distribution=list(totals[2:]),
                events=[Event(**dict(row)) for row in rows],
                detectors=detectors,
            )
