
from fastapi.testclient import TestClient

from server.app.main import app
from server.app.config import settings


client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_command_without_token():
    response = client.post(
        "/command",
        json={
            "command": "Open Chrome",
            "device": "macbook"
        }
    )

    assert response.status_code == 401


def test_command_with_token():
    settings.ADMIN_TOKEN = "test-secret"

    try:
        response = client.post(
            "/command",
            headers={
                "X-Jarvis-Token": "test-secret"
            },
            json={
                "command": "Open Chrome",
                "device": "macbook"
            }
        )

        assert response.status_code == 200
        assert response.json()["status"] == "received"
    finally:
        settings.ADMIN_TOKEN = ""
