
from unittest.mock import patch

from fastapi.testclient import TestClient

from server.app.main import app
from server.app.config import settings


client = TestClient(app)


def test_interpret_requires_authentication():
    response = client.post(
        "/interpret",
        json={"command": "Open Chrome"}
    )

    assert response.status_code == 401


def test_interpret_chrome():
    with patch(
        "server.app.main.interpret_command",
        return_value={
            "action": "open_app",
            "app": "chrome"
        }
    ):
        original_token = settings.ADMIN_TOKEN
        settings.ADMIN_TOKEN = "test-secret"

        try:
            response = client.post(
                "/interpret",
                headers={
                    "X-Jarvis-Token": "test-secret"
                },
                json={
                    "command": "Open Chrome",
                    "device": "macbook"
                }
            )

            assert response.status_code == 200
            assert response.json()["decision"] == {
                "action": "open_app",
                "app": "chrome"
            }
        finally:
            settings.ADMIN_TOKEN = original_token
