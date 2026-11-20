
import pytest

from server.app import database


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        str(tmp_path / "jarvis_test.db")
    )

    database.initialize_database()


def test_create_and_get_job(isolated_database):
    job_id = database.create_job(
        device_id="macbook",
        action="open_app",
        payload={"app": "chrome"}
    )

    job = database.get_job(job_id)

    assert job is not None
    assert job["id"] == job_id
    assert job["status"] == "pending"
    assert job["payload"]["app"] == "chrome"


def test_claim_job(isolated_database):
    job_id = database.create_job(
        "macbook",
        "open_app",
        {"app": "finder"}
    )

    job = database.claim_next_job("macbook")

    assert job["id"] == job_id
    assert job["status"] == "running"

    assert database.claim_next_job("macbook") is None


def test_complete_job(isolated_database):
    job_id = database.create_job(
        "macbook",
        "get_time",
        {}
    )

    database.claim_next_job("macbook")

    success = database.complete_job(
        job_id,
        "macbook",
        "completed",
        {"time": "10:30"}
    )

    assert success is True

    job = database.get_job(job_id)

    assert job["status"] == "completed"
    assert job["result"]["time"] == "10:30"


def test_wrong_device_cannot_complete(isolated_database):
    job_id = database.create_job(
        "macbook",
        "open_app",
        {"app": "chrome"}
    )

    database.claim_next_job("macbook")

    success = database.complete_job(
        job_id,
        "other-device",
        "completed",
        {"success": True}
    )

    assert success is False
    assert database.get_job(job_id)["status"] == "running"
