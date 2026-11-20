
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.app.main import app
from server.app.config import settings
from server.app import database


@pytest.fixture
def history_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(tmp_path / "history_test.db")
    )

    monkeypatch.setattr(
        settings,
        "ADMIN_TOKEN",
        "test-admin-token"
    )

    with TestClient(app) as client:
        yield client


def test_history_requires_authentication(history_environment):
    response = history_environment.get("/jobs/history")
    assert response.status_code == 401


def test_job_history(history_environment):
    database.create_job(
        "macbook",
        "open_app",
        {"app": "chrome"}
    )

    response = history_environment.get(
        "/jobs/history",
        headers={
            "X-Jarvis-Token": "test-admin-token"
        }
    )

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["jobs"][0]["action"] == "open_app"


def test_interrupt_stale_job(history_environment):
    job_id = database.create_job(
        "macbook",
        "open_app",
        {"app": "chrome"}
    )

    database.claim_next_job("macbook")

    old_time = (
        datetime.now(timezone.utc)
        - timedelta(minutes=5)
    ).isoformat()

    with database.get_connection() as connection:
        connection.execute(
            "UPDATE jobs SET updated_at = ? WHERE id = ?",
            (old_time, job_id)
        )

    count = database.interrupt_stale_jobs(
        timeout_seconds=120
    )

    assert count == 1

    job = database.get_job(job_id)

    assert job["status"] == "interrupted"
    assert job["result"]["retry_safe"] is False


def test_recover_requires_authentication(history_environment):
    response = history_environment.post("/jobs/recover")
    assert response.status_code == 401
