
from unittest.mock import patch

from agents.mac.agent import execute_job


def test_get_time():
    result = execute_job({
        "action": "get_time",
        "payload": {}
    })

    assert result["status"] == "completed"
    assert "time" in result["result"]


def test_unsupported_action():
    result = execute_job({
        "action": "delete_files",
        "payload": {}
    })

    assert result["status"] == "failed"


def test_disallowed_application():
    result = execute_job({
        "action": "open_app",
        "payload": {
            "app": "unknown"
        }
    })

    assert result["status"] == "failed"


@patch("agents.mac.agent.subprocess.run")
def test_open_chrome(mock_run):
    result = execute_job({
        "action": "open_app",
        "payload": {
            "app": "chrome"
        }
    })

    mock_run.assert_called_once_with(
        ["open", "-a", "Google Chrome"],
        check=True,
        timeout=15
    )

    assert result["status"] == "completed"
