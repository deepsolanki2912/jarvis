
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



@patch("agents.mac.app_discovery.subprocess.run")
@patch("agents.mac.app_discovery.discover_apps")
def test_open_chrome(mock_discover, mock_run):
    mock_discover.return_value = [
        {
            "name": "Google Chrome",
            "path": "/Applications/Google Chrome.app"
        }
    ]

    with patch(
        "agents.mac.app_discovery.Path.is_dir",
        return_value=True
    ):
        result = execute_job({
            "action": "open_app",
            "payload": {
                "app": "chrome"
            }
        })

    mock_run.assert_called_once_with(
        [
            "open",
            "-a",
            "/Applications/Google Chrome.app"
        ],
        check=True,
        timeout=15
    )

    assert result["status"] == "completed"

