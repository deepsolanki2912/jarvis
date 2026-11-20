
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DATABASE_PATH = os.getenv(
    "DATABASE_PATH",
    "data/jarvis.db"
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection():
    db_path = Path(DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        db_path,
        timeout=10
    )
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                action TEXT NOT NULL,
                payload TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                result TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_device_status
            ON jobs(device_id, status)
        """)



        connection.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                device_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'offline',
                last_seen TEXT,
                registered_at TEXT NOT NULL
            )
        """)



    


def create_job(device_id, action, payload):
    import json

    job_id = str(uuid.uuid4())
    now = utc_now()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO jobs (
                id,
                device_id,
                action,
                payload,
                status,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job_id,
                device_id,
                action,
                json.dumps(payload),
                "pending",
                now,
                now
            )
        )

    return job_id


def get_job(job_id):
    import json

    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM jobs WHERE id = ?",
            (job_id,)
        ).fetchone()

    if row is None:
        return None

    job = dict(row)
    job["payload"] = json.loads(job["payload"])

    if job["result"]:
        job["result"] = json.loads(job["result"])

    return job


def claim_next_job(device_id):
    import json

    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute(
            """
            SELECT *
            FROM jobs
            WHERE device_id = ?
              AND status = 'pending'
            ORDER BY created_at, rowid
            LIMIT 1
            """,
            (device_id,)
        ).fetchone()

        if row is None:
            return None

        connection.execute(
            """
            UPDATE jobs
            SET status = 'running',
                updated_at = ?
            WHERE id = ?
              AND status = 'pending'
            """,
            (utc_now(), row["id"])
        )

        job = dict(row)
        job["status"] = "running"
        job["payload"] = json.loads(job["payload"])

        return job


def complete_job(job_id, device_id, status, result):
    import json

    if status not in {"completed", "failed"}:
        raise ValueError("Invalid final job status")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE jobs
            SET status = ?,
                result = ?,
                updated_at = ?
            WHERE id = ?
              AND device_id = ?
              AND status = 'running'
            """,
            (
                status,
                json.dumps(result),
                utc_now(),
                job_id,
                device_id
            )
        )

        return cursor.rowcount == 1





def register_device(device_id, device_name, platform):
    now = utc_now()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO devices (
                device_id,
                device_name,
                platform,
                status,
                last_seen,
                registered_at
            )
            VALUES (?, ?, ?, 'online', ?, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                device_name = excluded.device_name,
                platform = excluded.platform,
                status = 'online',
                last_seen = excluded.last_seen
            """,
            (
                device_id,
                device_name,
                platform,
                now,
                now
            )
        )


def update_heartbeat(device_id):
    now = utc_now()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE devices
            SET status = 'online',
                last_seen = ?
            WHERE device_id = ?
            """,
            (now, device_id)
        )

        return cursor.rowcount == 1


def get_device(device_id):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM devices WHERE device_id = ?",
            (device_id,)
        ).fetchone()

    return dict(row) if row else None


def list_devices():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM devices ORDER BY registered_at"
        ).fetchall()

    return [dict(row) for row in rows]






def list_jobs(limit=50, device_id=None):
    import json

    limit = max(1, min(int(limit), 100))

    with get_connection() as connection:
        if device_id:
            rows = connection.execute(
                """
                SELECT * FROM jobs
                WHERE device_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (device_id, limit)
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT * FROM jobs
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

    jobs = []

    for row in rows:
        job = dict(row)
        job["payload"] = json.loads(job["payload"])

        if job["result"]:
            job["result"] = json.loads(job["result"])

        jobs.append(job)

    return jobs


def interrupt_stale_jobs(timeout_seconds=120):
    from datetime import datetime, timedelta, timezone
    import json

    cutoff = (
        datetime.now(timezone.utc)
        - timedelta(seconds=timeout_seconds)
    ).isoformat()

    now = utc_now()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE jobs
            SET status = 'interrupted',
                result = ?,
                updated_at = ?
            WHERE status = 'running'
              AND updated_at < ?
            """,
            (
                json.dumps({
                    "reason": "Job execution timed out",
                    "retry_safe": False
                }),
                now,
                cutoff
            )
        )

        return cursor.rowcount
