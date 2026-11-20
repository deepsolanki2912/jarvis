
import pytest
from fastapi.testclient import TestClient

from server.app.main import app
from server.app.config import settings
from server.app import database


@pytest.fixture
def device_environment(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(tmp_path / "devices_test.db")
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

    with TestClient(app) as client:
        yield client


def test_register_mac(device_environment):
    response = device_environment.post(
        "/agents/macbook/register",
        headers={
            "X-Jarvis-Token": "test-mac-token"
        },
        json={
            "device_name": "My MacBook",
            "platform": "macos"
        }
    )

    assert response.status_code == 200

    device = database.get_device("macbook")

    assert device is not None
    assert device["device_name"] == "My MacBook"


def test_heartbeat(device_environment):
    device_environment.post(
        "/agents/macbook/register",
        headers={
            "X-Jarvis-Token": "test-mac-token"
        },
        json={
            "device_name": "My MacBook",
            "platform": "macos"
        }
    )

    response = device_environment.post(
        "/agents/macbook/heartbeat",
        headers={
            "X-Jarvis-Token": "test-mac-token"
        }
    )

    assert response.status_code == 200


def test_device_listing_requires_admin(device_environment):
    response = device_environment.get("/devices")

    assert response.status_code == 401


def test_device_online(device_environment):
    device_environment.post(
        "/agents/macbook/register",
        headers={
            "X-Jarvis-Token": "test-mac-token"
        },
        json={
            "device_name": "My MacBook",
            "platform": "macos"
        }
    )

    response = device_environment.get(
        "/devices",
        headers={
            "X-Jarvis-Token": "test-admin-token"
        }
    )

    assert response.status_code == 200
    assert response.json()["devices"][0]["status"] == "online"
