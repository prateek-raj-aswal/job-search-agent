import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "jobs.db"


def _connect():
    return sqlite3.connect(DB_PATH)


def init_db():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT UNIQUE NOT NULL,
                title TEXT,
                company TEXT,
                location TEXT,
                url TEXT,
                description TEXT,
                salary TEXT,
                source TEXT,
                score INTEGER,
                reason TEXT,
                fetched_at TEXT
            )
        """)


def is_duplicate(job_id: str) -> bool:
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        return row is not None


def save_jobs(jobs: list[dict]):
    now = datetime.utcnow().isoformat()
    with _connect() as conn:
        for job in jobs:
            try:
                conn.execute("""
                    INSERT INTO jobs (job_id, title, company, location, url, description, salary, source, score, reason, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    job["job_id"],
                    job.get("title"),
                    job.get("company"),
                    job.get("location"),
                    job.get("url"),
                    job.get("description"),
                    job.get("salary"),
                    job.get("source"),
                    job.get("score"),
                    job.get("reason"),
                    now,
                ))
            except sqlite3.IntegrityError:
                pass  # duplicate, skip silently


def get_recent_jobs(limit: int = 100) -> list[dict]:
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM jobs ORDER BY score DESC, fetched_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]
