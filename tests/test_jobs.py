
import pytest

from fastapi.testclient import TestClient
from unittest.mock import patch

from server.app.main import app
from server.app.config import settings
from server.app import database


@pytest.fixture
def job_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(tmp_path / "test_jobs.db")
    )

    monkeypatch.setattr(
        settings,
        "ADMIN_TOKEN",
        "test-admin-token"
    )

    monkeypatch.setattr(
        settings,
        "MAC_TOKEN",
        "test-mac-token"
    )

    database.initialize_database()

    with TestClient(app) as client:
        yield client


def test_submit_and_complete_job(job_environment):
    client = job_environment

    with patch(
        "server.app.main.interpret_command",
        return_value={
            "action": "open_app",
            "app": "chrome"
        }
    ):
        response = client.post(
            "/jobs",
            headers={
                "X-Jarvis-Token": "test-admin-token"
            },
            json={
                "command": "Open Chrome",
                "device": "macbook"
            }
        )

    assert response.status_code == 200

    job_id = response.json()["job_id"]

    response = client.get(
        "/agents/macbook/jobs/next",
        headers={
            "X-Jarvis-Token": "test-mac-token"
        }
    )

    assert response.status_code == 200
    assert response.json()["job"]["id"] == job_id

    response = client.post(
        f"/agents/macbook/jobs/{job_id}/result",
        headers={
            "X-Jarvis-Token": "test-mac-token"
        },
        json={
            "status": "completed",
            "result": {"message": "Chrome opened"}
        }
    )

    assert response.status_code == 200

    response = client.get(
        f"/jobs/{job_id}",
        headers={
            "X-Jarvis-Token": "test-admin-token"
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_mac_endpoint_requires_mac_token(job_environment):
    response = job_environment.get(
        "/agents/macbook/jobs/next"
    )

    assert response.status_code == 401
